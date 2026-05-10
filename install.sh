#!/bin/bash
# claude-menubar installer
set -euo pipefail

PLUGIN_DIR="$HOME/Library/Application Support/SwiftBar/Plugins"
PLUGIN_NAME="claude-usage.30s.py"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$SCRIPT_DIR/$PLUGIN_NAME"

bold()   { printf "\033[1m%s\033[0m\n" "$1"; }
green()  { printf "\033[32m%s\033[0m\n" "$1"; }
yellow() { printf "\033[33m%s\033[0m\n" "$1"; }
red()    { printf "\033[31m%s\033[0m\n" "$1" >&2; }

if [[ "$(uname)" != "Darwin" ]]; then
  red "Error: claude-menubar is macOS only."
  exit 1
fi

if [[ ! -f "$SRC" ]]; then
  red "Error: $PLUGIN_NAME not found alongside this script."
  exit 1
fi

bold "Installing claude-menubar..."

# 1. Homebrew check
if ! command -v brew >/dev/null 2>&1; then
  red "Homebrew is required. Install it first: https://brew.sh"
  exit 1
fi

# 2. SwiftBar (install if missing)
if [[ ! -d /Applications/SwiftBar.app ]]; then
  yellow "SwiftBar not found — installing via Homebrew..."
  brew install --cask swiftbar
else
  green "SwiftBar already installed."
fi

# 3. Plugins directory
mkdir -p "$PLUGIN_DIR"

# 4. Copy plugin
cp "$SRC" "$PLUGIN_DIR/$PLUGIN_NAME"
chmod +x "$PLUGIN_DIR/$PLUGIN_NAME"
green "Installed plugin → $PLUGIN_DIR/$PLUGIN_NAME"

# 5. Point SwiftBar at the plugins directory (no-op if already configured)
defaults write com.ameba.SwiftBar PluginDirectory "$PLUGIN_DIR" 2>/dev/null || true
defaults write com.ameba.SwiftBar PluginDirectoryResolvedURL -string "$PLUGIN_DIR" 2>/dev/null || true

# 6. Launch / refresh
if pgrep -x SwiftBar >/dev/null; then
  open "swiftbar://refreshallplugins" 2>/dev/null || true
  green "SwiftBar refreshed."
else
  open -a SwiftBar
  green "SwiftBar launched."
fi

echo
bold "✓ Done."
echo
echo "Look for 'C ##%' in your menu bar (top-right of screen)."
echo "Click it for the dropdown with 5-hour and 7-day breakdown."
echo
echo "If you see 'C ?', sign in with Claude Code first:"
echo "  claude"
echo
echo "On first launch, macOS may ask you to allow SwiftBar."
echo "Approve it in System Settings → Privacy & Security."
