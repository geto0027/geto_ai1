# shared/bankroll.py

TIER_UNIT_CAPS = {
    "supermax": 5.0,
    "pod": 4.0,        # Play Of the Day
    "vip": 3.0,
    "regular": 2.0,
}

BAND_BASE = {
    "ml": 1.00,
    "spread": 0.90,
    "totals": 0.85,
    "team_total": 0.80,
    "btts": 0.80,
    "alt": 0.75,
}

def stake_units(tier: str, prob: float, band: str, bankroll_units: float = 100.0) -> float:
    """
    Return stake size in units, capped by tier cap.
    - tier: 'supermax' | 'pod' | 'vip' | 'regular'
    - prob: model probability 0..1
    - band: normalized market band ('ml','spread','totals','team_total','btts','alt')
    """
    tier = (tier or "").lower()
    cap = TIER_UNIT_CAPS.get(tier, 1.0)
    base = BAND_BASE.get(band, 0.8)

    p = max(0.0, min(1.0, float(prob)))
    raw = 0.5 + (p - 0.55) * 10 * base      # ~0.5U at 55%; scales with prob; softened by band
    units = max(0.25, raw)                  # floor
    return round(min(units, cap), 2)
