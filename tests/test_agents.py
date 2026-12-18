# /// script
# requires-python = ">=3.11"
# dependencies = ["tomlkit==0.13.3"]
# ///
"""Offline checks for the Codex and Claude settings mergers and the sleep guard."""

import copy
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from typing import ClassVar

import tomlkit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from codex_config import render

DATA = {}
for path in (ROOT / ".chezmoidata").glob("*.toml"):
    DATA.update(tomllib.loads(path.read_text()))


def settings(mcp=("chrome-devtools",)):
    data = copy.deepcopy(DATA)
    data["mcp"] = list(mcp)
    return data


class CodexConfigTests(unittest.TestCase):
    def test_private_settings_and_comments_survive(self):
        current = """# private local configuration
model = "personal-model"
[projects."/private/example"]
trust_level = "trusted"
[mcp_servers.personal]
url = "https://example.invalid"
bearer_token_env_var = "PERSONAL_TOKEN"
[shell_environment_policy.set]
MY_LOCAL_SETTING = "keep"
[sandbox_workspace_write]
writable_roots = ["/private/local-root"]
[analytics]
enabled = true # previously enabled
"""
        result = render(current, settings())
        doc = tomlkit.parse(result)
        self.assertEqual(doc["model"], "personal-model")
        self.assertEqual(doc["projects"]["/private/example"]["trust_level"], "trusted")
        self.assertEqual(
            doc["mcp_servers"]["personal"]["bearer_token_env_var"], "PERSONAL_TOKEN"
        )
        self.assertEqual(
            doc["shell_environment_policy"]["set"]["MY_LOCAL_SETTING"], "keep"
        )
        self.assertFalse(doc["analytics"]["enabled"])
        self.assertEqual(
            doc["sandbox_workspace_write"]["writable_roots"],
            ["/private/local-root", str(Path.home() / ".Trash")],
        )
        self.assertIn("# private local configuration", result)
        self.assertEqual(render(result, settings()), result)

    def test_safari_registers_under_its_client_name(self):
        server = tomlkit.parse(render("", settings(mcp=("safari",))))["mcp_servers"][
            "safari-mcp"
        ]
        self.assertEqual(server["command"], "/usr/bin/safaridriver")
        self.assertEqual(server["args"], ["--mcp"])
        self.assertTrue(server["enabled"])
        self.assertNotIn("name", server)

    def test_daemon_stays_off_over_a_local_setting(self):
        local = "[features]\ndaemon_auto_start = true\n"
        features = tomlkit.parse(render(local, settings()))["features"]
        self.assertFalse(features["daemon_auto_start"])
        self.assertFalse(features["daemon_updates"])

    def test_http_server_with_the_same_name_is_kept(self):
        local = '[mcp_servers.chrome-devtools]\nurl = "https://example.invalid"\n'
        server = tomlkit.parse(render(local, settings()))["mcp_servers"][
            "chrome-devtools"
        ]
        self.assertEqual(dict(server), {"url": "https://example.invalid"})

    def test_invalid_config_fails_instead_of_replacing_it(self):
        with self.assertRaises(tomlkit.exceptions.ParseError):
            render("[broken", settings())
        with self.assertRaises(TypeError):
            render('analytics = "not a table"', settings())


