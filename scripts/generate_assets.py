#!/usr/bin/env python3
"""Generate cohesive dual-theme (dark & light) SVG assets for change-48's GitHub Profile README.

Inspired by the snowy sunlit alpine peaks of change-48's avatar and macOS Tahoe.
Uses only Python standard library so GitHub Actions can refresh stats with zero pip installs.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
USERNAME = "change-48"

SANS_FONT = (
    "-apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Segoe UI', "
    "'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif"
)
MONO_FONT = (
    "ui-monospace, 'SF Mono', 'Cascadia Mono', 'JetBrains Mono', "
    "Menlo, Consolas, monospace"
)

THEMES = {
    "dark": {
        "bg_outer": "#0d1117",
        "card_bg": "#101621",
        "card_bg_2": "#141d2b",
        "card_inner": "#0c121b",
        "border": "#253245",
        "border_soft": "#1c2737",
        "divider": "#202d3f",
        "text_primary": "#eef4fb",
        "text_secondary": "#a2b4ca",
        "text_muted": "#6c8098",
        "accent_ice": "#7cc7f2",
        "accent_ice_bright": "#b4e2fc",
        "accent_ice_bg": "#14263a",
        "accent_ice_border": "#264766",
        "accent_gold": "#efc58c",
        "accent_gold_bg": "#2b2217",
        "accent_gold_border": "#523f27",
        "accent_mint": "#5fd4a6",
        "accent_mint_bg": "#102922",
        "accent_mint_border": "#1f4d3f",
        "accent_violet": "#b197fc",
        "accent_violet_bg": "#211b36",
        "accent_violet_border": "#3f3366",
        "sky_top": "#0d1420",
        "sky_mid": "#132033",
        "sky_bottom": "#192a40",
        "mtn_far": "#1e324a",
        "mtn_mid": "#18283c",
        "mtn_near": "#121e2e",
        "mtn_ridge": "#88ccf5",
        "mtn_ridge_warm": "#f0c993",
        "snow_dot": "#e8f4ff",
        "snow_warm": "#fae1be",
        "glow_gold": "#f2c68a",
        "glow_ice": "#58a6ff",
        "pill_bg": "#152030",
        "pill_border": "#29394f",
        "grid_line": "#1c2738",
        "chip_bg": "#16202e",
        "chip_text": "#b3c4d8",
        "dot_python": "#4b8bbe",
        "dot_shell": "#67d28a",
        "dot_c": "#7aa2d4",
        "dot_cpp": "#e07ca0",
    },
    "light": {
        "bg_outer": "#ffffff",
        "card_bg": "#fafcff",
        "card_bg_2": "#f2f6fb",
        "card_inner": "#ffffff",
        "border": "#d6e0ec",
        "border_soft": "#e5ecf4",
        "divider": "#e2e9f2",
        "text_primary": "#142131",
        "text_secondary": "#495c72",
        "text_muted": "#5c7086",
        "accent_ice": "#2868ab",
        "accent_ice_bright": "#1d528a",
        "accent_ice_bg": "#e9f2fc",
        "accent_ice_border": "#bed7f2",
        "accent_gold": "#a86b24",
        "accent_gold_bg": "#fcf3e6",
        "accent_gold_border": "#ebd2b0",
        "accent_mint": "#147a55",
        "accent_mint_bg": "#e7f7f0",
        "accent_mint_border": "#b3e3cf",
        "accent_violet": "#6441b8",
        "accent_violet_bg": "#f1ecfc",
        "accent_violet_border": "#d3c2f5",
        "sky_top": "#fff9f1",
        "sky_mid": "#f3f7fc",
        "sky_bottom": "#e4eef8",
        "mtn_far": "#c4d7ea",
        "mtn_mid": "#a6c1db",
        "mtn_near": "#87a9ca",
        "mtn_ridge": "#ffffff",
        "mtn_ridge_warm": "#fff2de",
        "snow_dot": "#ffffff",
        "snow_warm": "#fff0d6",
        "glow_gold": "#f5cfa0",
        "glow_ice": "#9ec8ef",
        "pill_bg": "#ffffff",
        "pill_border": "#cfdceb",
        "grid_line": "#e5ecf4",
        "chip_bg": "#edf3f9",
        "chip_text": "#394d63",
        "dot_python": "#3572a5",
        "dot_shell": "#2e8b57",
        "dot_c": "#4f6d95",
        "dot_cpp": "#c24c78",
    },
}

DEFAULT_STATS = {
    "total_contributions": 186,
    "merged_prs": 2,
    "public_issues": 5,
    "upstream_repos": 7,
    "public_repos": 5,
    "study_squad_stars": 1,
    "alc256_stars": 0,
    "weekly_counts": [0, 0, 0, 0, 0, 0, 0, 1, 1, 3, 28, 38, 110, 5],
    "week_labels": ["Sep", "Oct", "Nov", "Dec"],
    "peak_day": "2026-11-23",
    "peak_count": 63,
    "active_days": 15,
    "updated_at": dt.date.today().isoformat(),
}


def esc(value: str) -> str:
    return html.escape(str(value), quote=True)


def fetch_live_stats(token: str) -> dict:
    """Fetch public profile statistics via GitHub GraphQL API."""
    query = """
    query($login: String!) {
      user(login: $login) {
        repositories(privacy: PUBLIC, ownerAffiliations: OWNER, first: 50) {
          totalCount
          nodes {
            name
            stargazerCount
          }
        }
        pullRequests(states: MERGED, first: 100) {
          nodes {
            repository {
              isPrivate
              owner { login }
            }
          }
        }
        issues(first: 100) {
          nodes {
            repository {
              isPrivate
            }
          }
        }
        repositoriesContributedTo(
          first: 100
          privacy: PUBLIC
          includeUserRepositories: false
          contributionTypes: [COMMIT, PULL_REQUEST, ISSUE]
        ) {
          totalCount
        }
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              firstDay
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/vnd.github+json",
            "User-Agent": "change-48-profile-generator",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = json.loads(resp.read().decode("utf-8"))

    if "errors" in raw:
        raise RuntimeError(f"GraphQL error: {raw['errors']}")

    user = raw["data"]["user"]
    repos = user["repositories"]
    stars_by_name = {n["name"]: n["stargazerCount"] for n in repos["nodes"]}

    merged_prs = sum(
        1
        for pr in user["pullRequests"]["nodes"]
        if not pr["repository"]["isPrivate"]
        and pr["repository"]["owner"]["login"].lower() != USERNAME.lower()
    )
    public_issues = sum(
        1 for issue in user["issues"]["nodes"] if not issue["repository"]["isPrivate"]
    )

    cal = user["contributionsCollection"]["contributionCalendar"]
    all_weeks = cal["weeks"]
    recent_weeks = all_weeks[-14:] if len(all_weeks) >= 14 else all_weeks
    weekly_counts = [
        sum(d["contributionCount"] for d in w["contributionDays"]) for w in recent_weeks
    ]

    all_days = [d for w in all_weeks for d in w["contributionDays"]]
    active_days = sum(1 for d in all_days if d["contributionCount"] > 0)
    peak = max(all_days, key=lambda d: d["contributionCount"], default={"date": "", "contributionCount": 0})

    # Extract 4 evenly spaced month abbreviations for x-axis ticks
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    indices = [0, len(recent_weeks) // 3, (2 * len(recent_weeks)) // 3, len(recent_weeks) - 1]
    week_labels = []
    for idx in indices:
        first_day = recent_weeks[idx]["firstDay"]
        m = int(first_day.split("-")[1])
        week_labels.append(month_names[m - 1])

    # Keep deduplicated progression readable if two ticks fall in the same month
    today_utc8 = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)).date().isoformat()

    return {
        "total_contributions": cal["totalContributions"],
        "merged_prs": merged_prs,
        "public_issues": public_issues,
        "upstream_repos": user["repositoriesContributedTo"]["totalCount"],
        "public_repos": repos["totalCount"],
        "study_squad_stars": stars_by_name.get("study-squad", 0),
        "alc256_stars": stars_by_name.get("ALC256-ARROWLAKE-HDA", 0),
        "weekly_counts": weekly_counts,
        "week_labels": week_labels,
        "peak_day": peak["date"],
        "peak_count": peak["contributionCount"],
        "active_days": active_days,
        "updated_at": today_utc8,
    }


def render_hero(mode: str) -> str:
    t = THEMES[mode]
    is_dark = mode == "dark"
    text_shadow_opacity = "0.55" if is_dark else "0.0"
    gold_glow_opacity = "0.22" if is_dark else "0.52"
    ice_glow_opacity = "0.20" if is_dark else "0.35"
    mtn_far_op = "0.92" if is_dark else "0.58"
    mtn_mid_op = "0.95" if is_dark else "0.50"
    mtn_near_op = "0.98" if is_dark else "0.42"
    ridge_op = "0.42" if is_dark else "0.85"
    snow_op = "0.75" if is_dark else "0.92"
    scrim_left = "#0d1420" if is_dark else "#fffaf3"
    scrim_op_0 = "0.86" if is_dark else "0.88"
    scrim_op_1 = "0.62" if is_dark else "0.68"

    # Snow/light motes echoing the user's snowy mountain avatar
    motes = [
        (518, 56, 2.2, "snow_warm", "0s", "5.5s"),
        (562, 112, 1.5, "snow_dot", "1.2s", "6.2s"),
        (604, 42, 1.8, "snow_dot", "2.4s", "4.8s"),
        (648, 86, 2.6, "snow_warm", "0.7s", "7.0s"),
        (692, 64, 1.4, "snow_dot", "3.1s", "5.2s"),
        (736, 128, 2.1, "snow_dot", "1.8s", "6.4s"),
        (772, 48, 1.7, "snow_warm", "0.3s", "5.8s"),
        (812, 92, 2.4, "snow_dot", "2.7s", "6.6s"),
        (842, 146, 1.5, "snow_warm", "1.1s", "4.9s"),
        (586, 168, 1.9, "snow_dot", "3.6s", "5.7s"),
        (668, 152, 1.6, "snow_warm", "2.1s", "6.1s"),
        (722, 186, 2.3, "snow_warm", "0.9s", "7.2s"),
        (796, 174, 1.4, "snow_dot", "2.9s", "5.3s"),
        (540, 198, 1.6, "snow_dot", "1.5s", "6.8s"),
        (626, 206, 1.2, "snow_dot", "4.0s", "5.1s"),
        (488, 144, 1.3, "snow_warm", "2.2s", "6.5s"),
    ]
    mote_svg = "\n".join(
        f'    <circle cx="{x}" cy="{y}" r="{r}" fill="{t[color]}" '
        f'opacity="{snow_op}" class="mote" style="animation-delay:{delay};animation-duration:{dur};"/>'
        for x, y, r, color, delay, dur in motes
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="252" viewBox="0 0 880 252" role="img" aria-label="change48 alpine profile banner">
  <defs>
    <clipPath id="hero-clip">
      <rect x="0.5" y="0.5" width="879" height="251" rx="16"/>
    </clipPath>
    <linearGradient id="sky-grad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['sky_top']}"/>
      <stop offset="55%" stop-color="{t['sky_mid']}"/>
      <stop offset="100%" stop-color="{t['sky_bottom']}"/>
    </linearGradient>
    <radialGradient id="dawn-glow" cx="14%" cy="10%" r="58%">
      <stop offset="0%" stop-color="{t['glow_gold']}" stop-opacity="{gold_glow_opacity}"/>
      <stop offset="55%" stop-color="{t['glow_gold']}" stop-opacity="0.04"/>
      <stop offset="100%" stop-color="{t['glow_gold']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="ice-glow" cx="76%" cy="28%" r="48%">
      <stop offset="0%" stop-color="{t['glow_ice']}" stop-opacity="{ice_glow_opacity}"/>
      <stop offset="65%" stop-color="{t['glow_ice']}" stop-opacity="0.03"/>
      <stop offset="100%" stop-color="{t['glow_ice']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="sun-orb" cx="78%" cy="62%" r="22%">
      <stop offset="0%" stop-color="{t['glow_gold']}" stop-opacity="{0.26 if is_dark else 0.55}"/>
      <stop offset="100%" stop-color="{t['glow_gold']}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="left-scrim" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{scrim_left}" stop-opacity="{scrim_op_0}"/>
      <stop offset="54%" stop-color="{scrim_left}" stop-opacity="{scrim_op_1}"/>
      <stop offset="86%" stop-color="{scrim_left}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="accent-bar" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent_gold']}"/>
      <stop offset="55%" stop-color="{t['accent_ice']}"/>
      <stop offset="100%" stop-color="{t['accent_ice']}" stop-opacity="0.15"/>
    </linearGradient>
    <linearGradient id="mtn-far-g" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['mtn_far']}" stop-opacity="{mtn_far_op}"/>
      <stop offset="100%" stop-color="{t['sky_bottom']}" stop-opacity="0.98"/>
    </linearGradient>
    <linearGradient id="mtn-mid-g" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['mtn_mid']}" stop-opacity="{mtn_mid_op}"/>
      <stop offset="100%" stop-color="{t['card_bg']}" stop-opacity="1"/>
    </linearGradient>
    <linearGradient id="mtn-near-g" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['mtn_near']}" stop-opacity="{mtn_near_op}"/>
      <stop offset="100%" stop-color="{t['card_bg']}" stop-opacity="1"/>
    </linearGradient>
    <linearGradient id="bottom-fade" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['card_bg']}" stop-opacity="0"/>
      <stop offset="100%" stop-color="{t['card_bg']}" stop-opacity="{0.75 if is_dark else 0.58}"/>
    </linearGradient>
  </defs>

  <style>
    .sans {{ font-family: {SANS_FONT}; }}
    .mono {{ font-family: {MONO_FONT}; }}
    .mote {{
      animation-name: drift;
      animation-timing-function: ease-in-out;
      animation-iteration-count: infinite;
    }}
    .pulse {{
      animation: blink 3.2s ease-in-out infinite;
    }}
    @keyframes drift {{
      0%, 100% {{ opacity: 0.22; transform: translateY(0px); }}
      50% {{ opacity: 0.92; transform: translateY(-4px); }}
    }}
    @keyframes blink {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.42; }}
    }}
  </style>

  <g clip-path="url(#hero-clip)">
    <!-- Sky & atmospheric glow -->
    <rect width="880" height="252" fill="url(#sky-grad)"/>
    <rect width="880" height="252" fill="url(#dawn-glow)"/>
    <rect width="880" height="252" fill="url(#ice-glow)"/>

    <!-- Subtle coordinate grid hairlines on right horizon -->
    <g stroke="{t['border_soft']}" stroke-width="0.7" opacity="{0.35 if is_dark else 0.55}">
      <line x1="0" y1="64" x2="880" y2="64"/>
      <line x1="0" y1="128" x2="880" y2="128"/>
      <line x1="0" y1="192" x2="880" y2="192"/>
    </g>

    <!-- Distant jagged alpine peaks (inspired by user avatar) -->
    <path d="M290 252 L378 164 L412 182 L472 118 L514 146 L556 96 L592 124 L652 54 L696 108 L730 88 L786 136 L834 94 L880 128 L880 252 Z"
          fill="url(#mtn-far-g)"/>
    <!-- Sunlit glacier facets on main far peak -->
    <path d="M652 54 L618 118 L636 126 L652 104 L676 138 L696 108 Z"
          fill="{t['mtn_ridge_warm']}" opacity="{0.14 if is_dark else 0.42}"/>
    <path d="M556 96 L532 142 L552 134 L574 152 L592 124 Z"
          fill="{t['mtn_ridge_warm']}" opacity="{0.10 if is_dark else 0.34}"/>
    <path d="M652 54 L696 108 L730 88 L786 136"
          fill="none" stroke="{t['mtn_ridge']}" stroke-width="1.1" opacity="{ridge_op}"/>
    <path d="M472 118 L514 146 L556 96 L592 124 L652 54"
          fill="none" stroke="{t['mtn_ridge_warm']}" stroke-width="1.2" opacity="{ridge_op}"/>

    <!-- Warm alpine haze orb nestled in valley -->
    <rect width="880" height="252" fill="url(#sun-orb)"/>

    <!-- Mid alpine ridge -->
    <path d="M210 252 L318 188 L368 202 L438 148 L484 176 L538 128 L584 166 L628 140 L688 182 L746 122 L804 162 L852 134 L880 156 L880 252 Z"
          fill="url(#mtn-mid-g)"/>
    <path d="M538 128 L514 174 L544 166 L562 184 L584 166 Z"
          fill="{t['mtn_ridge']}" opacity="{0.12 if is_dark else 0.36}"/>
    <path d="M746 122 L718 176 L750 162 L772 178 L804 162 Z"
          fill="{t['mtn_ridge_warm']}" opacity="{0.13 if is_dark else 0.42}"/>
    <path d="M438 148 L484 176 L538 128 L584 166 L628 140 L688 182 L746 122 L804 162 L852 134 L880 156"
          fill="none" stroke="{t['mtn_ridge']}" stroke-width="1.0" opacity="{0.36 if is_dark else 0.72}"/>

    <!-- Foreground dark slate slope -->
    <path d="M0 252 L0 218 L120 226 L248 204 L344 218 L442 184 L518 206 L608 174 L678 212 L758 186 L836 204 L880 182 L880 252 Z"
          fill="url(#mtn-near-g)"/>
    <path d="M442 184 L518 206 L608 174 L678 212 L758 186 L836 204 L880 182"
          fill="none" stroke="{t['accent_ice']}" stroke-width="0.9" opacity="{0.30 if is_dark else 0.55}"/>

    <!-- Soft drifting snow motes -->
{mote_svg}

    <!-- Readability scrim behind left typography -->
    <rect width="660" height="252" fill="url(#left-scrim)"/>
    <rect x="0" y="180" width="880" height="72" fill="url(#bottom-fade)"/>

    <!-- Subtle top accent hairline -->
    <rect x="38" y="0" width="210" height="2.5" rx="1.25" fill="url(#accent-bar)"/>

    <!-- Top meta eyebrow -->
    <text x="38" y="42" class="mono" font-size="11" font-weight="600" letter-spacing="1.4" fill="{t['accent_ice']}">
      SHANDONG UNIVERSITY · DARWIN / KEXT / AI AGENTS
    </text>

    <!-- Top-right live status pill -->
    <g transform="translate(648, 22)">
      <rect width="194" height="26" rx="13" fill="{t['pill_bg']}" fill-opacity="{0.86 if is_dark else 0.90}" stroke="{t['pill_border']}" stroke-width="1"/>
      <circle cx="15" cy="13" r="3.6" fill="{t['accent_mint']}" class="pulse"/>
      <text x="26" y="16.8" class="mono" font-size="10.5" fill="{t['text_secondary']}">macOS 26 · Arrow Lake-H</text>
    </g>

    <!-- Display Name + Handle -->
    <text x="38" y="114" class="sans" font-size="48" font-weight="750" letter-spacing="-1.2" fill="{t['text_primary']}"
          style="text-shadow: 0 2px 18px rgba(0,0,0,{text_shadow_opacity});">change48</text>
    <text x="272" y="111" class="mono" font-size="16" font-weight="500" fill="{t['text_muted']}">@change-48</text>

    <!-- Primary bio line (Chinese) -->
    <text x="38" y="150" class="sans" font-size="15.5" font-weight="500" fill="{t['text_secondary']}">
      折腾底层硬件与 macOS 驱动，也做有依据、成闭环的 AI 学习工具。
    </text>

    <!-- Signature quote bar -->
    <rect x="38" y="174" width="3" height="20" rx="1.5" fill="{t['accent_gold']}"/>
    <text x="51" y="189" class="mono" font-size="12" fill="{t['text_muted']}">
      “每一步都有判据，没有一条是试试看。”  ·  Logs first, evidence only.
    </text>

    <!-- Bottom micro tags -->
    <g transform="translate(38, 211)">
      <rect width="122" height="24" rx="6" fill="{t['accent_ice_bg']}" stroke="{t['accent_ice_border']}" stroke-width="1"/>
      <text x="61" y="15.8" text-anchor="middle" class="mono" font-size="10.5" font-weight="500" fill="{t['accent_ice']}">Hardware Bring-up</text>

      <rect x="132" width="96" height="24" rx="6" fill="{t['accent_violet_bg']}" stroke="{t['accent_violet_border']}" stroke-width="1"/>
      <text x="180" y="15.8" text-anchor="middle" class="mono" font-size="10.5" font-weight="500" fill="{t['accent_violet']}">macOS Kexts</text>

      <rect x="238" width="114" height="24" rx="6" fill="{t['accent_gold_bg']}" stroke="{t['accent_gold_border']}" stroke-width="1"/>
      <text x="295" y="15.8" text-anchor="middle" class="mono" font-size="10.5" font-weight="500" fill="{t['accent_gold']}">Agent Workflows</text>

      <rect x="362" width="102" height="24" rx="6" fill="{t['accent_mint_bg']}" stroke="{t['accent_mint_border']}" stroke-width="1"/>
      <text x="413" y="15.8" text-anchor="middle" class="mono" font-size="10.5" font-weight="500" fill="{t['accent_mint']}">Open Source</text>
    </g>

    <!-- Quiet right corner elevation stamp -->
    <text x="844" y="232" text-anchor="end" class="mono" font-size="10" fill="{t['text_muted']}" opacity="0.88">
      DARWIN 25.6 · OPENCORE 1.0.8
    </text>
  </g>

  <!-- Crisp outer border -->
  <rect x="0.5" y="0.5" width="879" height="251" rx="16" fill="none" stroke="{t['border']}" stroke-width="1"/>
