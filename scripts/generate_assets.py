#!/usr/bin/env python3
"""Liquid-glass sci-fi GitHub profile telemetry (dual-theme, animated SVG).

Design goals
------------
* Sci-fi HUD + light-green "liquid glass" look, animated with SMIL only
  (GitHub renders README images through <img>, where scripts are disabled but
  SMIL animations still run).
* Minimal, and NO personal information: only aggregate commit-activity numbers
  derived from the public contribution calendar.
* Stdlib only, so GitHub Actions can refresh the assets with zero pip installs.

Usage
-----
    python scripts/generate_assets.py --live     # fetch real data (needs a token)
    python scripts/generate_assets.py --sample   # synthetic data for design previews
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import os
import random
import sys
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

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

THEMES = {
    "dark": {
        "bg0": "#04130e",
        "bg1": "#0a231b",
        "bg2": "#0e2e24",
        "blob_a": "#6ff2bd",
        "blob_b": "#2fd6a4",
        "blob_c": "#d8fff0",
        "blob_op": 0.52,
        "glass_top": "#ffffff",
        "glass_top_op": 0.11,
        "glass_bot": "#ffffff",
        "glass_bot_op": 0.035,
        "tile_top_op": 0.10,
        "tile_bot_op": 0.03,
        "stroke_hi": "#d6fff0",
        "stroke_hi_op": 0.62,
        "stroke_lo": "#d6fff0",
        "stroke_lo_op": 0.07,
        "inner_op": 0.10,
        "text_hi": "#f0fff8",
        "text_mid": "#a9dcc7",
        "text_lo": "#6ea893",
        "accent": "#8dffc9",
        "accent2": "#5fe6b0",
        "grid": "#9dffd6",
        "grid_op": 0.055,
        "cell0": "#ffffff",
        "cell0_op": 0.055,
        "cells": ["#1b5a45", "#2b8c69", "#4fc999", "#a5ffd8"],
        "shadow": "#000000",
        "shadow_op": 0.42,
        "sheen": "#ffffff",
        "sheen_op": 0.13,
        "orb_hi": "#ffffff",
        "orb_hi_op": 0.30,
        "orb_lo": "#2fd6a4",
        "orb_lo_op": 0.26,
        "drop_hi": "#ffffff",
        "drop_hi_op": 0.30,
        "drop_lo": "#6ff2bd",
        "drop_lo_op": 0.16,
        "drop_stroke": "#d6fff0",
        "drop_stroke_op": 0.50,
    },
    "light": {
        "bg0": "#eefaf4",
        "bg1": "#d9f2e6",
        "bg2": "#c3e9d6",
        "blob_a": "#5fd6a6",
        "blob_b": "#2fbf8b",
        "blob_c": "#a9f0d2",
        "blob_op": 0.92,
        "glass_top": "#ffffff",
        "glass_top_op": 0.52,
        "glass_bot": "#ffffff",
        "glass_bot_op": 0.16,
        "tile_top_op": 0.70,
        "tile_bot_op": 0.34,
        "stroke_hi": "#ffffff",
        "stroke_hi_op": 0.98,
        "stroke_lo": "#3fb98d",
        "stroke_lo_op": 0.58,
        "inner_op": 0.60,
        "text_hi": "#0b2f24",
        "text_mid": "#25604c",
        "text_lo": "#3f7d67",
        "accent": "#0a8560",
        "accent2": "#12b37f",
        "grid": "#0f7a58",
        "grid_op": 0.085,
        "cell0": "#0f7a58",
        "cell0_op": 0.15,
        "cells": ["#bfe8d5", "#86d6b4", "#45bf90", "#0c9a6c"],
        "shadow": "#0b3a2b",
        "shadow_op": 0.17,
        "sheen": "#ffffff",
        "sheen_op": 0.62,
        "orb_hi": "#ffffff",
        "orb_hi_op": 0.95,
        "orb_lo": "#2fbf8b",
        "orb_lo_op": 0.55,
        "drop_hi": "#ffffff",
        "drop_hi_op": 0.95,
        "drop_lo": "#2fbf8b",
        "drop_lo_op": 0.46,
        "drop_stroke": "#2fbf8b",
        "drop_stroke_op": 0.55,
    },
}


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def closed_catmull_rom(points: list[tuple[float, float]], tension: float = 1.0) -> str:
    """Closed smooth path through points (identical command structure for any input
    with the same point count, which is what SMIL `d` morphing requires)."""
    n = len(points)
    parts = [f"M{points[0][0]:.1f},{points[0][1]:.1f}"]
    for i in range(n):
        p0 = points[(i - 1) % n]
        p1 = points[i]
        p2 = points[(i + 1) % n]
        p3 = points[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6 * tension, p1[1] + (p2[1] - p0[1]) / 6 * tension)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6 * tension, p2[1] - (p3[1] - p1[1]) / 6 * tension)
        parts.append(
            f"C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}"
        )
    parts.append("Z")
    return " ".join(parts)


def blob_path(cx: float, cy: float, r: float, seed: int, jitter: float = 0.20, n: int = 8) -> str:
    rnd = random.Random(seed)
    pts = []
    for i in range(n):
        ang = 2 * math.pi * i / n
        rr = r * (1 + rnd.uniform(-jitter, jitter))
        pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    return closed_catmull_rom(pts)


def morphing_blob(
    cx: float,
    cy: float,
    r: float,
    seed: int,
    grad: str,
    morph_dur: str,
    drift: str,
    drift_dur: str,
    *,
    jitter: float = 0.20,
    n: int = 8,
) -> str:
    variants = [blob_path(cx, cy, r, seed + k, jitter, n) for k in range(3)]
    values = ";".join(variants + [variants[0]])
    return f"""  <g>
    <animateTransform attributeName="transform" type="translate" values="{drift}" dur="{drift_dur}" repeatCount="indefinite"/>
    <path d="{variants[0]}" fill="url(#{grad})">
      <animate attributeName="d" values="{values}" dur="{morph_dur}" repeatCount="indefinite"/>
    </path>
  </g>"""


def droplet(cx: float, cy: float, r: float, prefix: str, t: dict, dur: float, delay: float) -> str:
    float_px = 5 + r * 0.9
    return f"""  <g>
    <animateTransform attributeName="transform" type="translate" values="0 0; 0 -{float_px:.1f}; 0 0" dur="{dur}s" begin="{delay}s" repeatCount="indefinite"/>
    <circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#{prefix}-drop)"/>
    <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t['drop_stroke']}" stroke-opacity="{t['drop_stroke_op']}" stroke-width="0.8"/>
    <circle cx="{cx - r * 0.34:.1f}" cy="{cy - r * 0.38:.1f}" r="{r * 0.24:.1f}" fill="#ffffff" opacity="0.8"/>
  </g>"""


def particle(cx: float, cy: float, r: float, color: str, dur: float, delay: float, op: float) -> str:
    return f"""  <circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}" opacity="{op}">
    <animate attributeName="opacity" values="{op};{op * 0.15:.2f};{op}" dur="{dur}s" begin="{delay}s" repeatCount="indefinite"/>
  </circle>"""


def style_block() -> str:
    return f"""  <style>
    .sans {{ font-family: {SANS_FONT}; }}
    .mono {{ font-family: {MONO_FONT}; }}
  </style>"""


def bg_defs(prefix: str, t: dict) -> str:
    return f"""    <linearGradient id="{prefix}-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['bg0']}"/>
      <stop offset="55%" stop-color="{t['bg1']}"/>
      <stop offset="100%" stop-color="{t['bg2']}"/>
    </linearGradient>
    <radialGradient id="{prefix}-blob-a" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['blob_a']}" stop-opacity="{t['blob_op']}"/>
      <stop offset="55%" stop-color="{t['blob_a']}" stop-opacity="{t['blob_op'] * 0.32:.2f}"/>
      <stop offset="100%" stop-color="{t['blob_a']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{prefix}-blob-b" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['blob_b']}" stop-opacity="{t['blob_op']}"/>
      <stop offset="55%" stop-color="{t['blob_b']}" stop-opacity="{t['blob_op'] * 0.32:.2f}"/>
      <stop offset="100%" stop-color="{t['blob_b']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{prefix}-blob-c" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['blob_c']}" stop-opacity="{t['blob_op'] * 0.85:.2f}"/>
      <stop offset="55%" stop-color="{t['blob_c']}" stop-opacity="{t['blob_op'] * 0.28:.2f}"/>
      <stop offset="100%" stop-color="{t['blob_c']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{prefix}-drop" cx="35%" cy="30%" r="75%">
      <stop offset="0%" stop-color="{t['drop_hi']}" stop-opacity="{t['drop_hi_op']}"/>
      <stop offset="100%" stop-color="{t['drop_lo']}" stop-opacity="{t['drop_lo_op']}"/>
    </radialGradient>
    <filter id="{prefix}-shadow" x="-8%" y="-20%" width="116%" height="150%">
      <feGaussianBlur stdDeviation="11"/>
    </filter>"""


def glass_defs(prefix: str, t: dict, panel: tuple[float, float, float, float, float]) -> str:
    x, y, w, h, r = panel
    return f"""    <linearGradient id="{prefix}-glass" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['glass_top']}" stop-opacity="{t['glass_top_op']}"/>
      <stop offset="100%" stop-color="{t['glass_bot']}" stop-opacity="{t['glass_bot_op']}"/>
    </linearGradient>
    <linearGradient id="{prefix}-tile" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['glass_top']}" stop-opacity="{t['tile_top_op']}"/>
      <stop offset="100%" stop-color="{t['glass_bot']}" stop-opacity="{t['tile_bot_op']}"/>
    </linearGradient>
    <linearGradient id="{prefix}-stroke" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['stroke_hi']}" stop-opacity="{t['stroke_hi_op']}"/>
      <stop offset="48%" stop-color="{t['stroke_hi']}" stop-opacity="{t['stroke_lo_op']}"/>
      <stop offset="100%" stop-color="{t['stroke_lo']}" stop-opacity="{t['stroke_lo_op']}"/>
    </linearGradient>
    <linearGradient id="{prefix}-sheen" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['sheen']}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{t['sheen']}" stop-opacity="{t['sheen_op']}"/>
      <stop offset="100%" stop-color="{t['sheen']}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="{prefix}-clip">
      <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/>
    </clipPath>"""


def glass_panel(prefix: str, t: dict, panel: tuple[float, float, float, float, float], sheen_dur: float = 9.0) -> str:
    x, y, w, h, r = panel
    return f"""  <!-- glass panel -->
  <rect x="{x + 2}" y="{y + 12}" width="{w - 4}" height="{h}" rx="{r}" fill="{t['shadow']}" opacity="{t['shadow_op']}" filter="url(#{prefix}-shadow)"/>
  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="url(#{prefix}-glass)"/>
  <rect x="{x + 0.5}" y="{y + 0.5}" width="{w - 1}" height="{h - 1}" rx="{r}" fill="none" stroke="url(#{prefix}-stroke)" stroke-width="1"/>
  <rect x="{x + 1.5}" y="{y + 1.5}" width="{w - 3}" height="{h - 3}" rx="{r - 1.5}" fill="none" stroke="{t['stroke_hi']}" stroke-opacity="{t['inner_op']}" stroke-width="0.6"/>
  <g clip-path="url(#{prefix}-clip)">
    <g transform="skewX(-20)">
      <rect x="{x - 220}" y="{y - 30}" width="130" height="{h + 60}" fill="url(#{prefix}-sheen)">
        <animateTransform attributeName="transform" type="translate" from="0 0" to="{w + 520:.0f} 0" dur="{sheen_dur}s" repeatCount="indefinite"/>
      </rect>
    </g>
  </g>"""


def hud_brackets(x: float, y: float, w: float, h: float, t: dict, inset: float = 16, arm: float = 28) -> str:
    a, b = inset, inset + arm
    paths = [
        f"M{x + a} {y + b} V{y + a} H{x + b}",
        f"M{x + w - b} {y + a} H{x + w - a} V{y + b}",
        f"M{x + a} {y + h - b} V{y + h - a} H{x + b}",
        f"M{x + w - b} {y + h - a} H{x + w - a} V{y + h - b}",
    ]
    d = " ".join(paths)
    return (
        f'  <path d="{d}" fill="none" stroke="{t["accent"]}" stroke-width="1.4" '
        f'stroke-linecap="round" stroke-linejoin="round" opacity="0.72"/>'
    )


def grid_lines(w: int, h: int, step: int, t: dict) -> str:
    lines = []
    for yy in range(step, h, step):
        lines.append(f'<line x1="0" y1="{yy}" x2="{w}" y2="{yy}"/>')
    for xx in range(step, w, step):
        lines.append(f'<line x1="{xx}" y1="0" x2="{xx}" y2="{h}"/>')
    return (
        f'  <g stroke="{t["grid"]}" stroke-width="0.8" opacity="{t["grid_op"]}">'
        + "".join(lines)
        + "</g>"
    )


def svg_open(w: int, h: int, label: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">'
    )


# --------------------------------------------------------------------------- #
# Renderers
# --------------------------------------------------------------------------- #
def render_hero(mode: str) -> str:
    t = THEMES[mode]
    p = "hero"
    W, H = 880, 300
    panel = (32.0, 40.0, 816.0, 220.0, 30.0)

    blobs = "\n".join(
        [
            morphing_blob(214, 124, 150, 11, f"{p}-blob-a", "16s", "0 0; 22 -14; -16 12; 0 0", "22s"),
            morphing_blob(676, 188, 168, 23, f"{p}-blob-b", "21s", "0 0; -24 16; 18 -10; 0 0", "27s"),
            morphing_blob(468, 252, 128, 37, f"{p}-blob-c", "14s", "0 0; 14 10; -20 -8; 0 0", "19s"),
        ]
    )

    drops = "\n".join(
        [
            droplet(118, 96, 13, p, t, 6.4, 0.0),
            droplet(452, 78, 8, p, t, 5.2, 1.3),
            droplet(558, 232, 10, p, t, 7.1, 2.2),
            droplet(812, 232, 7, p, t, 5.8, 0.7),
            droplet(246, 236, 6, p, t, 6.0, 3.0),
        ]
    )

    particles = "\n".join(
        particle(x, y, r, t["accent"], dur, delay, op)
        for x, y, r, dur, delay, op in [
            (96, 176, 1.6, 3.6, 0.2, 0.8),
            (176, 66, 1.2, 4.4, 1.1, 0.6),
            (300, 190, 1.4, 3.9, 2.0, 0.7),
            (392, 130, 1.1, 5.0, 0.6, 0.5),
            (520, 118, 1.5, 4.1, 1.7, 0.7),
            (604, 66, 1.2, 4.7, 2.6, 0.55),
            (800, 100, 1.5, 3.7, 0.9, 0.7),
            (740, 250, 1.2, 4.3, 1.5, 0.55),
            (140, 250, 1.3, 4.9, 2.9, 0.6),
        ]
    )

    orb_cx, orb_cy = 716.0, 150.0
    liquid_a = [blob_path(orb_cx, orb_cy + 18, 46, 101, 0.24, 8) for _ in range(3)]
    liquid_a_vals = ";".join([liquid_a[0], blob_path(orb_cx, orb_cy + 14, 50, 102, 0.24, 8), blob_path(orb_cx, orb_cy + 20, 44, 103, 0.24, 8), liquid_a[0]])
    liquid_b_vals = ";".join(
        [
            blob_path(orb_cx - 8, orb_cy + 34, 30, 201, 0.26, 8),
            blob_path(orb_cx + 6, orb_cy + 30, 34, 202, 0.26, 8),
            blob_path(orb_cx - 2, orb_cy + 36, 28, 203, 0.26, 8),
            blob_path(orb_cx - 8, orb_cy + 34, 30, 201, 0.26, 8),
        ]
    )

    return f"""{svg_open(W, H, "Animated liquid-glass telemetry core")}
  <defs>
{bg_defs(p, t)}
{glass_defs(p, t, panel)}
    <linearGradient id="{p}-title" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['text_hi']}"/>
      <stop offset="100%" stop-color="{t['accent']}"/>
    </linearGradient>
    <radialGradient id="{p}-orb-glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['blob_a']}" stop-opacity="0.42"/>
      <stop offset="60%" stop-color="{t['blob_a']}" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="{t['blob_a']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{p}-orb-body" cx="34%" cy="28%" r="78%">
      <stop offset="0%" stop-color="{t['orb_hi']}" stop-opacity="{t['orb_hi_op']}"/>
      <stop offset="48%" stop-color="{t['blob_a']}" stop-opacity="{0.14 if mode == 'dark' else 0.42}"/>
      <stop offset="100%" stop-color="{t['orb_lo']}" stop-opacity="{t['orb_lo_op']}"/>
    </radialGradient>
    <linearGradient id="{p}-orb-rim" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.95"/>
      <stop offset="55%" stop-color="#ffffff" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="{t['accent']}" stop-opacity="0.45"/>
    </linearGradient>
    <radialGradient id="{p}-orb-spec" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="{p}-liquid" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['blob_c']}" stop-opacity="0.80"/>
      <stop offset="100%" stop-color="{t['blob_a']}" stop-opacity="0.35"/>
    </linearGradient>
    <linearGradient id="{p}-liquid2" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['blob_b']}" stop-opacity="0.60"/>
      <stop offset="100%" stop-color="{t['blob_a']}" stop-opacity="0.15"/>
    </linearGradient>
    <clipPath id="{p}-orb-clip">
      <circle cx="{orb_cx}" cy="{orb_cy}" r="72"/>
    </clipPath>
  </defs>
{style_block()}

  <!-- base -->
  <rect width="{W}" height="{H}" rx="22" fill="url(#{p}-bg)"/>
{grid_lines(W, H, 40, t)}

  <!-- liquid blobs -->
{blobs}

  <!-- glass droplets & particles -->
{drops}
{particles}