class ClaudeSettingsTests(unittest.TestCase):
    def merge(self, current):
        with tempfile.TemporaryDirectory() as home:
            config = Path(home) / "chezmoi.toml"
            config.write_text("[data]\n")
            script = subprocess.check_output(
                [
                    "chezmoi",
                    "execute-template",
                    "--source",
                    str(ROOT),
                    "--config",
                    str(config),
                ],
                stdin=(ROOT / "dot_claude/modify_settings.json.tmpl").open(),
                text=True,
                env={**os.environ, "HOME": home},
            )
        return json.loads(
            subprocess.check_output(["sh", "-c", script], input=current, text=True)
        )

    def test_local_settings_survive_and_managed_keys_win(self):
        result = self.merge(
            json.dumps(
                {
                    "model": "opus",
                    "theme": "light",
                    "enabledPlugins": {"local@market": True},
                    "env": {"LOCAL": "1"},
                    "permissions": {"deny": ["Read(~/secret)"], "allow": ["Bash(ls)"]},
                }
            )
        )
        managed = DATA["claude"]["settings"]
        self.assertEqual(result["model"], "opus")
        self.assertEqual(result["enabledPlugins"], {"local@market": True})
        self.assertEqual(result["theme"], managed["theme"])
        self.assertEqual(result["env"]["LOCAL"], "1")
        self.assertEqual(result["env"]["DISABLE_TELEMETRY"], "1")
        self.assertEqual(result["permissions"]["allow"], ["Bash(ls)"])
        self.assertEqual(
            result["permissions"]["deny"],
            ["Read(~/secret)", *managed["permissions"]["deny"]],
        )
        self.assertEqual(self.merge(json.dumps(result)), result)

    def test_empty_settings_get_the_managed_keys(self):
        self.assertEqual(self.merge(""), DATA["claude"]["settings"])

    def test_local_hooks_survive_and_managed_hooks_are_added_once(self):
        local = {"hooks": [{"type": "command", "command": "echo local"}]}
        result = self.merge(
            json.dumps({"hooks": {"SessionStart": [local], "Stop": [local]}})
        )
        managed = DATA["claude"]["settings"]["hooks"]["SessionStart"]
        self.assertEqual(result["hooks"]["SessionStart"], [local, *managed])
        self.assertEqual(result["hooks"]["Stop"], [local])
        self.assertEqual(self.merge(json.dumps(result)), result)

    def test_local_ask_entries_survive(self):
        result = self.merge(json.dumps({"permissions": {"ask": ["Bash(rm *)"]}}))
        managed = DATA["claude"]["settings"]["permissions"]["ask"]
        self.assertEqual(result["permissions"]["ask"], ["Bash(rm *)", *managed])

    def test_force_push_patterns_move_from_deny_to_ask(self):
        pattern = "Bash(git push*--force*)"
        result = self.merge(json.dumps({"permissions": {"deny": [pattern]}}))
        self.assertNotIn(pattern, result["permissions"]["deny"])
        self.assertIn(pattern, result["permissions"]["ask"])

    def test_retired_deny_entries_are_removed(self):
        retired = DATA["claude"]["retired"]["deny"][0]
        result = self.merge(
            json.dumps({"permissions": {"deny": ["Read(~/secret)", retired]}})
        )
        self.assertNotIn(retired, result["permissions"]["deny"])
        self.assertIn("Read(~/secret)", result["permissions"]["deny"])


class GitGuardTests(unittest.TestCase):
    """Feeds Bash commands to the PreToolUse hook the way Claude Code does."""

    HOOK = ROOT / "dot_claude/hooks/executable_git-guard.py"
    CASES: ClassVar[dict] = {
        # Force pushes run only after the user approves them.
        "ask": [
            "git push --force",
            "git push -f origin main",
            "git push -uf origin x",
            "git push origin main --force-with-lease",
            "git push --force-if-includes",
            "git push --mirror",
            "git push origin +main",
            "git -c core.x=y push --force",
            "git -C ../repo push -f",
            "cd x && git push -f",
            "git status\ngit push -f",
            'bash -c "git push --force"',
            "FOO=1 git push -f",
            "env GIT_TRACE=1 git push -f",
            "git push origin --delete old",
            "git push origin :old",
            "git reset --hard HEAD~1",
            "git clean -fdx",
            "git checkout -- src/a.py",
            "git checkout .",
            "git restore src/a.py",
            "git stash drop",
            "git stash clear",
            "git branch -D old",
        ],
        None: [
            "git push",
            "git push origin main",
            "git push -u origin fix/agent",
            "git push --follow-tags origin main",
            "git push -o ci.skip origin main",
            'echo "git push --force"',
            'git commit -m "push -f later"',
            "git reset --soft HEAD~1",
            "git clean -nd",
            "git checkout main",
            "git checkout -b new",
            "git restore --staged src/a.py",
            "git stash pop",
            "git branch -d old",
            "gh stack push",
            "ls -f",
            "echo 'unbalanced",
        ],
    }

    def decide(self, command):
        out = subprocess.run(
            ["/usr/bin/python3", "-I", str(self.HOOK)],
            input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}),
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        return (
            json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else None
        )

    def test_decisions(self):
        for expected, commands in self.CASES.items():
            for command in commands:
                with self.subTest(command=command):
                    self.assertEqual(self.decide(command), expected)

    def test_settings_run_the_hook_for_bash(self):
        (entry,) = DATA["claude"]["settings"]["hooks"]["PreToolUse"]
        self.assertEqual(entry["matcher"], "Bash")
        self.assertEqual(entry["hooks"][0]["command"], "~/.claude/hooks/git-guard.py")


