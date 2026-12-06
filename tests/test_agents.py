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

    def test_unpicked_mcp_disables_only_the_managed_transport(self):
        doc = tomlkit.parse(render("", settings()))
        doc["mcp_servers"]["chrome-devtools"]["oauth"] = {"client_secret": "private"}
        result = tomlkit.parse(render(tomlkit.dumps(doc), settings(mcp=())))
        server = result["mcp_servers"]["chrome-devtools"]
        self.assertFalse(server["enabled"])
        self.assertEqual(server["oauth"]["client_secret"], "private")
        local = '[mcp_servers.chrome-devtools]\ncommand="personal-command"\n'
        server = tomlkit.parse(render(local, settings(mcp=())))["mcp_servers"][
            "chrome-devtools"
        ]
        self.assertEqual(server["command"], "personal-command")
        self.assertNotIn("enabled", server)

    def test_safari_registers_under_its_client_name(self):
        server = tomlkit.parse(render("", settings(mcp=("safari",))))["mcp_servers"][
            "safari-mcp"
        ]
        self.assertEqual(server["command"], "/usr/bin/safaridriver")
        self.assertEqual(server["args"], ["--mcp"])
        self.assertTrue(server["enabled"])
        self.assertNotIn("name", server)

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
        self.assertEqual(
            result["permissions"]["allow"],
            ["Bash(ls)", *managed["permissions"]["allow"]],
        )
        self.assertEqual(
            result["permissions"]["deny"],
            ["Read(~/secret)", *managed["permissions"]["deny"]],
        )
        self.assertEqual(self.merge(json.dumps(result)), result)

    def test_empty_settings_get_the_managed_keys(self):
        self.assertEqual(self.merge(""), DATA["claude"]["settings"])


class McpRegistrationTests(unittest.TestCase):
    """Runs the rendered register-mcp script against a fake claude."""

    CHROME = DATA["mcp_servers"]["chrome-devtools"]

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

    def registered(self, server, **change):
        return {
            "type": "stdio",
            "command": server["command"],
            "args": server["args"],
            "env": {},
            **change,
        }

    def test_unpicked_server_this_repo_registered_is_removed(self):
        calls = self.run_script(
            ["claude"], ["safari"], {"chrome-devtools": self.registered(self.CHROME)}
        )
        self.assertIn("mcp remove chrome-devtools -s user", calls)
        self.assertIn(
            "mcp add safari-mcp -s user -- /usr/bin/safaridriver --mcp", calls
        )

    def test_personal_server_with_the_same_name_is_kept(self):
        personal = self.registered(self.CHROME, args=["personal-server"])
        calls = self.run_script(["claude"], ["safari"], {"chrome-devtools": personal})
        self.assertNotIn("mcp remove chrome-devtools -s user", calls)

    def test_personal_env_keeps_the_server(self):
        personal = self.registered(self.CHROME, env={"TOKEN_FILE": "/private/token"})
        calls = self.run_script(["claude"], ["safari"], {"chrome-devtools": personal})
        self.assertNotIn("mcp remove chrome-devtools -s user", calls)

    def test_dropping_claude_removes_every_server_this_repo_registered(self):
        safari = DATA["mcp_servers"]["safari"]
        servers = {
            "chrome-devtools": self.registered(self.CHROME),
            "safari-mcp": self.registered(safari),
        }
        calls = self.run_script([], [], servers)
        self.assertEqual(
            sorted(calls),
            ["mcp remove chrome-devtools -s user", "mcp remove safari-mcp -s user"],
        )

    def test_nothing_registered_means_nothing_removed(self):
        self.assertEqual(self.run_script(["claude"], [], {}), [])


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

    def test_installs_missing_and_replaces_other_versions(self):
        listed = "gh stack\\tgithub/gh-stack\\tv0.0.1\\n"
        calls, _ = self.run_script(["claude"], logged_in=True, extensions=listed)
        for extension in DATA["gh_extensions"]:
            self.assertIn(
                f"extension install {extension['repo']} --pin {extension['version']}",
                calls,
            )
        self.assertIn("extension remove stack", calls)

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
