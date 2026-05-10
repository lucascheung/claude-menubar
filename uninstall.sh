#!/bin/bash
# claude-menubar uninstaller
set -euo pipefail

PLUGIN_DIR="$HOME/Library/Application Support/SwiftBar/Plugins"

# Remove any claude-usage.*.py variants (handles changed refresh intervals)
removed=0
for f in "$PLUGIN_DIR"/claude-usage.*.py; do
  [[ -e "$f" ]] || continue
  rm -f "$f"
  echo "Removed $(basename "$f")"
  removed=1
done

if [[ $removed -eq 0 ]]; then
  echo "No claude-menubar plugin files found in $PLUGIN_DIR"
fi

if pgrep -x SwiftBar >/dev/null; then
  open "swiftbar://refreshallplugins" 2>/dev/null || true
fi

echo
echo "✓ claude-menubar removed."
echo
echo "SwiftBar itself was kept (you may have other plugins)."
echo "To remove SwiftBar:           brew uninstall --cask swiftbar"
echo "To remove backup credentials: rm -rf ~/.config/claude-menubar"
