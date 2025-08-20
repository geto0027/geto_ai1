# poster_v2/main.py
from google.cloud import storage
from google.api_core.exceptions import PreconditionFailed
_storage = storage.Client()
import os, json, requests, datetime, traceback
from typing import List, Dict, Any, Tuple
from zoneinfo import ZoneInfo

# local imports
from shared.gcs import read_json_gcs, read_json_local
from poster_v2.formatters import generate_data_room_message, format_message
from poster_v2.tiering import assign_tier, tier_band, free_play_window
from shared.bankroll import stake_units

# dotenv optional (noop on Cloud)
try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=".env")
except Exception:
    pass

# --- utils ------------------------------------------------------------
ET_TZ = ZoneInfo("America/New_York")
LEAGUE_TO_BLOB = {
    "epl":        "soccer_epl_full_slate.json",
    "la_liga":    "soccer_la_liga_full_slate.json",
    "bundesliga": "soccer_bundesliga_full_slate.json",
    "serie_a":    "soccer_serie_a_full_slate.json",
    "ligue_1":    "soccer_ligue_1_full_slate.json",
}

def _claim_post_marker(bucket: str, league: str, date: str, ttl_hours: int = 36) -> bool:
    """
    Try to create a one-time marker in GCS. Returns True if we successfully
    claimed the marker (i.e., we should proceed). Returns False if it already
    exists (i.e., skip to avoid duplicate post).
    """
    key = f"markers/{league}/{date}.posted"
    b = _storage.bucket(bucket)
    bl = b.blob(key)

    # Optional: if it exists and is 'fresh', treat as duplicate
    if bl.exists():
        try:
            if bl.updated:
                age_hours = (datetime.datetime.now(datetime.timezone.utc) - bl.updated).total_seconds() / 3600.0
                if age_hours < ttl_hours:
                    return False
        except Exception:
            return False  # be conservative

    try:
        # Create atomically only if not exists.
        bl.upload_from_string("1", if_generation_match=0)
        return True
    except PreconditionFailed:
        # Someone created it between exists() and now — treat as duplicate.
        return False


def _today_et_str() -> str:
    return datetime.datetime.now(ET_TZ).strftime("%Y-%m-%d")

def _blob_for(league: str, date: str) -> str:
    league = (league or "epl").lower()
    blob = LEAGUE_TO_BLOB.get(league)
    if not blob:
        # default to EPL if unknown
        blob = LEAGUE_TO_BLOB["epl"]
    return f"outputs/daily/{date}/{blob}"

def send_to_telegram(text: str, chat_id_env: str):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ[chat_id_env]
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    r = requests.post(url, json=payload, timeout=20)
    r.raise_for_status()
    return r.json()

# --- validation --------------------------------------------------------
def _validate_match(m: Dict[str, Any]) -> Tuple[bool, str]:
    need = ["date", "home", "away"]
    for k in need:
        if k not in m:
            return False, f"missing key '{k}'"
    # not hard‑failing on probs/markets to allow Data Room only days
    return True, "ok"

def _load_matches(bucket: str, blob: str) -> List[Dict[str, Any]]:
    # prefer GCS in cloud; keep local helper for local tests
    return read_json_gcs(bucket, blob)