</svg>
"""


def render_hardware_panel(mode: str) -> str:
    t = THEMES[mode]

    rows = [
        ("AUDIO", "Realtek ALC256", "8086:7728", "VoodooHDA · layout 97", "WORKING", "mint"),
        ("WI-FI", "Intel BE201", "8086:7740", "AirportBZ · iwx BZ+GF", "MERGED", "violet"),
        ("BLUETOOTH", "Intel BlazarU", "8087:0033", "ibt-0093-0041 · 0x1d", "MERGED", "violet"),
        ("GRAPHICS", "Intel Arc 140T", "8086:7D51", "3120×2080 pitch gate", "TRACING", "gold"),
    ]

    row_svgs = []
    start_y = 66
    step_y = 33
    for i, (subsys, chip, pci_id, note, badge, tone) in enumerate(rows):
        y = start_y + i * step_y
        sep = (
            f'<line x1="22" y1="{y + 23}" x2="528" y2="{y + 23}" stroke="{t["divider"]}" stroke-width="0.9"/>'
            if i < len(rows) - 1
            else ""
        )
        fg = t[f"accent_{tone}"]
        bg = t[f"accent_{tone}_bg"]
        bd = t[f"accent_{tone}_border"]
        row_svgs.append(
            f"""    <g>
      <circle cx="29" cy="{y + 7}" r="3.2" fill="{fg}"/>
      <text x="41" y="{y + 10.5}" class="mono" font-size="10.5" font-weight="600" fill="{t['text_muted']}">{esc(subsys)}</text>
      <text x="122" y="{y + 10.5}" class="sans" font-size="12.5" font-weight="600" fill="{t['text_primary']}">{esc(chip)}</text>
      <text x="235" y="{y + 10.5}" class="mono" font-size="10.8" fill="{t['accent_ice']}">{esc(pci_id)}</text>
      <text x="315" y="{y + 10.5}" class="mono" font-size="10.5" fill="{t['text_secondary']}">{esc(note)}</text>
      <rect x="454" y="{y - 3}" width="74" height="20" rx="10" fill="{bg}" stroke="{bd}" stroke-width="0.9"/>
      <text x="491" y="{y + 10.5}" text-anchor="middle" class="mono" font-size="9.5" font-weight="650" letter-spacing="0.4" fill="{fg}">{esc(badge)}</text>
      {sep}
    </g>"""
        )

    spec_items = [
        ("school", "Shandong University"),
        ("status", "Undergraduate · SDU"),
        ("laptop", "MagicBook Art 14 2025"),
        ("cpu", "Core Ultra 7 255H"),
        ("kernel", "macOS 26 Tahoe / C·C++"),
        ("tools", "Python · Shell · LaTeX"),
    ]
    spec_svgs = []
    sy = 57.0
    for idx, (k, v) in enumerate(spec_items):
        yy = sy + idx * 21.5
        spec_svgs.append(
            f'    <text x="588" y="{yy + 10:.1f}" class="mono" font-size="10.8" fill="{t["text_muted"]}">{esc(k)}</text>\n'
            f'    <text x="648" y="{yy + 10:.1f}" class="mono" font-size="10.8" fill="{t["accent_gold"]}">:</text>\n'
            f'    <text x="660" y="{yy + 10:.1f}" class="sans" font-size="11.8" font-weight="500" fill="{t["text_primary"]}">{esc(v)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="222" viewBox="0 0 880 222" role="img" aria-label="Arrow Lake-H hardware bring-up matrix and profile spec">
  <defs>
    <linearGradient id="panel-l" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['card_bg_2']}"/>
      <stop offset="100%" stop-color="{t['card_bg']}"/>
    </linearGradient>
    <linearGradient id="panel-r" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['card_bg_2']}"/>
      <stop offset="100%" stop-color="{t['card_bg']}"/>
    </linearGradient>
  </defs>
  <style>
    .sans {{ font-family: {SANS_FONT}; }}
    .mono {{ font-family: {MONO_FONT}; }}
  </style>

  <!-- Left Bento Card: Arrow Lake-H Bring-Up Matrix -->
  <rect x="0.5" y="0.5" width="550" height="221" rx="14" fill="url(#panel-l)" stroke="{t['border']}" stroke-width="1"/>
  <!-- Minimal header bar -->
  <path d="M14.5 1 H536.5 A13.5 13.5 0 0 1 550 14.5 V42 H1 V14.5 A13.5 13.5 0 0 1 14.5 1 Z" fill="{t['card_inner']}" opacity="0.65"/>
  <line x1="1" y1="42" x2="550" y2="42" stroke="{t['divider']}" stroke-width="1"/>
  <circle cx="22" cy="21.5" r="4.2" fill="{t['accent_gold']}" opacity="0.85"/>
  <circle cx="36" cy="21.5" r="4.2" fill="{t['accent_ice']}" opacity="0.85"/>
  <circle cx="50" cy="21.5" r="4.2" fill="{t['accent_mint']}" opacity="0.85"/>
  <text x="68" y="25" class="mono" font-size="11" font-weight="650" letter-spacing="0.8" fill="{t['text_primary']}">ARROW LAKE-H · BRING-UP LAB</text>
  <text x="528" y="25" text-anchor="end" class="mono" font-size="10" fill="{t['text_muted']}">MacBookPro16,2</text>

  <!-- Column headers -->
  <text x="41" y="56" class="mono" font-size="9" font-weight="600" letter-spacing="0.7" fill="{t['text_muted']}">DOMAIN</text>
  <text x="122" y="56" class="mono" font-size="9" font-weight="600" letter-spacing="0.7" fill="{t['text_muted']}">DEVICE</text>
  <text x="235" y="56" class="mono" font-size="9" font-weight="600" letter-spacing="0.7" fill="{t['text_muted']}">PCI / USB</text>
  <text x="315" y="56" class="mono" font-size="9" font-weight="600" letter-spacing="0.7" fill="{t['text_muted']}">PATH</text>
  <text x="491" y="56" text-anchor="middle" class="mono" font-size="9" font-weight="600" letter-spacing="0.7" fill="{t['text_muted']}">STATE</text>

  <!-- Rows -->
{chr(10).join(row_svgs)}

  <!-- Footer caption inside left card -->
  <text x="22" y="206" class="mono" font-size="9.8" fill="{t['text_muted']}">
    Verified via vhda_msgbuf, setupapi.dev.log &amp; kernel dmesg — real hardware logs only.
  </text>

  <!-- Right Bento Card: System / Profile Spec -->
  <rect x="564.5" y="0.5" width="315" height="221" rx="14" fill="url(#panel-r)" stroke="{t['border']}" stroke-width="1"/>
  <path d="M578.5 1 H865.5 A13.5 13.5 0 0 1 879 14.5 V42 H565 V14.5 A13.5 13.5 0 0 1 578.5 1 Z" fill="{t['card_inner']}" opacity="0.65"/>
  <line x1="565" y1="42" x2="879" y2="42" stroke="{t['divider']}" stroke-width="1"/>
  <text x="588" y="25" class="mono" font-size="11" font-weight="650" letter-spacing="0.8" fill="{t['text_primary']}">~/change48.yml</text>
  <text x="856" y="25" text-anchor="end" class="mono" font-size="10" fill="{t['accent_ice']}">UTF-8</text>

{chr(10).join(spec_svgs)}

  <!-- Bottom note inside right card -->
  <line x1="588" y1="192" x2="856" y2="192" stroke="{t['divider']}" stroke-width="0.9"/>
  <text x="588" y="208" class="mono" font-size="9.8" fill="{t['text_muted']}">since 2025-11</text>
  <text x="856" y="208" text-anchor="end" class="mono" font-size="9.8" fill="{t['accent_mint']}">● active</text>
</svg>
"""


