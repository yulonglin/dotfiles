#!/usr/bin/env zsh
# Copy every screenshot and screen recording in ~/Screenshots into Apple Photos (album
# "Mac Screenshots"), so iCloud Photos backs them up and they reach the phone. Files stay in
# ~/Screenshots; the monthly cleanup job (scripts/cleanup/install.sh) trashes them after 180 days.
#
# Builds tools/screenshots-to-photos to a fixed path and installs a LaunchAgent that runs it
# whenever ~/Screenshots changes, plus every ten minutes as a fallback. The first run imports
# everything not yet in its ledger, so installing it backfills the folder.
# macOS asks once for Photos access for "screenshots-to-photos"; a rebuild changes the binary's
# code hash, so macOS may ask again.
#
#   setup_screenshots_to_photos.sh              build, install and load the agent
#   setup_screenshots_to_photos.sh --uninstall  unload the agent and move its plist aside
set -euo pipefail

DOT_DIR="${0:A:h:h:h}"
LABEL="com.user.screenshots-to-photos"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
SRC_DIR="$DOT_DIR/tools/screenshots-to-photos"
# Outside ~/code so a sandboxed agent cannot replace the binary that holds Photos access.
BIN="$HOME/.local/libexec/screenshots-to-photos/screenshots-to-photos"
STATE_DIR="$HOME/.local/state/screenshots-to-photos"
WATCH_DIR="$HOME/Screenshots"

uninstall() {
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
    if [[ -f "$PLIST" ]]; then
        mv "$PLIST" "$PLIST.disabled"
        print "Moved the LaunchAgent to $PLIST.disabled"
    fi
}

if [[ "$(uname -s)" != Darwin ]]; then
    print "screenshots-to-photos is macOS-only. Skipping."
    exit 0
fi

if [[ "${1:-}" == --uninstall ]]; then
    uninstall
    print "Photos keeps what was imported; the ledger stays at $STATE_DIR/imported.tsv"
    exit 0
fi

if [[ ! -d "$WATCH_DIR" ]]; then
    print "No $WATCH_DIR yet (config/macos_settings.sh creates it). Skipping."
    exit 0
fi

mkdir -p "${BIN:h}" "$STATE_DIR" "${PLIST:h}"
# Rebuild only when the source content changes, not its mtime: a git checkout bumps mtimes,
# and every rebuild changes the code hash, which can make macOS drop the Photos grant.
src_hash=$(cat "$SRC_DIR/main.swift" "$SRC_DIR/Info.plist" | shasum -a 256 | cut -d' ' -f1)
if [[ ! -x "$BIN" || "$(cat "$STATE_DIR/build.sha256" 2>/dev/null)" != "$src_hash" ]]; then
    # The embedded Info.plist gives the binary a bundle id and the Photos usage text, which
    # macOS needs before it will show the access prompt for a tool launchd runs.
    swiftc -O -o "$BIN" "$SRC_DIR/main.swift" \
        -Xlinker -sectcreate -Xlinker __TEXT -Xlinker __info_plist -Xlinker "$SRC_DIR/Info.plist"
    # The linker's ad-hoc signature leaves the Info.plist unbound; re-sign so it is bound.
    codesign --force --sign - --identifier "$LABEL" "$BIN"
    print -r -- "$src_hash" > "$STATE_DIR/build.sha256"
    print "Built $BIN (new code hash: macOS may ask for Photos access again)"
fi

cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$LABEL</string>
    <key>ProgramArguments</key>
    <array>
        <string>$BIN</string>
    </array>
    <key>WatchPaths</key>
    <array>
        <string>$WATCH_DIR</string>
    </array>
    <key>StartInterval</key>
    <integer>600</integer>
    <key>RunAtLoad</key>
    <true/>
    <key>ProcessType</key>
    <string>Background</string>
    <key>StandardOutPath</key>
    <string>$STATE_DIR/agent.log</string>
    <key>StandardErrorPath</key>
    <string>$STATE_DIR/agent.log</string>
</dict>
</plist>
EOF

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
print "Loaded $LABEL; it logs to $STATE_DIR/agent.log"
print "If macOS asks, allow Photos access for screenshots-to-photos. Check progress with: $BIN --status"