{glass_panel(p, t, panel)}
{hud_brackets(panel[0], panel[1], panel[2], panel[3], t)}

  <!-- HUD label -->
  <g>
    <circle cx="72" cy="88" r="4" fill="{t['accent']}">
      <animate attributeName="r" values="4;7.5;4" dur="2.6s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="1;0.25;1" dur="2.6s" repeatCount="indefinite"/>
    </circle>
    <circle cx="72" cy="88" r="11" fill="none" stroke="{t['accent']}" stroke-width="1" opacity="0.5">
      <animate attributeName="r" values="6;18" dur="2.6s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.55;0" dur="2.6s" repeatCount="indefinite"/>
    </circle>
    <text x="92" y="92" class="mono" font-size="11" font-weight="600" letter-spacing="2.2" fill="{t['accent']}">TELEMETRY FEED · LIVE</text>
  </g>

  <!-- title -->
  <text x="68" y="150" class="sans" font-size="44" font-weight="700" letter-spacing="1.6" fill="url(#{p}-title)">ACTIVITY CORE</text>
  <text x="70" y="180" class="mono" font-size="12.5" letter-spacing="0.4" fill="{t['text_mid']}">commit-driven · auto-sync every 6h</text>
  <text x="70" y="214" class="sans" font-size="14.5" font-weight="500" fill="{t['text_mid']}">每一次提交，都会在这里泛起涟漪。</text>

  <!-- accent underline with travelling glint -->
  <rect x="70" y="232" width="72" height="2.4" rx="1.2" fill="{t['accent']}" opacity="0.35"/>
  <rect x="70" y="232" width="22" height="2.4" rx="1.2" fill="{t['accent']}">
    <animate attributeName="x" values="70;118;70" dur="4.2s" repeatCount="indefinite"/>
  </rect>

  <!-- liquid glass orb -->
  <g>
    <circle cx="{orb_cx}" cy="{orb_cy}" r="112" fill="url(#{p}-orb-glow)">
      <animate attributeName="opacity" values="0.62;1;0.62" dur="5.4s" repeatCount="indefinite"/>
    </circle>
    <g>
      <animateTransform attributeName="transform" type="rotate" from="0 {orb_cx} {orb_cy}" to="360 {orb_cx} {orb_cy}" dur="26s" repeatCount="indefinite"/>
      <circle cx="{orb_cx}" cy="{orb_cy}" r="100" fill="none" stroke="{t['accent']}" stroke-width="1" stroke-dasharray="2 9" opacity="0.6"/>
      <circle cx="{orb_cx + 100}" cy="{orb_cy}" r="3.4" fill="{t['accent']}"/>
    </g>
    <g>
      <animateTransform attributeName="transform" type="rotate" from="360 {orb_cx} {orb_cy}" to="0 {orb_cx} {orb_cy}" dur="38s" repeatCount="indefinite"/>
      <circle cx="{orb_cx}" cy="{orb_cy}" r="88" fill="none" stroke="{t['accent']}" stroke-width="1.1" stroke-dasharray="46 16 6 16" opacity="0.38"/>
    </g>
    <circle cx="{orb_cx}" cy="{orb_cy}" r="72" fill="url(#{p}-orb-body)"/>
    <g clip-path="url(#{p}-orb-clip)">
      <path d="{liquid_a[0]}" fill="url(#{p}-liquid)">
        <animate attributeName="d" values="{liquid_a_vals}" dur="11s" repeatCount="indefinite"/>
      </path>
      <path d="{blob_path(orb_cx - 8, orb_cy + 34, 30, 201, 0.26, 8)}" fill="url(#{p}-liquid2)">
        <animate attributeName="d" values="{liquid_b_vals}" dur="8s" repeatCount="indefinite"/>
      </path>
    </g>
    <circle cx="{orb_cx}" cy="{orb_cy}" r="72" fill="none" stroke="url(#{p}-orb-rim)" stroke-width="1.5"/>
    <ellipse cx="{orb_cx - 27}" cy="{orb_cy - 31}" rx="27" ry="15" fill="url(#{p}-orb-spec)" transform="rotate(-30 {orb_cx - 27} {orb_cy - 31})"/>
  </g>

  <!-- outer frame -->
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="22" fill="none" stroke="{t['stroke_hi']}" stroke-opacity="{t['stroke_lo_op'] * 2.4:.2f}" stroke-width="1"/>
</svg>
"""


def render_telemetry(mode: str, data: dict) -> str:
    t = THEMES[mode]
    p = "tm"
    W, H = 880, 340
    panel = (20.0, 20.0, 840.0, 300.0, 26.0)

    cell, pitch = 12, 15
    cols = 52
    grid_w = cols * pitch - (pitch - cell)
    x0 = round(panel[0] + (panel[2] - grid_w) / 2, 1)
    y0 = 88.0
    grid_h = 7 * pitch - (pitch - cell)

    weeks: list[list[int]] = data["weeks"]
    maxc = max([c for wk in weeks for c in wk] + [1])

    def level(c: int) -> int:
        if c <= 0:
            return 0
        q = c / maxc
        if q <= 0.25:
            return 1
        if q <= 0.5:
            return 2
        if q <= 0.75:
            return 3
        return 4

    cells = []
    twinkle_targets: list[tuple[float, float]] = []
    active_seen = 0
    for ci, wk in enumerate(weeks):
        for ri, c in enumerate(wk):
            if ri >= 7:
                continue
            lv = level(c)
            x = x0 + ci * pitch
            y = y0 + ri * pitch
            fill = t["cell0"] if lv == 0 else t["cells"][lv - 1]
            op = f' opacity="{t["cell0_op"]}"' if lv == 0 else ""
            cells.append(
                f'    <rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="3.4" fill="{fill}"{op}/>'
            )
            if lv > 0:
                active_seen += 1
                if active_seen % 23 == 0:
                    twinkle_targets.append((x, y))

    twinkles = "\n".join(
        f'    <rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="3.4" fill="{t["accent"]}">'
        f'<animate attributeName="opacity" values="0;0.85;0" dur="2.8s" begin="{i * 0.37:.2f}s" repeatCount="indefinite"/></rect>'
        for i, (x, y) in enumerate(twinkle_targets)
    )

    month_labels = []
    last_col = -99
    prev_month = None
    for ci, label in enumerate(data["week_months"]):
        if ci == 0 or label != prev_month:
            if ci - last_col >= 3:
                month_labels.append(
                    f'    <text x="{x0 + ci * pitch:.1f}" y="{y0 - 8:.1f}" class="mono" font-size="9.4" fill="{t["text_lo"]}">{esc(label)}</text>'
                )
                last_col = ci
        prev_month = label

    legend_x = 829.0
    legend_cells = []
    for k in range(5):
        lx = legend_x - 26 - 8 - (5 * 13 - 3) + k * 13
        fill = t["cell0"] if k == 0 else t["cells"][k - 1]
        op = f' opacity="{t["cell0_op"]}"' if k == 0 else ""
        legend_cells.append(
            f'    <rect x="{lx:.1f}" y="196" width="10" height="10" rx="2.6" fill="{fill}"{op}/>'
        )

    kpis = [
        ("TOTAL · 1Y", f"{data['total']}", f"{data['restricted']} private" if data["restricted"] else "contributions"),
        ("ACTIVE DAYS", f"{data['active_days']}", "of 365"),
        ("CURRENT STREAK", f"{data['current_streak']}d", f"best {data['longest_streak']}d"),
        ("PEAK DAY", f"{data['peak_count']}", f"{data['peak_date'][5:]}"),
    ]
    tile_w, tile_h, gap = 188.0, 74.0, 12.0
    tile_x0, tile_y = 46.0, 230.0
    tiles = []
    for i, (label, value, sub) in enumerate(kpis):
        x = tile_x0 + i * (tile_w + gap)
        tiles.append(
            f"""  <g>
    <rect x="{x}" y="{tile_y}" width="{tile_w}" height="{tile_h}" rx="14" fill="url(#{p}-tile)"/>
    <rect x="{x + 0.5}" y="{tile_y + 0.5}" width="{tile_w - 1}" height="{tile_h - 1}" rx="14" fill="none" stroke="url(#{p}-stroke)" stroke-width="1"/>
    <rect x="{x + 16}" y="{tile_y + 15}" width="18" height="2.4" rx="1.2" fill="{t['accent']}"/>
    <text x="{x + 16}" y="{tile_y + 33}" class="mono" font-size="9.6" font-weight="600" letter-spacing="1" fill="{t['text_lo']}">{esc(label)}</text>
    <text x="{x + 16}" y="{tile_y + 61}" class="sans" font-size="25" font-weight="700" fill="{t['text_hi']}">{esc(value)}</text>
    <text x="{x + tile_w - 16}" y="{tile_y + 61}" text-anchor="end" class="mono" font-size="9.6" fill="{t['accent']}">{esc(sub)}</text>
  </g>"""
        )

    blobs = "\n".join(
        [
            morphing_blob(150, 96, 120, 51, f"{p}-blob-a", "17s", "0 0; 18 -10; -12 10; 0 0", "23s"),
            morphing_blob(742, 268, 140, 67, f"{p}-blob-b", "19s", "0 0; -20 12; 14 -8; 0 0", "25s"),
            morphing_blob(470, 300, 110, 79, f"{p}-blob-c", "15s", "0 0; 12 8; -16 -6; 0 0", "20s"),
        ]
    )
    drops = "\n".join(
        [
            droplet(56, 58, 9, p, t, 6.2, 0.4),
            droplet(826, 74, 7, p, t, 5.4, 1.9),
            droplet(430, 322, 6, p, t, 6.8, 2.6),
        ]
    )

    return f"""{svg_open(W, H, "52-week commit matrix and activity metrics")}
  <defs>
{bg_defs(p, t)}
{glass_defs(p, t, panel)}
    <linearGradient id="{p}-scan" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{t['accent']}" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="{t['accent']}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="{p}-grid-clip">
      <rect x="{x0 - 3:.1f}" y="{y0 - 3:.1f}" width="{grid_w + 6:.1f}" height="{grid_h + 6:.1f}" rx="6"/>
    </clipPath>
  </defs>
{style_block()}

  <rect width="{W}" height="{H}" rx="22" fill="url(#{p}-bg)"/>
{grid_lines(W, H, 40, t)}
{blobs}
{drops}
{glass_panel(p, t, panel, sheen_dur=11.0)}
{hud_brackets(panel[0], panel[1], panel[2], panel[3], t)}

  <!-- header -->
  <text x="46" y="52" class="mono" font-size="11" font-weight="600" letter-spacing="2" fill="{t['text_hi']}">COMMIT MATRIX · 52W</text>
  <text x="834" y="52" text-anchor="end" class="mono" font-size="9.8" letter-spacing="0.6" fill="{t['text_lo']}">SYNC {esc(data['sync_label'])}</text>
  <line x1="46" y1="62" x2="834" y2="62" stroke="{t['stroke_hi']}" stroke-opacity="{t['stroke_lo_op'] * 2.2:.2f}" stroke-width="1"/>

  <!-- month labels -->
{chr(10).join(month_labels)}

  <!-- heatmap -->
  <g>
{chr(10).join(cells)}
  </g>
  <g clip-path="url(#{p}-grid-clip)">
    <rect x="{x0 - 90:.1f}" y="{y0 - 3:.1f}" width="90" height="{grid_h + 6:.1f}" fill="url(#{p}-scan)">
      <animateTransform attributeName="transform" type="translate" from="0 0" to="{grid_w + 180:.0f} 0" dur="7.5s" repeatCount="indefinite"/>
    </rect>
  </g>
  <g>
{twinkles}
  </g>

  <!-- legend -->
  <text x="{legend_x}" y="204.5" text-anchor="end" class="mono" font-size="9.2" letter-spacing="0.8" fill="{t['text_lo']}">MORE</text>
{chr(10).join(legend_cells)}
  <text x="{legend_x - 26 - 8 - (5 * 13 - 3) - 8:.1f}" y="204.5" text-anchor="end" class="mono" font-size="9.2" letter-spacing="0.8" fill="{t['text_lo']}">LESS</text>
  <line x1="46" y1="218" x2="834" y2="218" stroke="{t['stroke_hi']}" stroke-opacity="{t['stroke_lo_op'] * 2.2:.2f}" stroke-width="1"/>

  <!-- KPI tiles -->
{chr(10).join(tiles)}

  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="22" fill="none" stroke="{t['stroke_hi']}" stroke-opacity="{t['stroke_lo_op'] * 2.4:.2f}" stroke-width="1"/>
