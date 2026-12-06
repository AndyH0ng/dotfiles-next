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
import time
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
        self.assertEqual(result["permissions"]["allow"], ["Bash(ls)"])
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

    # The fake pmset reads SleepDisabled from $HOME/sleep: 0, 1, or empty for a
    # failed read. The fake sudo applies pmset writes there unless BROKEN_WRITES
    # is set, in which case it exits 0 without a change, as pmset does.
    PMSET = """#!/bin/sh
case "$*" in
  '-g assertions') printf '%s\\n' "$ASSERTIONS" ;;
  '-g batt') printf '%s\\n' "$BATTERY" ;;
  '-g') v=$(cat "$HOME/sleep"); [ -n "$v" ] && echo "SleepDisabled $v" ;;
esac
exit 0
"""
    SUDO = """#!/bin/sh
[ "$1" = -n ] && shift
[ "$1" = -l ] && exit 0
case "$1" in
  /usr/bin/pmset)
    echo "$*" >>"$HOME/sudo.log"
    [ -n "$BROKEN_WRITES" ] || echo "$4" >"$HOME/sleep"
    exit 0 ;;
  *) [ "$CACHED" = 1 ] && exec "$@"; exit 1 ;;
esac
"""

    def guard_env(self, sleep="0"):
        self.mock(
            {"pmset": self.PMSET, "sudo": self.SUDO, "pgrep": "#!/bin/sh\nexit 1\n"}
        )
        self.state = self.temp / ".local/state/agent-sleep-guard"
        self.log = self.temp / "sudo.log"
        self.log.write_text("")
        self.set_sleep(sleep)
        return {
            **os.environ,
            "HOME": str(self.temp),
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "ASSERTIONS": 'pid 123(codex): [0x1] PreventUserIdleSystemSleep named: "Codex"',
            "BATTERY": "Now drawing from 'AC Power' 80%",
        }

    def set_sleep(self, value):
        (self.temp / "sleep").write_text(value)

    def sleep(self):
        return (self.temp / "sleep").read_text().strip()

    def run_guard(self, env):
        subprocess.run(self.guard, env=env, check=True, capture_output=True, text=True)

    def test_battery_grace_and_release(self):
        env = self.guard_env()
        self.run_guard(env)
        self.assertEqual(self.sleep(), "1")
        self.assertTrue((self.state / "held").exists())
        # An idle client within the grace period keeps the hold.
        self.log.write_text("")
        env.update(ASSERTIONS="")
        self.run_guard(env)
        self.assertEqual(self.log.read_text(), "")
        # Expired grace releases the hold, including after a crashed client.
        (self.state / "last-working").write_text("0")
        self.run_guard(env)
        self.assertEqual(self.sleep(), "0")
        self.assertFalse((self.state / "held").exists())
        # Low battery wins even while an agent is working.
        self.set_sleep("1")
        (self.state / "held").touch()
        env.update(
            ASSERTIONS="pid 123(codex): [0x1] PreventUserIdleSystemSleep",
            BATTERY="Now drawing from 'Battery Power' 20%",
        )
        self.run_guard(env)
        self.assertEqual(self.sleep(), "0")

    def test_hold_set_by_hand_is_left_alone(self):
        env = self.guard_env(sleep="1")
        self.state.mkdir(parents=True)
        (self.state / "marks-holds").touch()
        self.run_guard(env)
        self.assertFalse((self.state / "held").exists())
        env.update(ASSERTIONS="")
        (self.state / "last-working").write_text("0")
        self.run_guard(env)
        self.assertEqual(self.log.read_text(), "")
        self.assertEqual(self.sleep(), "1")

    def test_recent_hold_from_an_older_guard_is_claimed_once(self):
        env = self.guard_env(sleep="1")
        self.state.mkdir(parents=True)
        # The older guard saw work 6 minutes ago: past grace, inside its release window.
        (self.state / "last-working").write_text(str(int(time.time()) - 360))
        env.update(ASSERTIONS="")
        self.run_guard(env)
        self.assertEqual(self.sleep(), "0")
        self.assertTrue((self.state / "marks-holds").exists())

    def test_stale_hold_counts_as_set_by_hand(self):
        env = self.guard_env(sleep="1")
        self.state.mkdir(parents=True)
        (self.state / "last-working").write_text("0")
        env.update(ASSERTIONS="")
        self.run_guard(env)
        self.assertEqual(self.sleep(), "1")
        self.assertFalse((self.state / "held").exists())

    def test_failed_write_leaves_no_marker(self):
        env = self.guard_env()
        env.update(BROKEN_WRITES="1")
        self.run_guard(env)
        self.assertFalse((self.state / "held").exists())

    def test_failed_read_or_write_keeps_the_marker(self):
        env = self.guard_env(sleep="1")
        self.state.mkdir(parents=True)
        (self.state / "marks-holds").touch()
        (self.state / "held").touch()
        (self.state / "last-working").write_text("0")
        env.update(ASSERTIONS="")
        for case in ({"BROKEN_WRITES": "1"}, {}):
            with self.subTest(case=case):
                if not case:
                    self.set_sleep("")
                self.run_guard({**env, **case})
                self.assertTrue((self.state / "held").exists())


