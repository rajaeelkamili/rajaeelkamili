#!/usr/bin/env python3
"""Fetch public GitHub activity and render the live profile visuals.

Outputs (dark + light variants):
  assets/pulse-{theme}.svg  -- 53-week contribution heatmap, streaks, momentum
  assets/dna-{theme}.svg    -- language breakdown by bytes + footprint
  assets/feed-{theme}.svg   -- latest public events
  assets/skyline-{theme}.svg -- isometric 53-week contribution skyline

Run locally or from GitHub Actions (see .github/workflows/pulse.yml).
On network failure the previously cached assets/source/github-data.json is
used, so the build stays reproducible offline.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from build_profile import (
    ASSETS, BASE_CSS, DARK, FONT_SPECS, LIGHT, THEMES, font_face, t,
)

USER = "rajaeelkamili"
API = "https://api.github.com"
UA = "rajae-profile-pulse"
DATA_FILE = ASSETS / "source" / "github-data.json"

# Extra palette entries that only the live panels need.
EXTRA = {
    "dark": {
        "heat": ["#151e18", "#2b4714", "#4c7d10", "#7bb823", "#a3e635"],
        "sweep_op": "0.14",
        "zero_bar": "#223024",
        "spark": "#a3e635",
    },
    "light": {
        "heat": ["#edf2e4", "#d3e8b0", "#a9d66a", "#7bb52c", "#4d7c0f"],
        "sweep_op": "0.10",
        "zero_bar": "#dfe7d5",
        "spark": "#4d7c0f",
    },
}

# Isometric skyline faces per contribution level (low -> high).
SKY = {
    "dark": {
        "top": ["#4a761b", "#6aa621", "#8fd42b", "#b6f04a"],
        "left": ["#355714", "#4a7a18", "#659e1e", "#83c32c"],
        "right": ["#223a0d", "#2f5211", "#3e6b15", "#548a1b"],
        "empty_top": "#151e18", "empty_left": "#101712", "empty_right": "#0c120e",
        "floor_color": "#000000", "floor_op": "0.45", "glow_op": "0.17",
    },
    "light": {
        "top": ["#d5e8b5", "#b1db79", "#88c43a", "#5da117"],
        "left": ["#c0d79f", "#9bc865", "#76ad32", "#4d8911"],
        "right": ["#a9c288", "#86b354", "#649828", "#40760d"],
        "empty_top": "#e9efe0", "empty_left": "#dde6d2", "empty_right": "#d2dcc6",
        "floor_color": "#2f4d12", "floor_op": "0.18", "glow_op": "0.18",
    },
}

MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
MONTH_INITIALS = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"]


# --------------------------------------------------------------------------- #
# Fetch                                                                       #
# --------------------------------------------------------------------------- #
def http_get(url: str, accept: str = "application/vnd.github+json") -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "replace")


def get_json(url: str):
    return json.loads(http_get(url))


def fetch_contributions() -> dict[str, dict]:
    html = http_get(
        f"https://github.com/users/{USER}/contributions",
        accept="text/html",
    )
    # tooltip id -> count
    counts: dict[str, int] = {}
    for key, text in re.findall(
        r'<tool-tip[^>]*for="(contribution-day-component-\d+-\d+)"[^>]*>([^<]+)</tool-tip>',
        html,
    ):
        m = re.match(r"(\d+)\s+contribution", text)
        counts[key] = int(m.group(1)) if m else 0
    days: dict[str, dict] = {}
    for m in re.finditer(r"<td\b([^>]*\bContributionCalendar-day\b[^>]*)>", html):
        attrs = m.group(1)
        dd = re.search(r'data-date="([^"]+)"', attrs)
        lv = re.search(r'data-level="(\d)"', attrs)
        cid = re.search(r'id="(contribution-day-component-\d+-\d+)"', attrs)
        if not (dd and lv and cid):
            continue
        days[dd.group(1)] = {
            "level": int(lv.group(1)),
            "count": counts.get(cid.group(1), 0),
        }
    if len(days) < 300:
        raise RuntimeError(f"contribution calendar incomplete ({len(days)} days)")
    return days


def summarize_events(raw_events: list) -> list[dict]:
    highlights: list[dict] = []
    for e in sorted(raw_events, key=lambda x: x.get("created_at", ""), reverse=True):
        kind = e.get("type")
        repo = (e.get("repo") or {}).get("name", "")
        payload = e.get("payload") or {}
        if "/" in repo:
            repo = repo.split("/", 1)[1]
        tag = text = ""
        if kind == "ReleaseEvent":
            tag, text = "RELEASE", f"Release published · {repo}"
        elif kind == "PushEvent":
            tag, text = "PUSH", f"Pushed to {repo}"
        elif kind == "CreateEvent" and payload.get("ref_type") == "repository":
            tag, text = "NEW REPO", f"New repository · {repo}"
        elif kind == "PullRequestEvent" and payload.get("action") == "closed" and (
            (payload.get("pull_request") or {}).get("merged")
        ):
            tag, text = "MERGED", f"PR merged · {repo}"
        if not tag:
            continue
        created = e.get("created_at", "")
        item = {
            "date": created[:10],
            "tag": tag,
            "repo": repo,
            "text": text,
        }
        # keep only the newest highlight per (tag, repo) so the feed stays varied
        if any(h["tag"] == tag and h["repo"] == repo for h in highlights):
            continue
        highlights.append(item)
        if len(highlights) == 5:
            break
    return highlights


def fetch_live() -> dict:
    profile = get_json(f"{API}/users/{USER}")
    repos = get_json(f"{API}/users/{USER}/repos?per_page=100&sort=updated")
    owned = [r for r in repos if not r.get("fork")]
    languages: Counter[str] = Counter()
    for r in owned:
        try:
            lang = get_json(r["languages_url"])
        except Exception:
            continue
        for name, size in lang.items():
            languages[name] += int(size)
    events = get_json(f"{API}/users/{USER}/events/public?per_page=100")
    days = fetch_contributions()
    return {
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "profile": {
            "public_repos": profile.get("public_repos", len(owned)),
            "followers": profile.get("followers", 0),
            "following": profile.get("following", 0),
            "created_at": profile.get("created_at", ""),
        },
        "languages": dict(languages.most_common()),
        "events": summarize_events(events),
        "days": days,
    }


def load_or_fetch() -> dict:
    try:
        data = fetch_live()
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        DATA_FILE.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")
        print("fetched live GitHub data")
        return data
    except Exception as exc:  # offline / rate limited -> cached data
        if DATA_FILE.exists():
            print(f"network fetch failed ({exc}); using cached {DATA_FILE.name}")
            return json.loads(DATA_FILE.read_text(encoding="utf-8"))
        raise


# --------------------------------------------------------------------------- #
# Shared helpers                                                              #
# --------------------------------------------------------------------------- #
EXTRA_CSS_PULSE = """
.sweep{animation:sweep 7s linear infinite}
.tw{animation:tw 4.4s ease-in-out infinite}
.glowslow{animation:glowp 6.5s ease-in-out infinite}
@keyframes sweep{0%{transform:translateX(-320px)}100%{transform:translateX(1600px)}}
@keyframes tw{0%,100%{opacity:1}50%{opacity:.4}}
@keyframes glowp{0%,100%{opacity:.55}50%{opacity:1}}
@media (prefers-reduced-motion:reduce){.sweep,.tw,.glowslow{animation:none!important}}
"""


def svg_open(w: int, h: int, fonts: list[str], extra_css: str = "") -> str:
    seen: list[str] = []
    for k in fonts:
        if k not in seen:
            seen.append(k)
    css = BASE_CSS + extra_css
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}"><style>'
        + "".join(font_face(k) for k in seen)
        + css
        + "</style>"
    )


def fmt_int(n: int) -> str:
    return f"{n:,}"


def short_date(iso: str) -> str:
    d = date.fromisoformat(iso[:10])
    return f"{MONTHS[d.month - 1]} {d.day:02d}"


# --------------------------------------------------------------------------- #
# 1. Pulse panel                                                              #
# --------------------------------------------------------------------------- #
def compute_stats(data: dict) -> dict:
    days = {date.fromisoformat(k): v for k, v in data["days"].items()}
    ordered = sorted(days)
    total = sum(v["count"] for v in days.values())
    active_days = sum(1 for v in days.values() if v["count"] > 0)

    longest = cur = 0
    prev: date | None = None
    for d in ordered:
        if days[d]["count"] > 0:
            cur = cur + 1 if prev and (d - prev).days == 1 else 1
            longest = max(longest, cur)
            prev = d
        else:
            prev = None

    # current streak: today counts if active, otherwise start from yesterday
    end = ordered[-1]
    if days[end]["count"] == 0:
        end -= timedelta(days=1)
    current = 0
    probe = end
    while probe in days and days[probe]["count"] > 0:
        current += 1
        probe -= timedelta(days=1)

    best_day, best_val = max(days.items(), key=lambda kv: kv[1]["count"])
    year = ordered[-1].year
    monthly = [0] * 12
    for d, v in days.items():
        if d.year == year:
            monthly[d.month - 1] += v["count"]

    min_d, max_d = ordered[0], ordered[-1]
    week0 = min_d - timedelta(days=(min_d.weekday() + 1) % 7)  # Sunday
    ncols = ((max_d - week0).days // 7) + 1
    return {
        "days": days,
        "total": total,
        "active_days": active_days,
        "n_days": len(days),
        "longest": longest,
        "current": current,
        "best_day": best_day,
        "best_val": best_val["count"],
        "year": year,
        "monthly": monthly,
        "week0": week0,
        "ncols": ncols,
        "min_d": min_d,
        "max_d": max_d,
    }


def build_pulse(theme: str, p: dict, data: dict) -> str:
    x = EXTRA[theme]
    s = compute_stats(data)
    W, H = 1600, 690
    defs = f"""
    <radialGradient id="glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{p['glow']}" stop-opacity="{p['glow_op']}"/>
      <stop offset="100%" stop-color="{p['glow']}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="sweep" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="{p['accent']}" stop-opacity="0"/>
      <stop offset="0.5" stop-color="{p['accent']}" stop-opacity="{x['sweep_op']}"/>
      <stop offset="1" stop-color="{p['accent']}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="card"><rect width="{W}" height="{H}" rx="28"/></clipPath>
    <clipPath id="gridclip"><rect x="104" y="352" width="1432" height="190"/></clipPath>
    """
    b: list[str] = [svg_open(W, H, ["sg", "in", "dm", "db"], EXTRA_CSS_PULSE)]
    b.append("<defs>" + defs + "</defs>")

    b.append('<g clip-path="url(#card)">')
    b.append(f'<rect width="{W}" height="{H}" fill="{p["panel"]}"/>')
    b.append('<circle cx="1420" cy="170" r="430" fill="url(#glow)"/>')
    b.append("</g>")
    b.append(
        f'<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="27.25" '
        f'fill="none" stroke="{p["stroke"]}" stroke-width="{p["frame_sw"]}"/>'
    )

    # header
    b.append(t(64, 64, "GITHUB PULSE · LAST 12 MONTHS", "dm", 17, p["accent"], ls=2.0))
    b.append(
        f'<text x="62" y="134" class="sg" font-size="54" fill="{p["text"]}" '
        f'letter-spacing="-1.4">Shipping in <tspan fill="{p["accent"]}">public.</tspan></text>'
    )

    pill_label = "LIVE · SYNCED DAILY"
    pill_w = round(len(pill_label) * 9.6 + 62)
    pill_x = 1536 - pill_w
    b.append(
        f'<rect x="{pill_x}" y="42" width="{pill_w}" height="40" rx="20" '
        f'fill="{p["accent_soft"]}" stroke="{p["accent_line"]}" stroke-width="1.5"/>'
    )
    b.append(
        f'<circle cx="{pill_x + 25}" cy="62" r="4.5" fill="{p["accent"]}" class="pulse"/>'
    )
    b.append(t(pill_x + 42, 67.5, pill_label, "db", 15, p["accent"], ls=1.2))

    # stats band
    best_label = f"BEST DAY · {MONTHS[s['best_day'].month - 1]} {s['best_day'].day}"
    stats = [
        (fmt_int(s["total"]), "CONTRIBUTIONS"),
        (fmt_int(s["active_days"]), "ACTIVE DAYS"),
        (fmt_int(s["longest"]), "LONGEST STREAK · DAYS"),
        (fmt_int(s["current"]), "CURRENT STREAK · DAYS"),
        (fmt_int(s["best_val"]), best_label),
    ]
    col_w = (1536 - 64) / len(stats)
    for i, (num, label) in enumerate(stats):
        cx = round(64 + col_w * i)
        if i:
            dx = round(64 + col_w * i - 22)
            b.append(
                f'<line x1="{dx}" y1="194" x2="{dx}" y2="280" stroke="{p["stroke"]}" stroke-width="1.5"/>'
            )
        color = p["accent"] if i == 0 else p["text"]
        b.append(t(cx, 246, num, "sg", 60, color, ls=-1.6))
        b.append(t(cx, 278, label, "dm", 14.5, p["muted"], ls=1.2))
    b.append(
        f'<line x1="64" y1="304" x2="1536" y2="304" stroke="{p["stroke"]}" stroke-width="1.5"/>'
    )

    # heatmap geometry
    grid_x, grid_w = 104, 1432
    gap = 6.0
    pitch = (grid_w + gap) / s["ncols"]
    cell = pitch - gap
    grid_top = 352
    grid_h = 7 * pitch - gap

    # month labels
    prev_month = None
    placed_last = -99
    for c in range(s["ncols"]):
        col_start = s["week0"] + timedelta(days=7 * c)
        first = max(col_start, s["min_d"])
        m = (first.year, first.month)
        if m != prev_month:
            show = (prev_month is not None) or c >= 3
            if show and c - placed_last >= 2:
                b.append(
                    t(
                        round(grid_x + c * pitch),
                        338,
                        MONTHS[first.month - 1],
                        "dm",
                        14.5,
                        p["dim"],
                        ls=1.3,
                    )
                )
                placed_last = c
            prev_month = m

    # day labels
    for row, name in ((1, "MON"), (3, "WED"), (5, "FRI")):
        cy = grid_top + row * pitch + cell / 2
        b.append(
            f'<text x="{grid_x - 14}" y="{cy + 5:.1f}" class="dm" font-size="14" '
            f'fill="{p["dim"]}" text-anchor="end" letter-spacing="1">'
            + name
            + "</text>"
        )

    # cells
    di = 0
    for d, v in sorted(s["days"].items()):
        col = (d - s["week0"]).days // 7
        row = (d.weekday() + 1) % 7
        cx = grid_x + col * pitch
        cy = grid_top + row * pitch
        fill = x["heat"][min(4, max(0, v["level"]))]
        if v["level"] >= 3:
            delay = -round((di * 0.37) % 4.4, 2)
            b.append(
                f'<rect x="{cx:.2f}" y="{cy:.2f}" width="{cell:.2f}" height="{cell:.2f}" '
                f'rx="5" fill="{fill}" class="tw" style="animation-delay:{delay}s"/>'
            )
        else:
            b.append(
                f'<rect x="{cx:.2f}" y="{cy:.2f}" width="{cell:.2f}" height="{cell:.2f}" '
                f'rx="5" fill="{fill}"/>'
            )
        di += 1

    # animated light sweep over the grid
    b.append('<g clip-path="url(#gridclip)">')
    b.append(
        f'<rect class="sweep" x="0" y="{grid_top - 4}" width="220" height="{grid_h + 8:.1f}" '
        f'fill="url(#sweep)"/>'
    )
    b.append("</g>")

    # footer: monthly momentum
    b.append(t(64, 580, f"MOMENTUM · {s['year']}", "dm", 13.5, p["dim"], ls=1.5))
    monthly = s["monthly"]
    mx = max(monthly) or 1
    base_y, max_h, bar_w, bar_gap = 634, 42, 20, 12
    for m, val in enumerate(monthly):
        bx = 64 + m * (bar_w + bar_gap)
        if val <= 0:
            b.append(
                f'<rect x="{bx}" y="{base_y - 2}" width="{bar_w}" height="2" rx="1" '
                f'fill="{x["zero_bar"]}"/>'
            )
        else:
            h = max(4.0, max_h * val / mx)
            op = 0.34 + 0.66 * (val / mx)
            b.append(
                f'<rect x="{bx}" y="{base_y - h:.1f}" width="{bar_w}" height="{h:.1f}" rx="3" '
                f'fill="{p["accent"]}" opacity="{op:.2f}"/>'
            )
        b.append(
            f'<text x="{bx + bar_w / 2:.1f}" y="{base_y + 22}" class="dm" font-size="12.5" '
            f'fill="{p["dim"]}" text-anchor="middle">'
            + MONTH_INITIALS[m]
            + "</text>"
        )

    # footer right: legend + active ratio
    pct_active = round(100 * s["active_days"] / s["n_days"])
    b.append(
        t(
            1536,
            580,
            f"{s['active_days']} ACTIVE DAYS OF {s['n_days']} · {pct_active}%",
            "dm",
            13.5,
            p["dim"],
            "end",
            ls=1.3,
        )
    )
    sw, swg, sw_step = 16, 5, 21
    legend_w = 38 + 12 + (5 * sw + 4 * swg) + 12 + 42
    lx = 1536 - legend_w
    ly = 604
    b.append(t(lx, ly + 13, "LESS", "dm", 13.5, p["dim"], ls=1.0))
    sx = lx + 50
    for i in range(5):
        b.append(
            f'<rect x="{sx + i * sw_step}" y="{ly}" width="{sw}" height="{sw}" rx="4" '
            f'fill="{x["heat"][i]}"/>'
        )
    b.append(
        t(sx + 5 * sw_step + 8, ly + 13, "MORE", "dm", 13.5, p["dim"], ls=1.0)
    )

    b.append("</svg>")
    return "".join(b)


# --------------------------------------------------------------------------- #
# 2. DNA card                                                                 #
# --------------------------------------------------------------------------- #
def build_dna(theme: str, p: dict, data: dict) -> str:
    x = EXTRA[theme]
    W, H = 780, 400
    langs = sorted(data["languages"].items(), key=lambda kv: -kv[1])
    total = sum(v for _, v in langs) or 1
    top = [(name, 100.0 * size / total) for name, size in langs[:7]]
    shown = sum(pct for _, pct in top)
    entries = [(name, round(pct, 1)) for name, pct in top]
    rest = round(100.0 - sum(pct for _, pct in entries), 1)
    if rest > 0.05:
        entries.append(("Other", rest))
    total_mb = total / (1024 * 1024)
    prof = data["profile"]
    created = date.fromisoformat(prof["created_at"][:10]) if prof.get("created_at") else None
    since = f"SINCE {MONTHS[created.month - 1]} {created.year}" if created else ""

    defs = '<clipPath id="barc"><rect x="44" y="158" width="692" height="22" rx="11"/></clipPath>'
    b: list[str] = [svg_open(W, H, ["sg", "in", "im", "dm", "db"])]
    b.append("<defs>" + defs + "</defs>")
    b.append(
        f'<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="22" '
        f'fill="{p["panel"]}" stroke="{p["stroke"]}" stroke-width="{p["frame_sw"]}"/>'
    )

    # top row
    b.append(f'<rect x="44" y="50" width="11" height="11" rx="2.5" fill="{p["accent"]}"/>')
    b.append(t(65, 62, "CODE DNA", "db", 18, p["accent"], ls=1.4))
    b.append(t(736, 62, "LANGUAGES · BY BYTES", "dm", 16, p["dim"], "end", ls=0.8))

    first = entries[0][0] if entries else "Code"
    title = f"{first} at the core." if len(first) <= 8 else "Polyglot by design."
    b.append(t(43, 130, title, "sg", 42, p["text"], ls=-0.8))

    # stacked bar
    b.append('<g clip-path="url(#barc)">')
    cx = 44.0
    bar_w = 692.0
    opacities = [1.0, 0.84, 0.70, 0.56, 0.45, 0.35, 0.26, 0.16]
    for i, (name, pct) in enumerate(entries):
        seg = bar_w * pct / 100.0
        if name == "Other":
            b.append(
                f'<rect x="{cx:.2f}" y="158" width="{max(0.0, seg - 2):.2f}" height="22" '
                f'fill="{p["stroke2"]}"/>'
            )
        else:
            op = opacities[min(i, len(opacities) - 1)]
            b.append(
                f'<rect x="{cx:.2f}" y="158" width="{max(0.0, seg - 2):.2f}" height="22" '
                f'fill="{p["accent"]}" opacity="{op}"/>'
            )
        cx += seg
    b.append("</g>")

    # legend, 2 columns x 4 rows
    cols = [(44, 370), (404, 730)]
    row_y = [232, 264, 296, 328]
    for i, (name, pct) in enumerate(entries[:8]):
        col_x, right_x = cols[i // 4]
        y = row_y[i % 4]
        if name == "Other":
            b.append(
                f'<circle cx="{col_x + 5}" cy="{y - 6}" r="5" fill="{p["stroke2"]}"/>'
            )
        else:
            op = opacities[min(i, len(opacities) - 1)]
            b.append(
                f'<circle cx="{col_x + 5}" cy="{y - 6}" r="5" fill="{p["accent"]}" opacity="{op}"/>'
            )
        b.append(t(col_x + 22, y, name, "im", 21, p["text"]))
        b.append(t(right_x, y, f"{pct:.1f}%", "dm", 16.5, p["muted"], "end"))

    # footer: footprint
    b.append(
        f'<line x1="44" y1="354" x2="736" y2="354" stroke="{p["stroke"]}" stroke-width="1.5"/>'
    )
    foot = (
        f"{prof['public_repos']} PUBLIC REPOS · {prof['followers']} FOLLOWERS · "
        f"{prof['following']} FOLLOWING · {total_mb:.1f} MB"
    )
    b.append(t(44, 380, foot, "dm", 13.5, p["muted"], ls=0.8))
    if since:
        b.append(t(736, 380, since, "dm", 13.5, p["dim"], "end", ls=1.0))

    b.append("</svg>")
    return "".join(b)


# --------------------------------------------------------------------------- #
# 3. Activity feed card                                                       #
# --------------------------------------------------------------------------- #
def build_feed(theme: str, p: dict, data: dict) -> str:
    W, H = 780, 400
    b: list[str] = [svg_open(W, H, ["sg", "in", "im", "dm", "db"])]
    b.append(
        f'<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="22" '
        f'fill="{p["panel"]}" stroke="{p["stroke"]}" stroke-width="{p["frame_sw"]}"/>'
    )

    # top row
    b.append(f'<rect x="44" y="50" width="11" height="11" rx="2.5" fill="{p["accent"]}"/>')
    b.append(t(65, 62, "SHIPPING LOG", "db", 18, p["accent"], ls=1.4))
    b.append(t(736, 62, "PUBLIC EVENTS · LIVE", "dm", 16, p["dim"], "end", ls=0.8))

    b.append(t(43, 130, "Always building.", "sg", 42, p["text"], ls=-0.8))

    events = data.get("events", [])[:5]
    row_y = [172, 210, 248, 286, 324]
    pill_font = 13.5
    pill_char = 8.25
    for i, ev in enumerate(events):
        y = row_y[i]
        b.append(t(44, y, short_date(ev["date"]), "dm", 16, p["dim"], ls=0.6))
        tag = ev["tag"]
        pw = round(len(tag) * pill_char + 24)
        px = 122
        b.append(
            f'<rect x="{px}" y="{y - 18}" width="{pw}" height="24" rx="12" '
            f'fill="{p["accent_soft"]}" stroke="{p["accent_line"]}" stroke-width="1"/>'
        )
        b.append(
            f'<text x="{px + pw / 2:.1f}" y="{y - 1.5}" class="db" font-size="{pill_font}" '
            f'fill="{p["accent"]}" text-anchor="middle" letter-spacing="0.6">'
            + tag
            + "</text>"
        )
        b.append(t(226, y, ev["text"], "im", 21, p["text"]))

    if not events:
        b.append(t(44, 196, "No public events in the last 90 days.", "in", 21, p["muted"]))

    # footer
    b.append(
        f'<line x1="44" y1="348" x2="736" y2="348" stroke="{p["stroke"]}" stroke-width="1.5"/>'
    )
    b.append(t(44, 376, "LATEST PUBLIC EVENTS", "dm", 13.5, p["dim"], ls=1.2))
    b.append(
        t(736, 376, "SYNCED DAILY · VIA GITHUB ACTIONS", "dm", 13.5, p["accent"], "end", ls=0.8)
    )

    b.append("</svg>")
    return "".join(b)


# --------------------------------------------------------------------------- #
# 4. Isometric contribution skyline                                           #
# --------------------------------------------------------------------------- #
def build_skyline(theme: str, p: dict, data: dict) -> str:
    x = EXTRA[theme]
    sky = SKY[theme]
    s = compute_stats(data)
    n = s["ncols"]
    totals: list[int] = []
    for c in range(n):
        tot = 0
        for r in range(7):
            v = s["days"].get(s["week0"] + timedelta(days=7 * c + r))
            if v:
                tot += v["count"]
        totals.append(tot)
    max_val = max(totals) or 1
    max_i = totals.index(max_val)
    active_weeks = sum(1 for v in totals if v > 0)

    W, H = 1600, 620
    defs = f"""
    <radialGradient id="glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{p['glow']}" stop-opacity="{sky['glow_op']}"/>
      <stop offset="100%" stop-color="{p['glow']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="floor" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{sky['floor_color']}" stop-opacity="{sky['floor_op']}"/>
      <stop offset="100%" stop-color="{sky['floor_color']}" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="card"><rect width="{W}" height="{H}" rx="28"/></clipPath>
    """
    b: list[str] = [svg_open(W, H, ["sg", "in", "dm", "db"], EXTRA_CSS_PULSE)]
    b.append("<defs>" + defs + "</defs>")

    b.append('<g clip-path="url(#card)">')
    b.append(f'<rect width="{W}" height="{H}" fill="{p["panel"]}"/>')
    b.append('<circle cx="1360" cy="330" r="420" fill="url(#glow)" class="glowslow"/>')
    b.append('<ellipse cx="800" cy="494" rx="760" ry="26" fill="url(#floor)"/>')
    b.append("</g>")
    b.append(
        f'<rect x="0.75" y="0.75" width="{W - 1.5}" height="{H - 1.5}" rx="27.25" '
        f'fill="none" stroke="{p["stroke"]}" stroke-width="{p["frame_sw"]}"/>'
    )

    # header
    b.append(t(64, 62, f"CONTRIBUTION SKYLINE · {n} WEEKS", "dm", 17, p["accent"], ls=2.0))
    b.append(
        f'<text x="62" y="132" class="sg" font-size="52" fill="{p["text"]}" '
        f'letter-spacing="-1.3">The year, in <tspan fill="{p["accent"]}">relief.</tspan></text>'
    )
    b.append(t(1536, 66, f"PEAK WEEK · {max_val} CONTRIBUTIONS", "db", 15, p["accent"], "end", ls=1.2))
    b.append(
        t(1536, 92, f"{active_weeks} ACTIVE WEEKS OF {n} · ONE TILE = ONE WEEK", "dm", 13.5, p["dim"], "end", ls=1.0)
    )

    # isometric bars
    hw, hd = 11.5, 6.5
    step_x = 26.4
    total_w = (n - 1) * step_x + 2 * hw
    x0 = 64 + (1472 - total_w) / 2 + hw
    cy = 478.0
    max_h = 252.0

    def level(val: int) -> int:
        if val <= 6:
            return 0
        if val <= 13:
            return 1
        if val <= 22:
            return 2
        return 3

    for i, val in enumerate(totals):
        cx = x0 + i * step_x
        if val <= 0:
            h = 1.5
            top_c, left_c, right_c = sky["empty_top"], sky["empty_left"], sky["empty_right"]
        else:
            h = max(4.0, max_h * val / max_val)
            k = level(val)
            top_c, left_c, right_c = sky["top"][k], sky["left"][k], sky["right"][k]
        b.append(
            f'<polygon points="{cx - hw:.1f},{cy:.1f} {cx - hw:.1f},{cy - h:.1f} '
            f'{cx:.1f},{cy + hd - h:.1f} {cx:.1f},{cy + hd:.1f}" fill="{left_c}"/>'
        )
        b.append(
            f'<polygon points="{cx:.1f},{cy + hd:.1f} {cx:.1f},{cy + hd - h:.1f} '
            f'{cx + hw:.1f},{cy - h:.1f} {cx + hw:.1f},{cy:.1f}" fill="{right_c}"/>'
        )
        peak_cls = ' class="tw"' if i == max_i else ""
        b.append(
            f'<polygon points="{cx - hw:.1f},{cy - h:.1f} {cx:.1f},{cy - hd - h:.1f} '
            f'{cx + hw:.1f},{cy - h:.1f} {cx:.1f},{cy + hd - h:.1f}" fill="{top_c}"{peak_cls}/>'
        )

    # month labels
    prev_month = None
    placed_last = -99
    for c in range(n):
        first = max(s["week0"] + timedelta(days=7 * c), s["min_d"])
        m = (first.year, first.month)
        if m != prev_month:
            show = (prev_month is not None) or c >= 3
            if show and c - placed_last >= 2:
                b.append(
                    t(round(x0 + c * step_x), 530, MONTHS[first.month - 1], "dm", 14, p["dim"], "middle", ls=1.3)
                )
                placed_last = c
            prev_month = m

    # footer
    b.append(
        f'<line x1="64" y1="556" x2="1536" y2="556" stroke="{p["stroke"]}" stroke-width="1.5"/>'
    )
    b.append(t(64, 586, "HEIGHT = CONTRIBUTIONS PER WEEK · BUILT FROM THE PUBLIC GRAPH", "dm", 13.5, p["dim"], ls=1.1))
    sw, swg = 16, 5
    lw = 34 + 10 + 4 * sw + 3 * swg + 10 + 36
    lx = 1536 - lw
    b.append(t(lx, 589, "LOW", "dm", 13.5, p["dim"], ls=1.0))
    sx = lx + 44
    for i in range(4):
        b.append(
            f'<rect x="{sx + i * (sw + swg)}" y="575" width="{sw}" height="{sw}" rx="4" fill="{sky["top"][i]}"/>'
        )
    b.append(t(sx + 4 * (sw + swg) + 2, 589, "HIGH", "dm", 13.5, p["dim"], ls=1.0))

    b.append("</svg>")
    return "".join(b)


# --------------------------------------------------------------------------- #
# Main                                                                        #
# --------------------------------------------------------------------------- #
def main() -> None:
    data = load_or_fetch()
    for theme, palette in THEMES:
        (ASSETS / f"pulse-{theme}.svg").write_text(
            build_pulse(theme, palette, data), encoding="utf-8"
        )
        (ASSETS / f"dna-{theme}.svg").write_text(
            build_dna(theme, palette, data), encoding="utf-8"
        )
        (ASSETS / f"feed-{theme}.svg").write_text(
            build_feed(theme, palette, data), encoding="utf-8"
        )
        (ASSETS / f"skyline-{theme}.svg").write_text(
            build_skyline(theme, palette, data), encoding="utf-8"
        )
    s = compute_stats(data)
    print(
        "pulse:",
        f"{s['total']} contributions,",
        f"{s['active_days']} active days,",
        f"longest {s['longest']},",
        f"current {s['current']},",
        f"best {s['best_val']} on {s['best_day']},",
        f"{s['ncols']} weeks",
    )
    print("events:", [f"{e['date']} {e['tag']} {e['repo']}" for e in data["events"]])


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