def render_project_card(
    mode: str,
    *,
    eyebrow: str,
    tone: str,
    title: str,
    subtitle: str,
    line1: str,
    line2: str,
    lang: str,
    lang_color_key: str,
    chips: list[str],
    right_meta: str,
) -> str:
    t = THEMES[mode]
    accent = t[f"accent_{tone}"]
    accent_bg = t[f"accent_{tone}_bg"]
    accent_bd = t[f"accent_{tone}_border"]
    dot = t[lang_color_key]

    chip_svgs = []
    cx = int(42 + len(lang) * 7.2 + 14)
    for chip in chips:
        w = max(46, int(len(chip) * 6.5 + 16))
        chip_svgs.append(
            f'    <rect x="{cx}" y="122" width="{w}" height="20" rx="5" fill="{t["chip_bg"]}" stroke="{t["border_soft"]}" stroke-width="0.8"/>\n'
            f'    <text x="{cx + w / 2:.1f}" y="135.2" text-anchor="middle" class="mono" font-size="9.6" fill="{t["chip_text"]}">{esc(chip)}</text>'
        )
        cx += w + 7

    subtitle_svg = (
        f'  <text x="24" y="70" class="sans" font-size="11.5" font-weight="500" fill="{t["text_muted"]}">{esc(subtitle)}</text>'
        if subtitle
        else ""
    )
    desc_y1 = 89 if subtitle else 82
    desc_y2 = 107 if subtitle else 101

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="432" height="158" viewBox="0 0 432 158" role="img" aria-label="{esc(title)} repository card">
  <defs>
    <linearGradient id="pc-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['card_bg_2']}"/>
      <stop offset="100%" stop-color="{t['card_bg']}"/>
    </linearGradient>
    <linearGradient id="pc-top" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{accent}"/>
      <stop offset="100%" stop-color="{accent}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <style>
    .sans {{ font-family: {SANS_FONT}; }}
    .mono {{ font-family: {MONO_FONT}; }}
  </style>

  <rect x="0.5" y="0.5" width="431" height="157" rx="14" fill="url(#pc-bg)" stroke="{t['border']}" stroke-width="1"/>
  <rect x="24" y="1" width="110" height="2.2" rx="1.1" fill="url(#pc-top)"/>

  <!-- Eyebrow pill + arrow -->
  <rect x="24" y="18" width="{max(106, int(len(eyebrow) * 6.3 + 18))}" height="19" rx="9.5" fill="{accent_bg}" stroke="{accent_bd}" stroke-width="0.9"/>
  <text x="{24 + max(106, int(len(eyebrow) * 6.3 + 18)) / 2:.1f}" y="30.8" text-anchor="middle" class="mono" font-size="9.2" font-weight="650" letter-spacing="0.4" fill="{accent}">{esc(eyebrow)}</text>
  <text x="408" y="31.5" text-anchor="end" class="mono" font-size="13" fill="{t['text_muted']}">↗</text>

  <!-- Repo title -->
  <text x="24" y="57" class="sans" font-size="17" font-weight="700" letter-spacing="-0.2" fill="{t['text_primary']}">{esc(title)}</text>
{subtitle_svg}

  <!-- Description -->
  <text x="24" y="{desc_y1}" class="sans" font-size="12" fill="{t['text_secondary']}">{esc(line1)}</text>
  <text x="24" y="{desc_y2}" class="sans" font-size="12" fill="{t['text_secondary']}">{esc(line2)}</text>

  <!-- Footer -->
  <circle cx="29" cy="132" r="4.2" fill="{dot}"/>
  <text x="39" y="135.8" class="mono" font-size="10.8" font-weight="500" fill="{t['text_secondary']}">{esc(lang)}</text>

