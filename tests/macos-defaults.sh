#!/bin/sh
# Route defaults to a temporary plist, never the user's preferences.
set -eu
cd "$(git rev-parse --show-toplevel)"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export XDG_STATE_HOME="$tmp/state" TEST_PREFS="$tmp/prefs"
cat >"$tmp/defaults" <<'EOF'
#!/bin/sh
set -eu
[ "$2" = test.domain ] || exit 2
op=$1
shift 2
exec /usr/bin/defaults "$op" "$TEST_PREFS" "$@"
EOF
chmod +x "$tmp/defaults"
export PATH="$tmp:$PATH"

defaults write test.domain Repeat -int 12
defaults write test.domain Toggle -bool false
defaults write test.domain Other -string untouched
for key in Repeat Toggle Missing; do
  scripts/macos-defaults save test.domain "$key"
done
defaults write test.domain Repeat -int 2
defaults write test.domain Toggle -bool true
defaults write test.domain Missing -bool true
scripts/macos-defaults save test.domain Repeat
scripts/macos-defaults restore
scripts/macos-defaults restore
defaults export test.domain - >"$tmp/result.plist"
plutil -extract Repeat raw -expect integer -o - "$tmp/result.plist" | grep -qx 12
plutil -extract Toggle raw -expect bool -o - "$tmp/result.plist" | grep -qx false
[ "$(defaults read test.domain Other)" = untouched ]
if defaults read test.domain Missing >/dev/null 2>&1; then exit 1; fi
echo "ok   macos: defaults restore original types and missing keys"