class SleepGuardRemovalTests(unittest.TestCase):
    """Runs the rendered removal branch with root paths moved into a temp dir."""

    def run_removal(self, sleep, marked, cached, broken_writes=False):
        with tempfile.TemporaryDirectory(prefix="dotfiles-guard-") as temp:
            temp = Path(temp)
            config = temp / "chezmoi.toml"
            config.write_text("[data]\nagents = []\nmacos = []\n")
            script = subprocess.check_output(
                [
                    "chezmoi",
                    "execute-template",
                    "--source",
                    str(ROOT),
                    "--config",
                    str(config),
                ],
                input=(ROOT / "run_after_agent-sleep-guard.sh.tmpl").read_text(),
                text=True,
                env={**os.environ, "HOME": str(temp)},
            )
            root = temp / "root"
            root.mkdir()
            script = script.replace("/etc/sudoers.d/", f"{root}/").replace(
                "/Library/LaunchDaemons/", f"{root}/"
            )
            sudoers = root / "agent-sleep-guard"
            daemon = root / "local.agent-sleep-guard-reset.plist"
            sudoers.touch()
            daemon.touch()
            state = temp / ".local/state/agent-sleep-guard"
            state.mkdir(parents=True)
            (state / "marks-holds").touch()
            if marked:
                (state / "held").touch()
            (temp / "sleep").write_text(sleep)
            bin_dir = temp / "bin"
            bin_dir.mkdir()
            for name, body in {
                "launchctl": "#!/bin/sh\nexit 1\n",
                "pmset": SleepGuardTests.PMSET,
                "sudo": SleepGuardTests.SUDO,
            }.items():
                (bin_dir / name).write_text(body)
                (bin_dir / name).chmod(0o755)
            env = {k: v for k, v in os.environ.items() if k != "CI"}
            result = subprocess.run(
                ["bash", "-c", script],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
                env={
                    **env,
                    "HOME": str(temp),
                    "PATH": f"{bin_dir}:/usr/bin:/bin",
                    "CACHED": "1" if cached else "0",
                    "BROKEN_WRITES": "1" if broken_writes else "",
                },
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return {
                "sleep": (temp / "sleep").read_text().strip(),
                "marker": (state / "held").exists(),
                "files": sudoers.exists() or daemon.exists(),
                "stderr": result.stderr,
            }

    def test_cached_sudo_releases_the_hold_and_removes_root_files(self):
        result = self.run_removal("1", marked=True, cached=True)
        self.assertEqual(result["sleep"], "0")
        self.assertFalse(result["marker"])
        self.assertFalse(result["files"])

    def test_without_sudo_it_releases_but_reports_the_files_left(self):
        result = self.run_removal("1", marked=True, cached=False)
        self.assertEqual(result["sleep"], "0")
        self.assertFalse(result["marker"])
        self.assertTrue(result["files"])
        self.assertIn("rerun chezmoi apply in a terminal", result["stderr"])

    def test_hold_set_by_hand_survives_removal(self):
        result = self.run_removal("1", marked=False, cached=True)
        self.assertEqual(result["sleep"], "1")
        self.assertFalse(result["files"])

    def test_unconfirmed_release_keeps_marker_and_recovery_files(self):
        for sleep, broken in (("1", True), ("", False)):
            with self.subTest(sleep=sleep, broken=broken):
                result = self.run_removal(
                    sleep, marked=True, cached=True, broken_writes=broken
                )
                self.assertTrue(result["marker"])
                self.assertTrue(result["files"])


if __name__ == "__main__":
    unittest.main()