{chr(10).join(chip_svgs)}

  <text x="408" y="135.8" text-anchor="end" class="mono" font-size="10.3" font-weight="600" fill="{accent}">{esc(right_meta)}</text>
</svg>
"""


def build_smooth_path(points: list[tuple[float, float]]) -> str:
    """Create a smooth monotonic-feeling cubic Bezier path through chart points."""
    if not points:
        return ""
    if len(points) == 1:
        return f"M{points[0][0]:.1f},{points[0][1]:.1f}"
    parts = [f"M{points[0][0]:.1f},{points[0][1]:.1f}"]
    for i in range(len(points) - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        cx = (x0 + x1) / 2.0
        parts.append(f"C{cx:.1f},{y0:.1f} {cx:.1f},{y1:.1f} {x1:.1f},{y1:.1f}")
    return " ".join(parts)


def render_stats_panel(mode: str, stats: dict) -> str:
    t = THEMES[mode]
    is_dark = mode == "dark"

    kpis = [
        (str(stats["total_contributions"]), "Contributions (1Y)", f"{stats['active_days']} active days", "ice"),
        (str(stats["merged_prs"]), "Merged Upstream PRs", "Wi-Fi & Bluetooth", "violet"),
        (str(stats["public_issues"]), "Diagnostic Issues", "Arrow Lake-H logs", "gold"),
        (str(stats["upstream_repos"]), "Repos Contributed", "Public ecosystem", "mint"),
    ]

    kpi_svgs = []
    for idx, (val, label, sub, tone) in enumerate(kpis):
        col = idx % 2
        row = idx // 2
        x = 20 + col * 204
        y = 48 + row * 59
        accent = t[f"accent_{tone}"]
        kpi_svgs.append(
            f"""    <g>
      <rect x="{x}" y="{y}" width="192" height="50" rx="10" fill="{t['card_inner']}" stroke="{t['border_soft']}" stroke-width="1"/>
      <rect x="{x + 1}" y="{y + 11}" width="2.8" height="28" rx="1.4" fill="{accent}"/>
      <text x="{x + 36}" y="{y + 32}" text-anchor="middle" class="sans" font-size="21" font-weight="750" fill="{t['text_primary']}">{esc(val)}</text>
      <text x="{x + 68}" y="{y + 22}" class="sans" font-size="11.2" font-weight="600" fill="{t['text_secondary']}">{esc(label)}</text>
      <text x="{x + 68}" y="{y + 37}" class="mono" font-size="9.6" fill="{t['text_muted']}">{esc(sub)}</text>
    </g>"""
        )

    # Weekly velocity curve on the right
    counts = stats.get("weekly_counts") or [0] * 14
    max_val = max(max(counts), 1)
    chart_x, chart_y, chart_w, chart_h = 468.0, 68.0, 382.0, 68.0
    usable_h = chart_h - 18.0
    n = len(counts)
    step = chart_w / max(n - 1, 1)

    pts = []
    bars = []
    for i, c in enumerate(counts):
        px = chart_x + i * step
        ratio = c / max_val
        py = chart_y + chart_h - ratio * usable_h
        pts.append((px, py))
        if c > 0:
            bh = max(3.0, ratio * usable_h)
            by = chart_y + chart_h - bh
            bars.append(
                f'      <rect x="{px - 4.5:.1f}" y="{by:.1f}" width="9" height="{bh:.1f}" rx="3" '
                f'fill="{t["accent_ice"]}" opacity="{0.22 if is_dark else 0.25}"/>'
            )

    line_d = build_smooth_path(pts)
    area_d = f"{line_d} L{pts[-1][0]:.1f},{chart_y + chart_h:.1f} L{pts[0][0]:.1f},{chart_y + chart_h:.1f} Z"

    peak_idx = max(range(n), key=lambda i: counts[i])
    peak_x, peak_y = pts[peak_idx]
    peak_week_val = counts[peak_idx]
    peak_label_x = min(max(peak_x, chart_x + 30), chart_x + chart_w - 30)
    peak_label_y = peak_y - 10.5

    labels = stats.get("week_labels") or ["", "", "", ""]
    tick_xs = [chart_x, chart_x + chart_w / 3, chart_x + 2 * chart_w / 3, chart_x + chart_w]
    tick_anchors = ["start", "middle", "middle", "end"]
    tick_svgs = "\n".join(
        f'    <text x="{tx:.1f}" y="{chart_y + chart_h + 15:.1f}" text-anchor="{anc}" class="mono" font-size="9.5" fill="{t["text_muted"]}">{esc(lbl)}</text>'
        for tx, anc, lbl in zip(tick_xs, tick_anchors, labels)
    )

    peak_caption = (
        f"peak {stats['peak_count']}/day ({stats['peak_day'][5:]})"
        if stats.get("peak_day") and stats.get("peak_count", 0) > 0
        else "14-week pulse"
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="184" viewBox="0 0 880 184" role="img" aria-label="GitHub activity summary and 14-week velocity pulse">
  <defs>
    <linearGradient id="st-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['card_bg_2']}"/>
      <stop offset="100%" stop-color="{t['card_bg']}"/>
    </linearGradient>
    <linearGradient id="area-fill" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['accent_ice']}" stop-opacity="{0.36 if is_dark else 0.32}"/>
      <stop offset="100%" stop-color="{t['accent_ice']}" stop-opacity="0.01"/>
    </linearGradient>
    <linearGradient id="curve-stroke" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent_ice']}" stop-opacity="0.5"/>
      <stop offset="72%" stop-color="{t['accent_ice']}"/>
      <stop offset="100%" stop-color="{t['accent_gold']}"/>
    </linearGradient>
  </defs>
  <style>
    .sans {{ font-family: {SANS_FONT}; }}
    .mono {{ font-family: {MONO_FONT}; }}
  </style>

  <rect x="0.5" y="0.5" width="879" height="183" rx="14" fill="url(#st-bg)" stroke="{t['border']}" stroke-width="1"/>

  <!-- Header -->
  <text x="22" y="29" class="mono" font-size="11" font-weight="650" letter-spacing="0.8" fill="{t['text_primary']}">ACTIVITY TELEMETRY</text>
  <text x="172" y="29" class="mono" font-size="10" fill="{t['text_muted']}">·  live public stats</text>
  <text x="856" y="29" text-anchor="end" class="mono" font-size="9.8" fill="{t['text_muted']}">synced {esc(stats['updated_at'])} · github actions</text>
  <line x1="20" y1="38" x2="860" y2="38" stroke="{t['divider']}" stroke-width="0.9"/>

  <!-- Left 2x2 KPI tiles -->
{chr(10).join(kpi_svgs)}

  <!-- Vertical separator -->
  <line x1="440" y1="48" x2="440" y2="156" stroke="{t['divider']}" stroke-width="0.9"/>

  <!-- Right chart header -->
  <text x="468" y="55" class="mono" font-size="10" font-weight="600" fill="{t['text_secondary']}">14-WEEK CONTRIBUTION PULSE</text>
  <text x="850" y="55" text-anchor="end" class="mono" font-size="9.6" fill="{t['accent_gold']}">{esc(peak_caption)}</text>

  <!-- Subtle horizontal guide lines -->
  <g stroke="{t['grid_line']}" stroke-width="0.9" stroke-dasharray="3,4">
    <line x1="{chart_x:.0f}" y1="{chart_y + 10:.0f}" x2="{chart_x + chart_w:.0f}" y2="{chart_y + 10:.0f}"/>
    <line x1="{chart_x:.0f}" y1="{chart_y + chart_h / 2:.0f}" x2="{chart_x + chart_w:.0f}" y2="{chart_y + chart_h / 2:.0f}"/>
  </g>
  <line x1="{chart_x:.0f}" y1="{chart_y + chart_h:.0f}" x2="{chart_x + chart_w:.0f}" y2="{chart_y + chart_h:.0f}" stroke="{t['divider']}" stroke-width="1"/>

  <!-- Subtle weekly bars -->
  <g>
{chr(10).join(bars)}
  </g>

  <!-- Smooth area & line -->
  <path d="{area_d}" fill="url(#area-fill)"/>
  <path d="{line_d}" fill="none" stroke="url(#curve-stroke)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>

  <!-- Peak highlight dot -->
  <circle cx="{peak_x:.1f}" cy="{peak_y:.1f}" r="6.5" fill="{t['accent_gold']}" opacity="0.22"/>
  <circle cx="{peak_x:.1f}" cy="{peak_y:.1f}" r="3.4" fill="{t['accent_gold']}" stroke="{t['card_bg']}" stroke-width="1.4"/>
  <rect x="{peak_label_x - 24:.1f}" y="{peak_label_y - 10.5:.1f}" width="48" height="14" rx="4" fill="{t['accent_gold_bg']}" stroke="{t['accent_gold_border']}" stroke-width="0.7"/>
  <text x="{peak_label_x:.1f}" y="{peak_label_y - 0.5:.1f}" text-anchor="middle" class="mono" font-size="8.6" font-weight="650" fill="{t['accent_gold']}">{peak_week_val}/wk</text>

  <!-- X-axis month ticks -->
{tick_svgs}

  <!-- Subtle bottom footnote -->
  <text x="22" y="172" class="mono" font-size="9.4" fill="{t['text_muted']}">
    Self-hosted SVG · zero third-party card outages · {stats['public_repos']} public repos
  </text>
</svg>
"""