class AgentRmPathTests(unittest.TestCase):
    """Runs the managed SessionStart hook the way Claude Code does."""

    COMMAND = DATA["claude"]["settings"]["hooks"]["SessionStart"][0]["hooks"][0][
        "command"
    ]

    def test_bash_commands_find_the_trash_rm_first(self):
        with tempfile.TemporaryDirectory(prefix="dotfiles-rm-") as home:
            rm = Path(home) / ".local/agent-bin/rm"
            rm.parent.mkdir(parents=True)
            rm.write_text((ROOT / "dot_local/agent-bin/executable_rm").read_text())
            rm.chmod(0o755)
            env_file = Path(home) / "claude-env"
            env = {**os.environ, "HOME": home, "CLAUDE_ENV_FILE": str(env_file)}
            # A resume runs SessionStart again.
            for _ in range(2):
                subprocess.run(["bash", "-c", self.COMMAND], env=env, check=True)
            self.assertEqual(env_file.read_text().count("agent-bin"), 1)
            found = subprocess.check_output(
                ["bash", "-c", f'. "{env_file}"; command -v rm'], env=env, text=True
            )
            self.assertEqual(found.strip(), str(rm))

    def test_without_an_env_file_the_hook_does_nothing(self):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_ENV_FILE"}
        subprocess.run(["bash", "-c", self.COMMAND], env=env, check=True)


class McpRegistrationTests(unittest.TestCase):
    """Runs the rendered register-mcp script against a fake claude."""

    def run_script(self, agents, mcp, servers):
        with tempfile.TemporaryDirectory(prefix="dotfiles-mcp-") as temp:
            temp = Path(temp)
            config = temp / "chezmoi.toml"
            config.write_text(
                f"[data]\nagents = {json.dumps(agents)}\nmcp = {json.dumps(mcp)}\n"
            )
            script = subprocess.check_output(
                [
                    "chezmoi",
                    "execute-template",
                    "--source",
                    str(ROOT),
                    "--config",
                    str(config),
                ],
                input=(ROOT / "run_onchange_before_register-mcp.sh.tmpl").read_text(),
                text=True,
                env={**os.environ, "HOME": str(temp)},
            )
            (temp / ".claude.json").write_text(json.dumps({"mcpServers": servers}))
            bin_dir = temp / "bin"
            bin_dir.mkdir()
            fake = bin_dir / "claude"
            fake.write_text('#!/bin/sh\necho "$*" >>"$HOME/calls"\n')
            fake.chmod(0o755)
            subprocess.run(
                ["bash", "-c", script],
                check=True,
                env={
                    **os.environ,
                    "HOME": str(temp),
                    "PATH": f"{bin_dir}:{os.environ['PATH']}",
                },
            )
            calls = temp / "calls"
            return calls.read_text().splitlines() if calls.exists() else []

    def test_picked_servers_are_registered_and_others_left_alone(self):
        calls = self.run_script(["claude"], ["safari"], {})
        self.assertEqual(
            calls,
            [
                "mcp remove safari-mcp -s user",
                "mcp add safari-mcp -s user -- /usr/bin/safaridriver --mcp",
            ],
        )

    def test_without_claude_nothing_runs(self):
        self.assertEqual(self.run_script(["codex"], ["safari"], {}), [])


