#!/bin/sh
# Runs tests/test_agents.py. Needs uv, chezmoi and jq.
cd "$(git rev-parse --show-toplevel)" || exit 1
if PYTHONDONTWRITEBYTECODE=1 uv run --quiet --script tests/test_agents.py 2>"${TMPDIR:-/tmp}/agents-test.log"; then
  echo "ok   agents: settings mergers, MCP registration, gh tools and sleep guard"
else
  cat "${TMPDIR:-/tmp}/agents-test.log" >&2
  echo "FAIL agents: tests/test_agents.py" >&2
  exit 1
fi
