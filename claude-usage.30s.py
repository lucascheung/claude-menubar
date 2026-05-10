#!/usr/bin/env python3
# <xbar.title>Claude Usage</xbar.title>
# <xbar.version>v1.0.0</xbar.version>
# <xbar.author>claude-menubar contributors</xbar.author>
# <xbar.author.github>claude-menubar</xbar.author.github>
# <xbar.desc>Shows your Claude Code 5h and 7d plan usage % in the menu bar.</xbar.desc>
# <xbar.image>https://raw.githubusercontent.com/lucascheung/claude-menubar/main/screenshot.png</xbar.image>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
"""
claude-menubar — macOS menu bar widget for Claude Code plan usage.

Reads OAuth credentials from macOS Keychain (the same entry Claude Code itself
uses), queries the official Anthropic /api/oauth/usage endpoint, and refreshes
the access token automatically when it nears expiry.
"""
import datetime
import json
import os
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.request

CLIENT_ID = "9d1c250a-e61b-44d9-88ed-5944d1962f5e"
TOKEN_URL = "https://platform.claude.com/v1/oauth/token"
USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
KEYCHAIN_SERVICE = "Claude Code-credentials"
USER_AGENT = "claude-cli/2.1.138 (external, cli)"
REFRESH_BUFFER_MS = 5 * 60 * 1000  # refresh if expiring within 5 min
CACHE_DIR = pathlib.Path.home() / ".config" / "claude-menubar"
CACHE_FILE = CACHE_DIR / "usage-cache.json"
BACKUP_DIR = CACHE_DIR / "backups"
CACHE_FRESH_SEC = 30        # serve cache without re-fetching if newer than this
CACHE_STALE_SEC = 30 * 60   # show cache (with stale indicator) up to this age on errors


def emit(title, lines):
    print(title)
    print("---")
    for ln in lines:
        print(ln)
    print("---")
    print("Refresh now | refresh=true")
    sys.exit(0)


def emit_error(title, message, hint=None):
    lines = [f"{message} | color=red"]
    if hint:
        lines.append(hint)
    emit(title, lines)


