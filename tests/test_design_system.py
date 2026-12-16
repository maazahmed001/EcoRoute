"""Automated Design System & Anti-Slop UI Craft Guardrail Tests.

Enforces the two automated quality gates from LMS Phase 1's Anti-Slop UI Craft skill
and Modern Web Guidance:
1. WCAG 2.2 AA Contrast Matrix: mathematically parses hex color tokens from ui/styles.css
   and ui/design_system.py and asserts every text pair >= 4.5:1 and UI border/chart pair >= 3.0:1.
2. Zero Mobile Width Blowouts (#45 Rule): scans ui/styles.css and fails if any unconditional
   `width`, `min-width`, `inline-size`, or `min-inline-size` outside `@media` exceeds 380px.
3. Modern Web Guidance structural guarantees: `@layer`, `@container`, `prefers-reduced-motion`,
   `forced-colors`, `overflow-x: clip`, and zero `backdrop-filter` trapping on sticky header.
"""

from __future__ import annotations

import re
from typing import Dict, Tuple

import pytest

from ui.design_system import DESIGN_TOKENS, PLOTLY_COLORWAY, load_stylesheet_css


def _hex_to_rgb(hex_color: str) -> Tuple[float, float, float]:
    h = hex_color.strip().lstrip("#")
    assert len(h) == 6, f"Expected 6-digit hex color, got {hex_color}"
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def _relative_luminance(hex_color: str) -> float:
    def _linearize(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (_linearize(ch) for ch in _hex_to_rgb(hex_color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = _relative_luminance(fg_hex)
    l2 = _relative_luminance(bg_hex)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def _extract_css_tokens(css: str) -> Dict[str, str]:
    return {
        m.group(1): m.group(2).upper()
        for m in re.finditer(r"--er-([a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{6})\b", css)
    }


def test_design_system_wcag_2_2_aa_contrast_matrix():
    """Every declared text color pair must achieve >= 4.5:1; UI boundaries/charts >= 3.0:1."""
    css = load_stylesheet_css()
    css_tokens = _extract_css_tokens(css)
    assert len(css_tokens) >= 18

    # Ensure CSS and Python token registry stay in 100% sync
    for py_key, py_hex in DESIGN_TOKENS.items():
        css_key = py_key.replace("_", "-")
        assert css_key in css_tokens, f"Missing --er-{css_key} in ui/styles.css"
        assert css_tokens[css_key] == py_hex.upper(), f"Token mismatch for {css_key}"

    text_pairs_aa = [
        ("text", "bg"),
        ("text", "surface"),
        ("text", "surface_sunken"),
        ("text_muted", "bg"),
        ("text_muted", "surface"),
        ("primary", "bg"),
        ("primary", "surface"),
        ("primary", "primary_subtle"),
        ("volt", "bg"),
        ("volt", "volt_subtle"),
        ("cobalt", "bg"),
        ("cobalt", "cobalt_subtle"),
        ("danger", "bg"),
        ("danger", "danger_subtle"),
        ("bg", "primary"),          # White text on primary button
        ("bg", "primary_hover"),    # White text on primary button hover
        ("rail_text", "rail_bg"),
        ("rail_text", "rail_surface"),
        ("rail_muted", "rail_bg"),
        ("rail_accent", "rail_bg"),
        ("rail_accent", "rail_surface"),
    ]
    for fg_key, bg_key in text_pairs_aa:
        ratio = contrast_ratio(DESIGN_TOKENS[fg_key], DESIGN_TOKENS[bg_key])
        assert ratio >= 4.5, f"WCAG AA text contrast failed for {fg_key} on {bg_key}: {ratio:.2f}:1 < 4.5:1"

    # Non-text UI boundaries (WCAG 1.4.11 >= 3.0:1)
    assert contrast_ratio(DESIGN_TOKENS["border_strong"], DESIGN_TOKENS["bg"]) >= 3.0
    assert contrast_ratio(DESIGN_TOKENS["border_strong"], DESIGN_TOKENS["surface"]) >= 3.0

    # Every Plotly chart series color must be clearly legible against white canvas (>= 3.5:1)
    for color in PLOTLY_COLORWAY:
        ratio = contrast_ratio(color, DESIGN_TOKENS["bg"])
        assert ratio >= 3.5, f"Plotly series color {color} contrast too low on white: {ratio:.2f}:1"


def test_design_system_zero_unconditional_mobile_width_blowouts():
    """Anti-Slop #45 Guard: forbid unconditional width/min-width/inline-size > 380px outside @media."""
    css = load_stylesheet_css()
    # Strip CSS comments
    clean = re.sub(r"/\*.*?\*/", "", css, flags=re.S)

    # Check every width/min-width/inline-size/min-inline-size/flex-basis declaration with px/rem values
    for match in re.finditer(
        r"(?<![a-z-])(width|min-width|inline-size|min-inline-size|flex-basis)\s*:\s*([0-9.]+)(px|rem)",
        clean,
    ):
        prop, val_s, unit = match.group(1), match.group(2), match.group(3)
        px_val = float(val_s) * (16.0 if unit == "rem" else 1.0)
        assert px_val <= 380.0, (
            f"Potential mobile overflow: unconditional `{prop}: {val_s}{unit}` ({px_val:.0f}px > 380px) in ui/styles.css"
        )


def test_design_system_modern_web_guidance_invariants():
    """Verify Modern Web Guidance architectural features are present in ui/styles.css."""
    css = load_stylesheet_css()
    assert "@layer tokens, base, layout, components, overrides;" in css
    assert "@container kpi-strip" in css
    assert "overflow-x: clip;" in css
    assert "overflow-x: hidden" not in css
    assert "@media (prefers-reduced-motion: no-preference)" in css
    assert "@media (forced-colors: active)" in css
    assert "backdrop-filter: none;" in css
    assert "font-variant-numeric: tabular-nums;" in css
    assert ":focus-visible" in css