</svg>
"""


def smooth_line(points: list[tuple[float, float]]) -> str:
    if not points:
        return ""
    parts = [f"M{points[0][0]:.1f},{points[0][1]:.1f}"]
    for i in range(len(points) - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        cx = (x0 + x1) / 2
        parts.append(f"C{cx:.1f},{y0:.1f} {cx:.1f},{y1:.1f} {x1:.1f},{y1:.1f}")
    return " ".join(parts)


def render_pulse(mode: str, data: dict) -> str:
    t = THEMES[mode]
    p = "pl"
    W, H = 880, 250
    panel = (20.0, 20.0, 840.0, 210.0, 26.0)

    counts: list[int] = data["weekly_counts"]
    n = len(counts)
    max_val = max(counts + [1])
    cx0, cx1 = 46.0, 834.0
    base_y, top_pad = 160.0, 24.0
    usable = (base_y - 78.0) - top_pad
    step = (cx1 - cx0) / max(n - 1, 1)

    pts = [(cx0 + i * step, base_y - (c / max_val) * usable) for i, c in enumerate(counts)]
    line_d = smooth_line(pts)
    area_d = f"{line_d} L{pts[-1][0]:.1f},{base_y:.1f} L{pts[0][0]:.1f},{base_y:.1f} Z"
    peak_i = max(range(n), key=lambda i: counts[i])
    peak_x, peak_y = pts[peak_i]
    peak_label_x = min(max(peak_x, cx0 + 34), cx1 - 34)

    ticks = []
    for idx, anchor in zip([0, n // 3, (2 * n) // 3, n - 1], ["start", "middle", "middle", "end"]):
        ticks.append(
            f'    <text x="{cx0 + idx * step:.1f}" y="{base_y + 15:.1f}" text-anchor="{anchor}" class="mono" font-size="9.4" fill="{t["text_lo"]}">{esc(data["pulse_labels"][idx] if idx < len(data["pulse_labels"]) else "")}</text>'
        )

    chips_data = [
        ("THIS WEEK", f"{data['this_week']}"),
        ("THIS MONTH", f"{data['this_month']}"),
        ("AVG / ACTIVE DAY", f"{data['avg_per_active']:.1f}"),
        ("LONGEST STREAK", f"{data['longest_streak']}d"),
    ]
    chip_w, chip_h, gap = 188.0, 24.0, 12.0
    chip_x0, chip_y = 46.0, 192.0
    chips = []
    for i, (label, value) in enumerate(chips_data):
        x = chip_x0 + i * (chip_w + gap)
        chips.append(
            f"""  <g>
    <rect x="{x}" y="{chip_y}" width="{chip_w}" height="{chip_h}" rx="12" fill="url(#{p}-tile)"/>
    <rect x="{x + 0.5}" y="{chip_y + 0.5}" width="{chip_w - 1}" height="{chip_h - 1}" rx="12" fill="none" stroke="url(#{p}-stroke)" stroke-width="1"/>
    <text x="{x + 14}" y="{chip_y + 15.5}" class="mono" font-size="9.2" letter-spacing="0.8" fill="{t['text_lo']}">{esc(label)}</text>
    <text x="{x + chip_w - 14}" y="{chip_y + 16}" text-anchor="end" class="mono" font-size="11.5" font-weight="700" fill="{t['accent']}">{esc(value)}</text>
  </g>"""
        )

    blobs = "\n".join(
        [
            morphing_blob(180, 200, 130, 91, f"{p}-blob-b", "18s", "0 0; 16 -12; -14 8; 0 0", "24s"),
            morphing_blob(700, 70, 120, 97, f"{p}-blob-a", "16s", "0 0; -18 10; 12 -8; 0 0", "21s"),
            morphing_blob(460, 230, 100, 99, f"{p}-blob-c", "13s", "0 0; 10 8; -14 -6; 0 0", "18s"),
        ]
    )
    drops = "\n".join(
        [
            droplet(840, 40, 8, p, t, 5.6, 0.3),
            droplet(40, 226, 6, p, t, 6.4, 1.6),
        ]
    )

    return f"""{svg_open(W, H, "14-week commit pulse waveform")}
  <defs>
{bg_defs(p, t)}
{glass_defs(p, t, panel)}
    <linearGradient id="{p}-area" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="{t['accent']}" stop-opacity="0.0"/>
    </linearGradient>
    <linearGradient id="{p}-curve" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent2']}" stop-opacity="0.55"/>
      <stop offset="70%" stop-color="{t['accent']}"/>
      <stop offset="100%" stop-color="{t['text_hi']}"/>
    </linearGradient>
    <radialGradient id="{p}-dot-glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="{t['accent']}" stop-opacity="0"/>
    </radialGradient>
  </defs>
{style_block()}

  <rect width="{W}" height="{H}" rx="22" fill="url(#{p}-bg)"/>
{grid_lines(W, H, 40, t)}
{blobs}
{drops}
{glass_panel(p, t, panel, sheen_dur=10.0)}
{hud_brackets(panel[0], panel[1], panel[2], panel[3], t)}

  <!-- header -->
  <text x="46" y="52" class="mono" font-size="11" font-weight="600" letter-spacing="2" fill="{t['text_hi']}">PULSE · LAST {n} WEEKS</text>
  <text x="834" y="52" text-anchor="end" class="mono" font-size="9.8" letter-spacing="0.6" fill="{t['accent']}">PEAK {counts[peak_i]}/WK</text>
  <line x1="46" y1="62" x2="834" y2="62" stroke="{t['stroke_hi']}" stroke-opacity="{t['stroke_lo_op'] * 2.2:.2f}" stroke-width="1"/>

  <!-- guides -->
  <g stroke="{t['grid']}" stroke-width="0.9" stroke-dasharray="3 5" opacity="{t['grid_op'] * 2.2:.2f}">
    <line x1="{cx0}" y1="{base_y - usable:.1f}" x2="{cx1}" y2="{base_y - usable:.1f}"/>
    <line x1="{cx0}" y1="{base_y - usable / 2:.1f}" x2="{cx1}" y2="{base_y - usable / 2:.1f}"/>
  </g>
  <line x1="{cx0}" y1="{base_y}" x2="{cx1}" y2="{base_y}" stroke="{t['stroke_hi']}" stroke-opacity="{t['stroke_lo_op'] * 2.2:.2f}" stroke-width="1"/>

  <!-- ghost track (always visible, even before the draw-in animation) -->
  <path d="{line_d}" fill="none" stroke="{t['text_lo']}" stroke-width="1.2" stroke-dasharray="3 5" opacity="0.5"/>

  <!-- area + animated curve -->
  <path d="{area_d}" fill="url(#{p}-area)" opacity="0">
    <animate attributeName="opacity" from="0" to="1" dur="1.6s" begin="0.9s" fill="freeze"/>
  </path>
  <path d="{line_d}" fill="none" stroke="url(#{p}-curve)" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"
        pathLength="1" stroke-dasharray="1" stroke-dashoffset="1">
    <animate attributeName="stroke-dashoffset" from="1" to="0" dur="2.2s" begin="0.3s" fill="freeze"/>
  </path>

  <!-- peak marker -->
  <g>
    <circle cx="{peak_x:.1f}" cy="{peak_y:.1f}" r="7" fill="{t['accent']}" opacity="0.2"/>
    <circle cx="{peak_x:.1f}" cy="{peak_y:.1f}" r="3.4" fill="{t['accent']}" stroke="{t['bg1']}" stroke-width="1.4"/>
    <rect x="{peak_label_x - 24:.1f}" y="{peak_y - 22:.1f}" width="48" height="14" rx="4" fill="url(#{p}-tile)" stroke="{t['stroke_hi']}" stroke-opacity="{t['stroke_lo_op'] * 3:.2f}" stroke-width="0.7"/>
    <text x="{peak_label_x:.1f}" y="{peak_y - 12:.1f}" text-anchor="middle" class="mono" font-size="8.8" font-weight="700" fill="{t['accent']}">{counts[peak_i]}/wk</text>
  </g>

  <!-- travelling scanner -->
  <g opacity="0">
    <animate attributeName="opacity" from="0" to="1" dur="0.4s" begin="2.6s" fill="freeze"/>
    <animateMotion dur="7s" begin="2.6s" repeatCount="indefinite" path="{line_d}"/>
    <circle r="12" fill="url(#{p}-dot-glow)"/>
    <circle r="3.8" fill="{t['text_hi']}" stroke="{t['accent']}" stroke-width="1.4"/>
  </g>

  <!-- x-axis month ticks -->
{chr(10).join(ticks)}

  <!-- stat chips -->
{chr(10).join(chips)}

  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="22" fill="none" stroke="{t['stroke_hi']}" stroke-opacity="{t['stroke_lo_op'] * 2.4:.2f}" stroke-width="1"/>