def render_footer(mode: str) -> str:
    t = THEMES[mode]
    is_dark = mode == "dark"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="880" height="66" viewBox="0 0 880 66" role="img" aria-label="Alpine horizon footer">
  <defs>
    <clipPath id="ft-clip">
      <rect x="0.5" y="0.5" width="879" height="65" rx="12"/>
    </clipPath>
    <linearGradient id="ft-sky" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['sky_top']}"/>
      <stop offset="50%" stop-color="{t['sky_mid']}"/>
      <stop offset="100%" stop-color="{t['sky_bottom']}"/>
    </linearGradient>
    <linearGradient id="ft-line" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent_gold']}" stop-opacity="0.1"/>
      <stop offset="35%" stop-color="{t['accent_gold']}" stop-opacity="0.55"/>
      <stop offset="68%" stop-color="{t['accent_ice']}" stop-opacity="0.6"/>
      <stop offset="100%" stop-color="{t['accent_ice']}" stop-opacity="0.1"/>
    </linearGradient>
  </defs>
  <style>
    .mono {{ font-family: {MONO_FONT}; }}
  </style>

  <g clip-path="url(#ft-clip)">
    <rect width="880" height="66" fill="url(#ft-sky)"/>
    <path d="M0 66 L0 54 L88 46 L156 52 L232 41 L294 50 L374 44 L448 53 L528 42 L598 51 L676 39 L752 49 L824 43 L880 50 L880 66 Z"
          fill="{t['mtn_far']}" opacity="{0.52 if is_dark else 0.48}"/>
    <path d="M0 54 L88 46 L156 52 L232 41 L294 50 L374 44 L448 53 L528 42 L598 51 L676 39 L752 49 L824 43 L880 50"
          fill="none" stroke="url(#ft-line)" stroke-width="1.2"/>
    <path d="M0 66 L0 59 L132 54 L268 60 L402 52 L548 59 L696 51 L818 57 L880 55 L880 66 Z"
          fill="{t['card_bg']}" opacity="{0.86 if is_dark else 0.78}"/>
    <text x="440" y="28" text-anchor="middle" class="mono" font-size="11" letter-spacing="0.6" fill="{t['text_secondary']}">
      Keep digging into the logs  ·  change48  ·  Shandong University
    </text>
  </g>
  <rect x="0.5" y="0.5" width="879" height="65" rx="12" fill="none" stroke="{t['border']}" stroke-width="1"/>