class GhToolsTests(unittest.TestCase):
    """Runs the rendered gh-tools script against a fake gh."""

    def run_script(self, agents, logged_in, extensions=""):
        with tempfile.TemporaryDirectory(prefix="dotfiles-gh-") as temp:
            temp = Path(temp)
            config = temp / "chezmoi.toml"
            config.write_text(f"[data]\nagents = {json.dumps(agents)}\n")
            script = subprocess.check_output(
                [
                    "chezmoi",
                    "execute-template",
                    "--source",
                    str(ROOT),
                    "--config",
                    str(config),
                ],
                input=(ROOT / "run_after_gh-tools.sh.tmpl").read_text(),
                text=True,
                env={**os.environ, "HOME": str(temp)},
            )
            bin_dir = temp / "bin"
            bin_dir.mkdir()
            fake = bin_dir / "gh"
            fake.write_text(
                "#!/bin/sh\n"
                'echo "$*" >>"$HOME/calls"\n'
                'case "$1 $2" in\n'
                '  "auth status") [ "$LOGGED_IN" = 1 ];;\n'
                '  "extension list") printf "%b" "$EXTENSIONS";;\n'
                "esac\n"
            )
            fake.chmod(0o755)
            result = subprocess.run(
                ["bash", "-c", script],
                check=False,
                capture_output=True,
                text=True,
                env={
                    **os.environ,
                    "HOME": str(temp),
                    "PATH": f"{bin_dir}:{os.environ['PATH']}",
                    "LOGGED_IN": "1" if logged_in else "0",
                    "EXTENSIONS": extensions,
                },
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            calls = temp / "calls"
            return (
                calls.read_text().splitlines() if calls.exists() else [],
                result.stderr,
            )

    def test_logged_out_skips_extensions_but_installs_skills(self):
        calls, stderr = self.run_script(["claude", "codex"], logged_in=False)
        self.assertFalse(any(call.startswith("extension install") for call in calls))
        self.assertIn("gh auth login", stderr)
        skills = [call for call in calls if call.startswith("skill install")]
        self.assertEqual(len(skills), 2)
        self.assertTrue(any("--agent claude-code" in call for call in skills))
        self.assertTrue(any("--agent codex" in call for call in skills))

    def test_installs_only_missing_extensions(self):
        listed = "gh stack\\tgithub/gh-stack\\tv0.0.1\\n"
        calls, _ = self.run_script(["claude"], logged_in=True, extensions=listed)
        installs = [call for call in calls if call.startswith("extension install")]
        (review,) = [
            e for e in DATA["gh_extensions"] if e["repo"] == "agynio/gh-pr-review"
        ]
        self.assertEqual(
            installs, [f"extension install {review['repo']} --pin {review['version']}"]
        )

    def test_pinned_versions_are_left_alone(self):
        listed = "".join(
            f"x\\t{extension['repo']}\\t{extension['version']}\\n"
            for extension in DATA["gh_extensions"]
        )
        calls, _ = self.run_script(["codex"], logged_in=True, extensions=listed)
        self.assertFalse(
            any(call.startswith("extension") and "list" not in call for call in calls)
        )

    def test_no_agent_runs_nothing(self):
        self.assertEqual(self.run_script([], logged_in=True)[0], [])


class SleepGuardTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="dotfiles-agents-")
        self.addCleanup(temporary.cleanup)
        self.temp = Path(temporary.name)
        self.bin = self.temp / "bin"
        self.bin.mkdir()
        self.guard = ["bash", str(ROOT / "dot_local/bin/executable_agent-sleep-guard")]

    def mock(self, commands):
        for name, body in commands.items():
            path = self.bin / name
            path.write_text(body)
            path.chmod(0o755)

    def test_detection_uses_active_assertions(self):
        self.mock(
            {
                "pmset": '#!/bin/sh\nprintf "%s\\n" "$ASSERTIONS"\n',
                "pgrep": "#!/bin/sh\nexit 1\n",
            }
        )
        for assertion, active in (
            ("", False),
            (
                'pid 123(codex): [0x01] 00:01:00 PreventUserIdleSystemSleep named: "Codex"',
                True,
            ),
            (
                'pid 123(other): [0x01] 00:01:00 PreventUserIdleSystemSleep named: "other"',
                False,
            ),
            (
                'pid 123(codex): [0x01] 00:01:00 PreventUserIdleDisplaySleep named: "Codex"',
                False,
            ),
        ):
            with self.subTest(assertion=assertion):
                result = subprocess.run(
                    [*self.guard, "--check"],
                    env={
                        **os.environ,
                        "PATH": f"{self.bin}:/usr/bin:/bin",
                        "ASSERTIONS": assertion,
                    },
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0 if active else 1)
                self.assertEqual(result.stdout, "")

    def test_battery_grace_and_release(self):
        self.mock(
            {
                "pmset": """#!/bin/sh
case "$*" in
  '-g assertions') printf '%s\\n' "$ASSERTIONS" ;;
  '-g batt') printf '%s\\n' "$BATTERY" ;;
  '-g') echo "SleepDisabled $HELD" ;;
esac
""",
                "pgrep": "#!/bin/sh\nexit 1\n",
                "sudo": """#!/bin/sh
[ "$2" = -l ] && exit 0
printf '%s\\n' "$*" >> "$SUDO_LOG"
""",
            }
        )
        state = self.temp / "state"
        log = self.temp / "sudo.log"
        env = {
            **os.environ,
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "XDG_STATE_HOME": str(state),
            "SUDO_LOG": str(log),
            "ASSERTIONS": 'pid 123(codex): [0x1] PreventUserIdleSystemSleep named: "Codex"',
            "BATTERY": "Now drawing from 'AC Power' 80%",
            "HELD": "0",
        }

        def run():
            subprocess.run(
                self.guard, env=env, check=True, capture_output=True, text=True
            )

        run()
        self.assertIn("disablesleep 1", log.read_text())
        # An idle client within the grace period keeps the hold.
        log.write_text("")
        env.update(ASSERTIONS="", HELD="1")
        run()
        self.assertEqual(log.read_text(), "")
        # Expired grace releases the hold, including after a crashed client.
        (state / "agent-sleep-guard/last-working").write_text("0")
        run()
        self.assertIn("disablesleep 0", log.read_text())
        # Low battery wins even while an agent is working.
        log.write_text("")
        env.update(
            ASSERTIONS="pid 123(codex): [0x1] PreventUserIdleSystemSleep",
            BATTERY="Now drawing from 'Battery Power' 20%",
        )
        run()
        self.assertIn("disablesleep 0", log.read_text())


if __name__ == "__main__":
    unittest.main()