# --- pick building -----------------------------------------------------
def _collect_official_picks(matches: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    picks = []
    for m in matches:
        for c in m.get("official_candidates", []) or []:
            t = assign_tier(c.get("sport") or "soccer", c.get("market") or "", float(c.get("prob", 0.0)))
            if not t:
                continue
            band = tier_band(c.get("sport") or "soccer", c.get("market") or "")
            picks.append({
                **c,
                "tier": t,
                "team": c.get("selection"),
                "desc": f"{m['home']} vs {m['away']}",
                "band": band,
            })
    return picks

def _apply_stakes(picks: List[Dict[str, Any]], bankroll_units: float = 100.0):
    for p in picks:
        band = p.pop("band") if "band" in p else tier_band(p["sport"], p["market"])
        p["stake_units"] = stake_units(p["tier"], float(p["prob"]), band, bankroll_units=bankroll_units)

def _split_free_vs_vip(picks: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    FREE PLAY window lies strictly between REGULAR and VIP thresholds.
    We keep the assigned 'tier' as-is for formatting, but route by window:
      - between (regular, vip): FREE channel
      - otherwise: VIP channel (includes supermax/pod/vip + regular that we keep private)
    """
    free, vip = [], []
    for p in picks:
        lo, hi = free_play_window(p["sport"], p["market"])
        if float(p["prob"]) > lo and float(p["prob"]) < hi:
            free.append(p)
        else:
            vip.append(p)
    return free, vip

def _format_exclusive(date_str: str, picks: List[Dict[str, Any]]) -> str:
    order = {"supermax": 0, "pod": 1, "vip": 2, "regular": 3}
    picks_sorted = sorted(picks, key=lambda x: (order.get(x["tier"], 9), -float(x["prob"])))
    header = f"🔥 Geto Exclusive — {date_str} | v1.0"
    return format_message(header, picks_sorted)

def _format_free(date_str: str, picks: List[Dict[str, Any]]) -> str:
    # concise public post
    order = {"regular": 0, "vip": 1, "pod": 2, "supermax": 3}
    picks_sorted = sorted(picks, key=lambda x: (order.get(x["tier"], 9), -float(x["prob"])))
    lines = []
    for p in picks_sorted[:6]:  # cap length for public
        pct = f"{round(100*float(p['prob']))}%"
        lines.append(f"• {p['desc']} — <b>{p['market']}</b>: {p['selection']} ({p.get('odds','')}) @ {pct}")
    header = f"🎯 GETO FREE PLAY — {date_str}"
    body = "\n".join(lines) if lines else "No mid‑tier edges today."
    return f"{header}\n{body}\n\n🔥 More picks in @GetoPicks_Exclusive"

# --- top-level flow ----------------------------------------------------
def _post_data_room(league_title: str, date_str: str, matches: List[Dict[str, Any]]):
    msg = generate_data_room_message(league_title.upper(), date_str, matches)
    return send_to_telegram(msg, "DATA_ROOM_CHAT_ID")

def _post_free_and_vip(date_str: str, picks_all: List[Dict[str, Any]]):
    # stakes first (so both messages include units)
    _apply_stakes(picks_all, bankroll_units=100.0)
    free, vip = _split_free_vs_vip(picks_all)

    # FREE
    if free:
        free_msg = _format_free(date_str, free)
        send_to_telegram(free_msg, "FREE_PLAY_CHAT_ID")

    # VIP (always post if any viable)
    if vip:
        vip_msg = _format_exclusive(date_str, vip)
        send_to_telegram(vip_msg, "VIP_CHAT_ID")

    return {"free_count": len(free), "vip_count": len(vip)}

def _post_admin_log(ok: bool, text: str):
    try:
        icon = "✅" if ok else "❌"
        msg = f"{icon} {text}"
        send_to_telegram(msg, "ADMIN_LOGS_CHAT_ID")
    except Exception:
        # last resort: swallow, do not crash the function on admin log failure
        pass

# ============================================
# Cloud Function handler
def predict_post_to_telegram(request):
    """
    HTTP Cloud Function (2nd gen).
    Body (JSON):
      {
        "league": "epl",           # optional (default: "epl")
        "date": "YYYY-MM-DD",      # optional (default: today ET)
        "force": true|false        # optional, bypass idempotency marker
      }

    Returns a JSON dict describing what happened.
    """
    try:
        # --- parse inputs
        args = request.get_json(silent=True) or {}
        league = (args.get("league") or "epl").lower()
        date = args.get("date") or _today_et_str()
        bucket = os.environ["BUCKET"]

        # --- idempotency guard (skip if we've already posted for league+date)
        force = bool(args.get("force"))
        if not force and not _claim_post_marker(bucket, league, date):
            _post_admin_log(True, f"{league.upper()} {date} skipped — already posted")
            return {
                "ok": True,
                "skipped": True,
                "reason": "already_posted",
                "league": league,
                "date": date,
            }

        # --- load slate from GCS
        blob = _blob_for(league, date)
        matches = _load_matches(bucket, blob)
        if not isinstance(matches, list) or not matches:
            _post_admin_log(False, f"{league.upper()} {date} empty slate or bad JSON ({blob})")
            return {
                "ok": False,
                "error": "empty_slate",
                "league": league,
                "date": date,
                "blob": blob,
            }

        # --- soft validate each match (does not block; just logs if odd)
        bad = []
        for i, m in enumerate(matches):
            valid, why = _validate_match(m)
            if not valid:
                bad.append(f"{i}: {why}")
        if bad:
            _post_admin_log(False, f"{league.upper()} {date} validation warnings: " + "; ".join(bad))

        # --- 1) always post Data Room
        _post_data_room(league, matches[0]["date"], matches)

        # --- 2) collect official picks and post Free/VIP (with tiering + stakes)
        picks = _collect_official_picks(matches)
        if not picks:
            _post_admin_log(True, f"{league.upper()} {date} posted Data Room; no candidates for picks")
            return {
                "ok": True,
                "note": "no_candidates",
                "league": league,
                "date": date,
                "blob": blob,
            }

        counts = _post_free_and_vip(matches[0]["date"], picks)

        # --- success response
        return {
            "ok": True,
            "league": league,
            "date": matches[0]["date"],
            "blob": blob,
            **counts,  # e.g. {"free_count": X, "vip_count": Y}
        }

    except Exception as e:
        # surface error & log to admin
        _post_admin_log(False, f"ERROR {type(e).__name__}: {e}")
        return {
            "ok": False,
            "error": f"{type(e).__name__}",
            "message": str(e),
        }