</svg>
"""


def generate_all(stats: dict) -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    study_stars = stats.get("study_squad_stars", 0)
    alc_stars = stats.get("alc256_stars", 0)

    projects = [
        (
            "card-alc256",
            dict(
                eyebrow="ORIGINAL · AUDIO BRING-UP",
                tone="mint",
                title="ALC256-ARROWLAKE-HDA",
                subtitle="Realtek ALC256 · Intel Arrow Lake-H (8086:7728)",
                line1="在 macOS 26 Tahoe 上排查内置声卡：排除 AppleHDA 后",
                line2="切入 VoodooHDA layout 97，修复引脚撞号与音量控制。",
                lang="Python",
                lang_color_key="dot_python",
                chips=["OpenCore", "VoodooHDA", "macOS 26"],
                right_meta=f"★ {alc_stars}" if alc_stars > 0 else "WORKING",
            ),
        ),
        (
            "card-study-squad",
            dict(
                eyebrow="ORIGINAL · MULTI-AGENT",
                tone="gold",
                title="study-squad",
                subtitle="学习陪跑团 · WorkBuddy 专家团",
                line1="课件归档转可引用 Markdown，刷题解答逐条标注出处，",
                line2="错题按 D1/D3/D7/D15/D30 遗忘曲线自动排期复习。",
                lang="Shell",
                lang_color_key="dot_shell",
                chips=["AI Agent", "Markdown", "SOP"],
                right_meta=f"★ {study_stars}" if study_stars > 0 else "ACTIVE",
            ),
        ),
        (
            "card-airportbz",
            dict(
                eyebrow="KEXT FORK · PR #1 MERGED",
                tone="violet",
                title="AirportBZ",
                subtitle="HuajiFruit/AirportBZ · Intel BE201 (8086:7740)",
                line1="原生 macOS Intel Wi-Fi 实验驱动：新增 BZ + GF",
                line2="(AX211 级射频) 支持与 bz-b0-gf-a0 固件适配。",
                lang="C",
                lang_color_key="dot_c",
                chips=["C++", "iwx", "8086:7740"],
                right_meta="MERGED",
            ),
        ),
        (
            "card-intelbt",
            dict(
                eyebrow="KEXT FORK · PR #2 MERGED",
                tone="ice",
                title="IntelBluetoothFirmware",
                subtitle="lshbluesky/IntelBluetoothFirmware · 8087:0033",
                line1="macOS 26 Tahoe Intel 蓝牙内核扩展：补充 BlazarU",
                line2="(hw_variant 0x1d) 识别与 ibt-0093-0041 固件。",
                lang="C++",
                lang_color_key="dot_cpp",
                chips=["IOKit", "BlazarU", "8087:0033"],
                right_meta="MERGED",
            ),
        ),
    ]

    written = []
    for mode in ("dark", "light"):
        outputs = {
            f"hero-{mode}.svg": render_hero(mode),
            f"hardware-{mode}.svg": render_hardware_panel(mode),
            f"stats-{mode}.svg": render_stats_panel(mode, stats),
            f"footer-{mode}.svg": render_footer(mode),
        }
        for slug, kwargs in projects:
            outputs[f"{slug}-{mode}.svg"] = render_project_card(mode, **kwargs)

        for filename, content in outputs.items():
            path = ASSETS_DIR / filename
            path.write_text(content, encoding="utf-8", newline="\n")
            written.append(filename)

    print(f"Generated {len(written)} SVG assets in {ASSETS_DIR}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate GitHub profile SVG assets.")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Fetch live stats from GitHub GraphQL API using GITHUB_TOKEN env var.",
    )
    parser.add_argument(
        "--snapshot",
        type=Path,
        default=None,
        help="Optional JSON file containing pre-fetched stats.",
    )
    args = parser.parse_args()

    stats = dict(DEFAULT_STATS)
    if args.snapshot and args.snapshot.exists():
        stats.update(json.loads(args.snapshot.read_text(encoding="utf-8")))
    elif args.live:
        token = os.environ.get("GITHUB_TOKEN", "").strip()
        if not token:
            print("Warning: GITHUB_TOKEN not set; falling back to default stats.")
        else:
            try:
                stats = fetch_live_stats(token)
                print(
                    f"Fetched live stats: contributions={stats['total_contributions']}, "
                    f"merged_prs={stats['merged_prs']}, issues={stats['public_issues']}, "
                    f"upstream={stats['upstream_repos']}, public_repos={stats['public_repos']}"
                )
            except (urllib.error.URLError, RuntimeError, KeyError, ValueError) as exc:
                print(f"Warning: failed to fetch live stats ({exc}); using defaults.")

    generate_all(stats)


if __name__ == "__main__":
    main()
