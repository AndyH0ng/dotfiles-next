#!/usr/bin/python3 -I
# ruff: noqa: EXE001  # chezmoi sets the mode from the executable_ prefix
"""PreToolUse hook for Claude Code's Bash tool.

Parses the command the way a shell splits it, so flags are found in any
position and spelling: denies force pushes and asks before git commands that
discard work. Permission patterns only match text, so `git push -uf` or
`git -c k=v push --force` slip past them.

Runs on the macOS system Python, so it keeps to the 3.9 standard library.
"""

import json
import os
import shlex
import sys

SEPARATORS = {";", "&", "&&", "|", "||", "|&", "(", ")", "\n"}
SHELLS = {"sh", "bash", "zsh", "dash"}
# Words that run the next word as a command.
WRAPPERS = {"command", "builtin", "exec", "nohup", "time", "env", "sudo", "xargs"}
# git options before the subcommand that take a separate value.
GIT_VALUE_OPTIONS = {
    "-C",
    "-c",
    "--git-dir",
    "--work-tree",
    "--namespace",
    "--config-env",
}
FORCE_LONG = {"--force", "--force-with-lease", "--force-if-includes", "--mirror"}


def tokenize(command):
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|()\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    return list(lexer)


def simple_commands(command, depth=0):
    """Yields the word lists of every simple command, including sh -c bodies."""
    words = []
    for token in tokenize(command) + [";"]:
        if token in SEPARATORS or set(token) <= set(";&|()\n"):
            if words:
                yield from unwrap(words, depth)
            words = []
        else:
            words.append(token)


def unwrap(words, depth):
    while words and ("=" in words[0] and not words[0].startswith("-")):
        words = words[1:]  # VAR=value prefixes
    while words and os.path.basename(words[0]) in WRAPPERS:
        words = words[1:]
        while words and (words[0].startswith("-") or "=" in words[0]):
            words = words[1:]
    if not words:
        return
    if os.path.basename(words[0]) in SHELLS and depth < 3:
        for i, word in enumerate(words[1:-1], start=1):
            if word.startswith("-") and not word.startswith("--") and "c" in word:
                yield from simple_commands(words[i + 1], depth + 1)
                return
    yield words


def git_subcommand(words):
    """Returns (subcommand, args) for a git command, else None."""
    if os.path.basename(words[0]) != "git":
        return None
    i = 1
    while i < len(words) and words[i].startswith("-"):
        if words[i] in GIT_VALUE_OPTIONS:
            i += 1
        i += 1
    if i >= len(words):
        return None
    return words[i], words[i + 1 :]


def short_flags(arg):
    return (
        arg[1:]
        if arg.startswith("-") and not arg.startswith("--") and len(arg) > 1
        else ""
    )


def check_push(args):
    deny, ask = [], []
    positional_only = False
    skip = False
    for arg in args:
        if skip:
            skip = False
            continue
        if not positional_only and arg == "--":
            positional_only = True
            continue
        if not positional_only and arg.startswith("--"):
            name = arg.split("=", 1)[0]
            if name in FORCE_LONG:
                deny.append(f"git push {name}")
            elif name in ("--delete", "--prune"):
                ask.append(f"git push {name} deletes remote refs")
            elif (
                name in ("--repo", "--receive-pack", "--exec", "--push-option")
                and "=" not in arg
            ):
                skip = True
            continue
        flags = "" if positional_only else short_flags(arg)
        if flags:
            if "f" in flags:
                deny.append(f"git push {arg}")
            if "d" in flags:
                ask.append(f"git push {arg} deletes remote refs")
            if flags.endswith("o"):
                skip = True
            continue
        if arg.startswith("+"):
            deny.append(f"git push {arg} (forced refspec)")
        elif arg.startswith(":"):
            ask.append(f"git push {arg} deletes a remote ref")
    return deny, ask


def check_discard(sub, args):
    flags = "".join(short_flags(a) for a in args)
    if sub == "reset" and "--hard" in args:
        return ["git reset --hard discards uncommitted changes"]
    forced = "f" in flags or "--force" in args
    dry_run = "n" in flags or "--dry-run" in args
    if sub == "clean" and forced and not dry_run:
        return ["git clean deletes untracked files"]
    if sub == "checkout":
        if "f" in flags or "--force" in args or "." in args:
            return ["git checkout discards uncommitted changes"]
        if "--" in args and args.index("--") < len(args) - 1:
            return ["git checkout -- <paths> discards uncommitted changes"]
    if sub == "restore":
        staged_only = ("--staged" in args or "S" in flags) and not (
            "--worktree" in args or "W" in flags
        )
        if not staged_only:
            return ["git restore discards uncommitted changes"]
    if sub == "stash" and args[:1] in (["drop"], ["clear"]):
        return [f"git stash {args[0]} deletes stashed work"]
    if sub == "branch" and ("D" in flags or ("--delete" in args and "--force" in args)):
        return ["git branch -D deletes an unmerged branch"]
    return []


def decide(command):
    try:
        commands = list(simple_commands(command))
    except ValueError:
        return None, ""  # Unbalanced quotes: leave it to the permission rules.
    deny, ask = [], []
    for words in commands:
        parsed = git_subcommand(words)
        if not parsed:
            continue
        sub, args = parsed
        if sub == "push":
            d, a = check_push(args)
            deny += d
            ask += a
        else:
            ask += check_discard(sub, args)
    if deny:
        return "deny", "Force pushes are off limits for agents: " + "; ".join(
            deny
        ) + ". Ask the user to push."
    if ask:
        return "ask", "; ".join(ask)
    return None, ""


def main():
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return
    command = (payload.get("tool_input") or {}).get("command")
    if not isinstance(command, str):
        return
    decision, reason = decide(command)
    if decision:
        json.dump(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": decision,
                    "permissionDecisionReason": reason,
                }
            },
            sys.stdout,
        )


if __name__ == "__main__":
    main()
