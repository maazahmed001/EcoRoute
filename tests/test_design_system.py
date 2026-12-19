"""Automated Design System, WCAG 2.2 AA, Modern Web Guidance & Zero-Lab-Mention Guardrails.

Audits the new Scandinavian Studio Light React + Tailwind CSS frontend (`web/src/`):
1. WCAG 2.2 AA Contrast Matrix: parses CSS custom properties from `web/src/index.css`
   and asserts every text color pair >= 4.5:1 and non-text UI boundaries/charts >= 3.0:1.
2. Zero Mobile Width Blowouts: scans `web/src/index.css` for unconditional widths > 380px.
3. Modern Web Guidance structural invariants: `@layer`, `@container`, `prefers-reduced-motion`,
   `forced-colors`, `overflow-x: clip`, `:focus-visible`, and zero `backdrop-filter` trapping.
4. Zero Lab Mentions: verifies no user-facing frontend code or HTML mentions "Lab X",
   "Labs X", or course code "GSL-321".
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = PROJECT_ROOT / "web"
CSS_PATH = WEB_DIR / "src" / "index.css"

CHART_SERIES_HEX = ["#18181B", "#D97706", "#15803D", "#1D4ED8", "#71717A", "#B91C1C"]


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
    """Every text token pair must achieve >= 4.5:1; UI boundaries & chart series >= 3.0:1."""
    css = CSS_PATH.read_text(encoding="utf-8")
    tokens = _extract_css_tokens(css)
    assert len(tokens) >= 14

    text_pairs_aa = [
        ("text", "bg"),
        ("text", "surface"),
        ("text", "surface-sunken"),
        ("text-secondary", "bg"),
        ("text-secondary", "surface"),
        ("text-muted", "bg"),
        ("text-muted", "surface"),
        ("text-muted", "surface-sunken"),
        ("accent-amber", "bg"),
        ("accent-amber", "surface"),
        ("accent-amber", "accent-amber-subtle"),
        ("accent-green", "bg"),
        ("accent-green", "surface"),
        ("accent-green", "accent-green-subtle"),
        ("accent-blue", "bg"),
        ("accent-blue", "accent-blue-subtle"),
        ("danger", "bg"),
        ("danger", "danger-subtle"),
        ("surface", "text"),  # White text on solid #09090B controls
    ]
    for fg_key, bg_key in text_pairs_aa:
        ratio = contrast_ratio(tokens[fg_key], tokens[bg_key])
        assert ratio >= 4.5, f"WCAG AA text contrast failed for {fg_key} on {bg_key}: {ratio:.2f}:1 < 4.5:1"

    assert contrast_ratio(tokens["border-strong"], tokens["bg"]) >= 3.0
    assert contrast_ratio(tokens["border-strong"], tokens["surface"]) >= 3.0

    for color in CHART_SERIES_HEX:
        ratio = contrast_ratio(color, tokens["surface"])
        assert ratio >= 3.0, f"Chart series color {color} contrast too low on white: {ratio:.2f}:1"


def test_design_system_zero_unconditional_mobile_width_blowouts():
    """Forbid unconditional width/min-width/inline-size > 380px in global stylesheet."""
    css = CSS_PATH.read_text(encoding="utf-8")
    clean = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    # Strip @media / @container query conditions (they are viewport/container predicates, not CSS properties)
    clean = re.sub(r"@(?:media|container)[^{]+\{", "{", clean)

    for match in re.finditer(
        r"(?<![a-z-])(width|min-width|inline-size|min-inline-size|flex-basis)\s*:\s*([0-9.]+)(px|rem)",
        clean,
    ):
        prop, val_s, unit = match.group(1), match.group(2), match.group(3)
        px_val = float(val_s) * (16.0 if unit == "rem" else 1.0)
        assert px_val <= 380.0, (
            f"Potential mobile overflow: unconditional `{prop}: {val_s}{unit}` ({px_val:.0f}px > 380px)"
        )


def test_design_system_modern_web_guidance_invariants():
    """Verify Modern Web Guidance CSS architectural primitives are present."""
    css = CSS_PATH.read_text(encoding="utf-8")
    assert "@layer base" in css
    assert "@layer components" in css
    assert "@container app" in css
    assert "prefers-reduced-motion" in css
    assert "forced-colors" in css
    assert "overflow-x: clip" in css
    assert ":focus-visible" in css
    assert "backdrop-filter" not in css


def test_frontend_has_zero_lab_mentions():
    """Ensure every mention of course labs or course codes is removed from all frontend files."""
    pattern = re.compile(r"\b(?:labs?\s*\d+|gsl-?321)\b", re.IGNORECASE)
    files = list((WEB_DIR / "src").rglob("*.ts")) + list((WEB_DIR / "src").rglob("*.tsx")) + [WEB_DIR / "index.html"]
    assert len(files) >= 10

    offenders = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        if pattern.search(text):
            offenders.append(str(path.relative_to(PROJECT_ROOT)))
    assert not offenders, f"Found forbidden lab/course mentions in frontend files: {offenders}"
