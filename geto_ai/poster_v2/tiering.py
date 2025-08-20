# poster_v2/tiering.py
from typing import Dict, Optional

# Map raw market names -> normalized bands used by staking + thresholds
MARKET_TO_BAND = {
    # moneylines
    "ml": "ml", "moneyline": "ml", "1x2": "ml",
    # point spreads / handicaps
    "spread": "spread", "handicap": "spread", "ah": "spread",
    # totals
    "totals": "totals", "total": "totals", "o/u": "totals",
    "goal line": "totals", "total goals": "totals",
    # team totals
    "team total": "team_total", "team_total": "team_total",
    # both teams to score
    "btts": "btts", "both teams to score": "btts",
    # alt lines (catch‑all)
    "alt": "alt", "alt-line": "alt", "alt line": "alt",
}

def _norm_band(market: str) -> str:
    m = (market or "").strip().lower()
    if m in MARKET_TO_BAND:
        return MARKET_TO_BAND[m]
    for k, v in MARKET_TO_BAND.items():
        if k in m:
            return v
    return "totals"  # safe default

def tier_band(sport: str, market: str) -> str:
    return _norm_band(market)

# === Tier thresholds (per sport, per band) ===
# Order: SUPERMAX > POD > VIP > REGULAR; below REGULAR => None
THRESHOLDS: Dict[str, Dict[str, Dict[str, float]]] = {
    "soccer": {
        "ml":        {"supermax": 0.90, "pod": 0.88, "vip": 0.84, "regular": 0.78},
        "totals":    {"supermax": 0.90, "pod": 0.86, "vip": 0.82, "regular": 0.76},
        "team_total":{"supermax": 0.90, "pod": 0.86, "vip": 0.82, "regular": 0.76},
        "btts":      {"supermax": 0.90, "pod": 0.86, "vip": 0.82, "regular": 0.76},
        "spread":    {"supermax": 0.90, "pod": 0.86, "vip": 0.82, "regular": 0.76},
        "alt":       {"supermax": 0.92, "pod": 0.88, "vip": 0.84, "regular": 0.78},
    },
    "nfl": {
        "ml":        {"supermax": 0.88, "pod": 0.86, "vip": 0.82, "regular": 0.76},
        "spread":    {"supermax": 0.88, "pod": 0.84, "vip": 0.80, "regular": 0.74},
        "totals":    {"supermax": 0.88, "pod": 0.84, "vip": 0.80, "regular": 0.74},
        "team_total":{"supermax": 0.88, "pod": 0.84, "vip": 0.80, "regular": 0.74},
        "btts":      {"supermax": 0.90, "pod": 0.86, "vip": 0.82, "regular": 0.76},
        "alt":       {"supermax": 0.90, "pod": 0.86, "vip": 0.82, "regular": 0.76},
    },
    "ncaaf": {
        "ml":        {"supermax": 0.90, "pod": 0.86, "vip": 0.82, "regular": 0.76},
        "spread":    {"supermax": 0.90, "pod": 0.86, "vip": 0.82, "regular": 0.76},
        "totals":    {"supermax": 0.90, "pod": 0.86, "vip": 0.82, "regular": 0.76},
        "team_total":{"supermax": 0.90, "pod": 0.86, "vip": 0.82, "regular": 0.76},
        "alt":       {"supermax": 0.92, "pod": 0.88, "vip": 0.84, "regular": 0.78},
    },
}

def _get_thresholds(sport: str, band: str) -> Dict[str, float]:
    s = (sport or "").lower()
    b = (band or "totals").lower()
    sport_map = THRESHOLDS.get(s) or THRESHOLDS["soccer"]
    return sport_map.get(b) or sport_map["totals"]

def assign_tier(sport: str, market: str, prob: float) -> Optional[str]:
    """
    Return one of: 'supermax' | 'pod' | 'vip' | 'regular' | None
    """
    try:
        p = float(prob)
    except Exception:
        return None
    band = _norm_band(market)
    th = _get_thresholds(sport, band)
    if p >= th["supermax"]:
        return "supermax"
    if p >= th["pod"]:
        return "pod"
    if p >= th["vip"]:
        return "vip"
    if p >= th["regular"]:
        return "regular"
    return None

def free_play_window(sport: str, market: str):
    """
    FREE PLAY threshold lies between VIP and REGULAR.
    Returns (lower_bound, upper_bound).
    """
    band = _norm_band(market)
    th = _get_thresholds(sport, band)
    return (th["regular"], th["vip"])
