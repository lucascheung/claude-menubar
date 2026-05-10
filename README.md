# claude-menubar

A tiny macOS menu bar widget that shows your Claude Code plan usage — the same percentage Anthropic shows in the Claude desktop app, refreshed every 30 seconds.

![claude-menubar in the macOS menu bar](screenshot.png)

Click for a dropdown with the 5-hour session %, 7-day total, Opus / Sonnet breakdown, and reset countdowns.

## Install

Requires [Homebrew](https://brew.sh) and [Claude Code](https://claude.com/claude-code) (signed in).

```bash
git clone https://github.com/lucascheung/claude-menubar.git
cd claude-menubar
./install.sh
```

The installer will:

1. Install [SwiftBar](https://swiftbar.app) via Homebrew if it isn't already.
2. Copy the plugin into `~/Library/Application Support/SwiftBar/Plugins/`.
3. Launch SwiftBar.

You should see `C ##%` in your menu bar within ~30 seconds.

## How it works

`claude-menubar` reads your existing Claude Code OAuth credentials from the macOS Keychain and queries `api.anthropic.com/api/oauth/usage` — the same endpoint the Claude desktop app uses internally. **No additional credentials, API keys, or sign-ins required.**

When the OAuth access token nears expiry, the plugin refreshes it automatically and writes the rotated tokens back to the same Keychain entry — so Claude Code itself stays signed in too.

## Refresh interval

The `30s` in the filename `claude-usage.30s.py` is the SwiftBar refresh cadence. To change it:

```bash
cd ~/Library/Application\ Support/SwiftBar/Plugins
mv claude-usage.30s.py claude-usage.1m.py
```

SwiftBar accepts `s` (seconds), `m` (minutes), `h` (hours), and `d` (days) suffixes.

## What's in the dropdown

- **Plan tier** — e.g. `max / default_claude_max_5x`
- **5-hour session** — % consumed of your rolling 5-hour quota, with reset countdown
- **7-day total** — % of your weekly Max plan budget, plus per-model breakdown when applicable
- **Refresh now** — force an immediate poll

The menu bar icon color shifts based on 5-hour usage:

| Usage | Color |
| --- | --- |
| 0–39% | green |
| 40–69% | gold |
| 70–89% | orange |
| 90%+   | red |

## Uninstall

```bash
./uninstall.sh
```

This removes the plugin file. SwiftBar and your credential backups (`~/.config/claude-menubar/`) are left in place; the uninstaller prints commands to remove them if you want.

## Troubleshooting

**`C ?` in the menu bar** — no Claude Code credentials found. Run `claude` in a terminal and sign in.

**`C !` with "API HTTP 401"** — the OAuth refresh token is rejected. Sign in again with `claude`. This is rare; refresh tokens last months.

**Nothing shows up after install** — check that SwiftBar is running (`pgrep SwiftBar`). On first launch macOS may quarantine it; approve in **System Settings → Privacy & Security**, then `open -a SwiftBar`.

**Wrong plugins folder** — SwiftBar prompts for a folder on first launch. If you picked something other than `~/Library/Application Support/SwiftBar/Plugins`, either move the plugin there manually, or change SwiftBar's preference back via the gear menu.

## Privacy

- All requests go directly from your machine to `api.anthropic.com` and `platform.claude.com`.
- The plugin does not transmit, log, or store anything outside the standard Keychain entry that Claude Code already uses.
- Source is a single ~200-line Python file — read it before installing if you'd like.

## License

MIT — see [LICENSE](LICENSE).

## Disclaimer

This is a personal utility, not affiliated with or endorsed by Anthropic. The `/api/oauth/usage` endpoint is undocumented and may change without notice.
