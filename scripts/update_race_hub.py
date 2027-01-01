#!/usr/bin/env python3
"""
Safe live updater for race_hub.json (HYROX & CrossFit News).
- Checks the official CrossFit Games 2027 JSON API and updates standings only once
  >= 10 scored 2027 athletes are published (preserving 2026 Finals until then).
- Logs reachability of CrossFit Open 2026 JSON API and HYROX results page.
- Never wipes existing hyrox_eu or hyrox_global data.
"""
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

JSON_PATH = Path(__file__).resolve().parent.parent / "race_hub.json"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json,text/html,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

CROSSFIT_GAMES_2027_URL = (
    "https://c3po.crossfit.com/api/leaderboards/v2/competitions/games/2027/leaderboards?division=1&page=1"
)
CROSSFIT_OPEN_2026_PROBE_URL = (
    "https://c3po.crossfit.com/api/leaderboards/v2/competitions/open/2026/leaderboards?division=1&page=1"
)
HYROX_SEASON_9_URL = "https://results.hyrox.com/season-9/"

COUNTRY_2_TO_3 = {
    "US": "USA", "CA": "CAN", "AU": "AUS", "GB": "GBR", "UK": "GBR",
    "FR": "FRA", "DE": "GER", "NL": "NED", "ES": "ESP", "IT": "ITA",
    "SE": "SWE", "NO": "NOR", "DK": "DEN", "FI": "FIN", "IS": "ISL",
    "AT": "AUT", "CH": "SUI", "BE": "BEL", "PL": "POL", "IE": "IRL",
    "NZ": "NZL", "BR": "BRA", "AR": "ARG", "MX": "MEX", "PT": "POR",
    "ZA": "RSA", "JP": "JPN", "KR": "KOR", "HU": "HUN", "CZ": "CZE",
}


def code2_to_flag(code2: str) -> str:
    c = (code2 or "").upper()
    if len(c) == 2 and c.isalpha():
        return chr(0x1F1E6 + ord(c[0]) - ord("A")) + chr(0x1F1E6 + ord(c[1]) - ord("A"))
    return "🌍"


def fetch_text(url: str) -> str | None:
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status != 200:
                print(f"[WARN] HTTP {resp.status} for {url}")
                return None
            body = resp.read().decode("utf-8", errors="ignore")
            low = body.lower()
            if "just a moment" in low or "cf-browser-verification" in low:
                print(f"[SKIP] Cloudflare challenge on {url}")
                return None
            return body
    except Exception as exc:
        print(f"[WARN] Could not fetch {url}: {exc}")
        return None


def probe_sources() -> None:
    open_raw = fetch_text(CROSSFIT_OPEN_2026_PROBE_URL)
    if open_raw:
        try:
            open_json = json.loads(open_raw)
            rows = open_json.get("leaderboardRows", [])
            print(f"[PROBE] CrossFit Open 2026 API reachable: {len(rows)} rows")
        except Exception as exc:
            print(f"[PROBE] CrossFit Open 2026 API parse error: {exc}")

    hyrox_raw = fetch_text(HYROX_SEASON_9_URL)
    if hyrox_raw:
        print(f"[PROBE] HYROX season-9 reachable: {len(hyrox_raw)} bytes")


def fetch_crossfit_games_2027() -> list[dict]:
    raw = fetch_text(CROSSFIT_GAMES_2027_URL)
    if not raw:
        return []
    try:
        payload = json.loads(raw)
    except Exception as exc:
        print(f"[SKIP] CrossFit Games 2027 invalid JSON: {exc}")
        return []

    rows = payload.get("leaderboardRows", [])
    entries = []
    for row in rows:
        rank_str = str(row.get("overallRank", "")).strip()
        score_str = str(row.get("overallScore", "")).strip()
        entrant = row.get("entrant") or {}
        name = (entrant.get("competitorName") or "").strip()
        cc2 = (entrant.get("countryOfOriginCode") or "").upper()
        if not rank_str.isdigit() or not score_str.isdigit() or not name:
            continue
        pts = int(score_str)
        if pts <= 0:
            continue
        entries.append({
            "position": int(rank_str),
            "rider": name,
            "countryFlag": code2_to_flag(cc2),
            "countryCode": COUNTRY_2_TO_3.get(cc2, cc2 or "INT"),
            "team": "Individual Men",
            "points": pts,
            "gapToLeader": 0,
            "seriesId": "crossfit",
        })
        if len(entries) >= 15:
            break

    if len(entries) < 10 or entries[0]["position"] != 1:
        print(f"[INFO] CrossFit Games 2027 not yet populated ({len(entries)} scored rows); keeping 2026 Finals.")
        return []

    leader_pts = entries[0]["points"]
    for e in entries:
        e["gapToLeader"] = e["points"] - leader_pts
    return entries


def main() -> int:
    if not JSON_PATH.exists():
        print(f"[ERROR] {JSON_PATH} does not exist.")
        return 1

    probe_sources()

    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    old_series_dump = json.dumps(data.get("series", []), sort_keys=True, ensure_ascii=False)

    cf_entries = fetch_crossfit_games_2027()
    if cf_entries:
        for series in data.get("series", []):
            if series.get("id") == "crossfit":
                series["standings"] = cf_entries
                series["standingsSeason"] = 2027
                series["standingsSubtitle"] = "2027 CrossFit Games • Official API"
                print(f"[OK] crossfit: updated {len(cf_entries)} entries")

    new_series_dump = json.dumps(data.get("series", []), sort_keys=True, ensure_ascii=False)
    if new_series_dump != old_series_dump:
        data["version"] = max(int(data.get("version", 0)), 3) + 1
        data["updatedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        JSON_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[UPDATED] race_hub.json -> version {data['version']} ({data['updatedAt']})")
    else:
        print("[NOOP] race_hub.json stays safely unchanged (2026 Finals preserved until 2027 scores launch).")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
