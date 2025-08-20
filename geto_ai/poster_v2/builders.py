# poster_v2/builders.py
from poster_v2.tiering import assign_tier, tier_band
from poster_v2.formatters import format_message

def build_exclusive_from_candidates(matches, bankroll_units=100):
    picks = []
    order = {"supermax":0, "pod":1, "vip":2, "regular":3}
    for m in matches:
        for c in m.get("official_candidates", []):
            tier = assign_tier(c["sport"], c["market"], c["prob"])
            if not tier:
                continue
            band = tier_band(c["sport"], c["market"])
            # stake units is added by caller (so bankroll logic can live in shared)
            picks.append({
                **c,
                "tier": tier,
                "team": c.get("selection"),
                "desc": f"{m['home']} vs {m['away']}",
                "band": band,  # pass along for staking
            })
    picks.sort(key=lambda x: (order[x["tier"]], -x["prob"]))
    header = f"🔥 Geto Exclusive — {matches[0]['date']} | v1.0"
    # the caller will have filled stake_units already if desired
    return format_message(header, picks)
