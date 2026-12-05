#!/bin/sh
# Lints and format-checks the Python scripts. Needs ruff.
cd "$(git rev-parse --show-toplevel)" || exit 1
if ruff check --quiet scripts tests && ruff format --quiet --check scripts tests; then
  echo "ok   python: ruff"
else
  echo "FAIL python: ruff" >&2
  exit 1
fi
