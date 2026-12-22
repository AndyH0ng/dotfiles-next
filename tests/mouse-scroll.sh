#!/bin/sh
# Builds the scroller and feeds it made-up events. Posts none to the system.
set -eu
cd "$(git rev-parse --show-toplevel)"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
xcrun swiftc dot_local/share/mouse-scroll/mouse-scroll.swift -o "$tmp/mouse-scroll"
"$tmp/mouse-scroll" --self-test