</svg>
"""


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #
def level_of(c: int, maxc: int) -> int:
    if c <= 0:
        return 0
    q = c / maxc
    return 1 if q <= 0.25 else 2 if q <= 0.5 else 3 if q <= 0.75 else 4


def build_dataset(raw_weeks: list[list[tuple[int, int]]], restricted: int, sync_label: str) -> dict:
    """raw_weeks: list of weeks, each a list of (weekday, count) pairs."""
    counts_by_date: dict[str, int] = {}
    for wk in raw_weeks:
        for date, c in wk:
            counts_by_date[date] = c

    weeks_matrix: list[list[int]] = []
    week_months: list[str] = []
    for wk in raw_weeks:
        row = [0] * 7
        for date, c in wk:
            wd = dt.date.fromisoformat(date).weekday()  # Mon=0
            row[(wd + 1) % 7] = c  # GitHub rows start on Sunday
        weeks_matrix.append(row)
        week_months.append(MONTHS[dt.date.fromisoformat(wk[0][0]).month - 1])

    # normalise to exactly 52 columns (pad on the left, keep today on the right)
    while len(weeks_matrix) < 52:
        weeks_matrix.insert(0, [0] * 7)
        week_months.insert(0, "")
    weeks_matrix = weeks_matrix[-52:]
    week_months = week_months[-52:]

    visible_total = sum(counts_by_date.values())
    total = visible_total + restricted
    active_days = sum(1 for c in counts_by_date.values() if c > 0)

    dates_sorted = sorted(counts_by_date)
    today = dates_sorted[-1] if dates_sorted else dt.date.today().isoformat()

    longest = cur = 0
    prev: dt.date | None = None
    for key in dates_sorted:
        d = dt.date.fromisoformat(key)
        if counts_by_date[key] > 0:
            cur = cur + 1 if prev is not None and (d - prev).days == 1 else 1
            longest = max(longest, cur)
            prev = d
        else:
            cur = 0
            prev = None

    d = dt.date.fromisoformat(today)
    if counts_by_date.get(today, 0) == 0:
        d -= dt.timedelta(days=1)
    current_streak = 0
    while counts_by_date.get(d.isoformat(), 0) > 0:
        current_streak += 1
        d -= dt.timedelta(days=1)

    peak_date, peak_count = max(counts_by_date.items(), key=lambda kv: kv[1], default=(today, 0))

    weekly_counts = [sum(row) for row in weeks_matrix[-14:]]
    pulse_labels = week_months[-14:]
    this_week = sum(weeks_matrix[-1])
    this_month = sum(c for k, c in counts_by_date.items() if k[:7] == today[:7])
    avg = total / active_days if active_days else 0.0

    return {
        "weeks": weeks_matrix,
        "week_months": week_months,
        "total": total,
        "restricted": restricted,
        "active_days": active_days,
        "current_streak": current_streak,
        "longest_streak": longest,
        "peak_date": peak_date,
        "peak_count": peak_count,
        "weekly_counts": weekly_counts,
        "pulse_labels": pulse_labels,
        "this_week": this_week,
        "this_month": this_month,
        "avg_per_active": avg,
        "sync_label": sync_label,
    }


def fetch_live(token: str, login: str) -> dict:
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          restrictedContributionsCount
          contributionCalendar {
            totalContributions
            weeks {
              firstDay
              contributionDays { date contributionCount weekday }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": login}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/vnd.github+json",
            "User-Agent": "liquid-glass-profile-generator",
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    if "errors" in raw:
        raise RuntimeError(f"GraphQL error: {raw['errors']}")

    cc = raw["data"]["user"]["contributionsCollection"]
    cal = cc["contributionCalendar"]
    raw_weeks = [
        [(d["date"], int(d["contributionCount"])) for d in w["contributionDays"]]
        for w in cal["weeks"]
    ]
    now = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)
    sync_label = f"{now:%Y-%m-%d %H:%M} UTC+8"
    return build_dataset(raw_weeks, int(cc.get("restrictedContributionsCount") or 0), sync_label)


def sample_dataset() -> dict:
    """Deterministic synthetic data for local design previews (no network)."""
    rnd = random.Random(48)
    today = dt.date.today()
    start = today - dt.timedelta(days=364)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)  # align to Sunday
    raw_weeks: list[list[tuple[str, int]]] = []
    day = start
    while day <= today:
        wk = []
        for _ in range(7):
            if day > today:
                break
            burst = 1.0 + 2.6 * math.exp(-((day - (today - dt.timedelta(days=40))).days / 22) ** 2)
            c = 0 if rnd.random() < 0.62 else int(rnd.random() ** 2 * 9 * burst)
            wk.append((day.isoformat(), c))
            day += dt.timedelta(days=1)
        raw_weeks.append(wk)
    now = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)
    return build_dataset(raw_weeks, 0, f"{now:%Y-%m-%d %H:%M} UTC+8")


def generate_all(data: dict) -> list[str]:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    written = []
    for mode in ("dark", "light"):
        outputs = {
            f"hero-{mode}.svg": render_hero(mode),
            f"telemetry-{mode}.svg": render_telemetry(mode, data),
            f"pulse-{mode}.svg": render_pulse(mode, data),
        }
        for filename, content in outputs.items():
            (ASSETS_DIR / filename).write_text(content, encoding="utf-8", newline="\n")
            written.append(filename)
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate liquid-glass profile SVG assets.")
    parser.add_argument("--live", action="store_true", help="Fetch the real contribution calendar.")
    parser.add_argument("--sample", action="store_true", help="Use synthetic data (design preview).")
    parser.add_argument("--login", default=os.environ.get("GITHUB_REPOSITORY_OWNER") or USERNAME)
    args = parser.parse_args()

    if args.live:
        token = (os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN") or "").strip()
        if not token:
            print("ERROR: no token found (set PROFILE_TOKEN or GITHUB_TOKEN).", file=sys.stderr)
            sys.exit(1)
        try:
            data = fetch_live(token, args.login)
        except (urllib.error.URLError, RuntimeError, KeyError, ValueError) as exc:
            print(f"ERROR: live fetch failed: {exc}", file=sys.stderr)
            sys.exit(1)  # keep existing assets untouched
    else:
        data = sample_dataset()

    written = generate_all(data)
    print(
        f"Generated {len(written)} SVG assets in {ASSETS_DIR} | "
        f"total={data['total']} active_days={data['active_days']} "
        f"streak={data['current_streak']}/{data['longest_streak']} "
        f"peak={data['peak_count']} sync={data['sync_label']}"
    )


if __name__ == "__main__":
    main()