def keychain_account():
    """Read the account name (acct) from the existing keychain entry."""
    r = subprocess.run(
        ["/usr/bin/security", "find-generic-password", "-s", KEYCHAIN_SERVICE],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        return None
    for line in r.stdout.splitlines():
        line = line.strip()
        if line.startswith('"acct"'):
            # format: "acct"<blob>="username"
            value = line.split("=", 1)[1].strip()
            return value.strip('"')
    return None


def keychain_read():
    r = subprocess.run(
        ["/usr/bin/security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-w"],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        return None
    return r.stdout.strip()


def keychain_write(account, blob):
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    backup = BACKUP_DIR / f"creds-{int(time.time())}.json"
    backup.write_text(blob)
    for old in sorted(BACKUP_DIR.glob("creds-*.json"))[:-5]:
        old.unlink()
    r = subprocess.run(
        ["/usr/bin/security", "add-generic-password", "-U",
         "-s", KEYCHAIN_SERVICE, "-a", account, "-w", blob],
        capture_output=True, text=True,
    )
    return r.returncode == 0, r.stderr


def http_json(url, method="GET", headers=None, body=None):
    h = {"Accept": "application/json", "User-Agent": USER_AGENT}
    if headers:
        h.update(headers)
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except Exception:
            return e.code, None
    except Exception as e:
        return None, {"error": str(e)}


def refresh_access_token(account, creds):
    rt = creds.get("claudeAiOauth", {}).get("refreshToken")
    if not rt:
        return False, "no refresh_token in keychain"
    code, body = http_json(TOKEN_URL, method="POST", body={
        "grant_type": "refresh_token",
        "refresh_token": rt,
        "client_id": CLIENT_ID,
    })
    if code != 200 or not body or "access_token" not in body:
        return False, f"refresh HTTP {code}"
    oauth = creds["claudeAiOauth"]
    oauth["accessToken"] = body["access_token"]
    if body.get("refresh_token"):
        oauth["refreshToken"] = body["refresh_token"]
    if body.get("expires_in"):
        oauth["expiresAt"] = int(time.time() * 1000) + int(body["expires_in"]) * 1000
    if body.get("scope"):
        s = body["scope"]
        oauth["scopes"] = s.split() if isinstance(s, str) else s
    creds["claudeAiOauth"] = oauth
    ok, err = keychain_write(account, json.dumps(creds))
    if not ok:
        return False, f"keychain write failed: {err}"
    return True, "refreshed"


def reset_in(iso):
    if not iso:
        return ""
    try:
        t = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00"))
        now = datetime.datetime.now(datetime.timezone.utc)
        mins = max(0, int((t - now).total_seconds() // 60))
        return f"{mins // 60}h {mins % 60}m" if mins >= 60 else f"{mins}m"
    except Exception:
        return ""


def cache_read():
    try:
        return json.loads(CACHE_FILE.read_text())
    except Exception:
        return None


def cache_write(usage, sub_type, tier):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(json.dumps({
        "ts": int(time.time()),
        "usage": usage,
        "subscriptionType": sub_type,
        "rateLimitTier": tier,
    }))


def render(usage, sub_type, tier, stale_seconds=None, error_note=None):
    fh = (usage.get("five_hour") or {})
    sd = (usage.get("seven_day") or {})
    op = (usage.get("seven_day_opus") or {})
    so = (usage.get("seven_day_sonnet") or {})

    fh_pct = int(round(fh.get("utilization", 0)))
    sd_pct = int(round(sd.get("utilization", 0)))

    if   fh_pct >= 90: color = "red"
    elif fh_pct >= 70: color = "orange"
    elif fh_pct >= 40: color = "goldenrod"
    else:              color = "green"

    plan = " / ".join(p for p in (sub_type, tier) if p) or "Claude"

    title = f"C {fh_pct}%" + (" *" if stale_seconds is not None else "")
    lines = [
        f"Plan: {plan} | color={color} size=12",
    ]
    if stale_seconds is not None:
        mins = stale_seconds // 60
        age = f"{mins}m ago" if mins > 0 else f"{stale_seconds}s ago"
        lines.append(f"⚠ Showing cached data ({age}) | color=goldenrod size=11")
        if error_note:
            lines.append(f"  {error_note} | color=goldenrod size=11")
    lines.append("---")
    lines.append(f"5-hour session: {fh_pct}% | color={color} size=13")
    if fh.get("resets_at"):
        lines.append(f"Resets in {reset_in(fh['resets_at'])}")
    lines.append("---")
    lines.append(f"7-day total: {sd_pct}%")
    if op:
        lines.append(f"  • Opus: {int(round(op.get('utilization', 0)))}%")
    if so:
        lines.append(f"  • Sonnet: {int(round(so.get('utilization', 0)))}%")
    if sd.get("resets_at"):
        lines.append(f"Resets in {reset_in(sd['resets_at'])}")
    emit(title, lines)


def fetch_usage(token):
    return http_json(USAGE_URL, headers={
        "Authorization": f"Bearer {token}",
        "anthropic-beta": "oauth-2025-04-20",
    })


def serve_cache_or_error(error_note, fallback_title="C !", fallback_msg=""):
    """If we have a recent-ish cache, show it with a stale indicator. Else error."""
    cache = cache_read()
    if cache and cache.get("usage"):
        age = int(time.time()) - int(cache.get("ts", 0))
        if age < CACHE_STALE_SEC:
            render(cache["usage"], cache.get("subscriptionType", ""),
                   cache.get("rateLimitTier", ""),
                   stale_seconds=age, error_note=error_note)
    emit_error(fallback_title, fallback_msg or error_note)


def main():
    account = keychain_account()
    if not account:
        emit_error("C ?", "No Claude credentials in Keychain",
                   "Sign in: claude | shell=claude terminal=true")

    raw = keychain_read()
    if not raw:
        emit_error("C ?", "Could not read credentials",
                   "Sign in: claude | shell=claude terminal=true")

    try:
        creds = json.loads(raw)
    except Exception as e:
        emit_error("C !", f"Bad credentials JSON: {e}")

    oauth = creds.get("claudeAiOauth", {})
    if not oauth.get("accessToken"):
        emit_error("C ?", "No accessToken — sign in to Claude Code",
                   "Sign in: claude | shell=claude terminal=true")

    # Cache hit: serve recent data without hitting the API at all
    cache = cache_read()
    now = int(time.time())
    if cache and (now - int(cache.get("ts", 0))) < CACHE_FRESH_SEC and cache.get("usage"):
        render(cache["usage"], cache.get("subscriptionType", ""), cache.get("rateLimitTier", ""))

    # Honor any active backoff (e.g. after a previous 429) — serve cache, skip API
    if cache and int(cache.get("backoff_until", 0)) > now and cache.get("usage"):
        age = now - int(cache.get("ts", 0))
        if age < CACHE_STALE_SEC:
            render(cache["usage"], cache.get("subscriptionType", ""),
                   cache.get("rateLimitTier", ""),
                   stale_seconds=age, error_note="Backing off after rate limit")

    # Pre-emptive refresh
    exp = oauth.get("expiresAt") or 0
    now_ms = now * 1000
    if exp and (exp - now_ms) < REFRESH_BUFFER_MS:
        ok, _ = refresh_access_token(account, creds)
        if ok:
            oauth = creds["claudeAiOauth"]

    code, body = fetch_usage(oauth["accessToken"])

    # Reactive refresh on 401
    if code == 401:
        ok, msg = refresh_access_token(account, creds)
        if ok:
            oauth = creds["claudeAiOauth"]
            code, body = fetch_usage(oauth["accessToken"])
        else:
            serve_cache_or_error(f"Token refresh failed ({msg})",
                                 fallback_msg="Sign in again: claude")

    # Rate limited: set backoff and fall back to cache
    if code == 429:
        # Persist a 2-minute backoff so we stop hammering the API
        if cache is None:
            cache = {}
        cache["backoff_until"] = now + 120
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            CACHE_FILE.write_text(json.dumps(cache))
        except Exception:
            pass
        serve_cache_or_error("Rate limited (HTTP 429) — backing off 2 min")
    if code != 200 or not body:
        serve_cache_or_error(f"API HTTP {code}")

    sub_type = oauth.get("subscriptionType", "")
    tier = oauth.get("rateLimitTier", "")
    cache_write(body, sub_type, tier)
    render(body, sub_type, tier)


if __name__ == "__main__":
    main()
