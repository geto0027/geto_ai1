# poster_v2/formatters.py

def _pct(p: float) -> str:
    try:
        return f"{round(float(p)*100):d}%"
    except Exception:
        return "—"

def format_message(header: str, picks: list[dict]) -> str:
    """
    picks items expect keys:
      sport, market, team/selection, prob (0..1), tier, stake_units (optional), desc (match)
      optional: odds
    """
    lines = [header, ""]
    for p in picks:
        desc = p.get("desc")
        if desc:
            lines.append(desc)
        team = p.get("team") or p.get("selection") or ""
        odds = p.get("odds")
        line = f"• {p['market']}: {team}"
        if odds:
            line += f" ({odds})"
        line += f" — {_pct(p['prob'])}"
        tags = []
        if p.get("tier"):
            tags.append(p['tier'].upper())
        if p.get("stake_units") is not None:
            tags.append(f"{p['stake_units']:.1f}U")
        if tags:
            line += "  [" + " | ".join(tags) + "]"
        lines.append(line)
        lines.append("")  # spacer
    return "\n".join(lines).strip()

def generate_data_room_message(league: str, date: str, matches: list[dict]) -> str:
    """
    matches items expect keys:
      home, away, probs{home,draw,away}, totals (dict), team_totals (dict), btts (float)
    """
    out = [f"📊 GETO DATA ROOM — {league.upper()} — {date}", ""]
    for m in matches:
        home, away = m["home"], m["away"]
        out.append(f"🆚 {home} vs {away}")

        pr = m.get("probs") or {}
        if pr:
            out.append(
                f"   • 1X2: {home} {_pct(pr.get('home',0))}  |  Draw {_pct(pr.get('draw',0))}  |  {away} {_pct(pr.get('away',0))}"
            )

        tot = m.get("totals") or {}
        if tot:
            parts = []
            for k, v in tot.items():  # e.g. {"O2_5":0.61,"U2_5":0.39}
                label = k.replace("_", ".").upper()
                parts.append(f"{label} {_pct(v)}")
            if parts:
                out.append("   • Totals: " + "  |  ".join(parts))

        tt = m.get("team_totals") or {}
        if tt:
            tt_parts = []
            if "home" in tt:
                for k, v in tt["home"].items():
                    tt_parts.append(f"{home} {k.replace('_','.').upper()} {_pct(v)}")
            if "away" in tt:
                for k, v in tt["away"].items():
                    tt_parts.append(f"{away} {k.replace('_','.').upper()} {_pct(v)}")
            if tt_parts:
                out.append("   • Team Totals: " + "  |  ".join(tt_parts))

        if m.get("btts") is not None:
            out.append(f"   • BTTS Yes {_pct(m['btts'])}")

        out.append("")  # spacer
    return "\n".join(out).rstrip()
