"""EcoRoute Unique Design System — "Volt Paper & Graphite Telemetry".

Centralizes:
- Semantic WCAG 2.2 AA verified color tokens (shared between CSS & Plotly charts)
- Reusable Anti-Slop HTML/Streamlit primitives (page headers, symmetrical KPI strips,
  non-color-only diagnostic banners, semantic matrix tables, accessible chart captions)
- Unified Plotly theme helper (`apply_ecoroute_figure_theme`) ensuring every chart across
  all 7 dashboard pages speaks the exact same precision instrumentation visual language.
"""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

STYLES_CSS_PATH = Path(__file__).resolve().parent / "styles.css"

# ======================================================================
# Authoritative Semantic Token Registry (Verified by tests/test_design_system.py)
# ======================================================================

DESIGN_TOKENS: Dict[str, str] = {
    "bg": "#FFFFFF",
    "surface": "#F3F7F5",
    "surface_sunken": "#E6EFEA",
    "border_row": "#D8E4DF",
    "border": "#C1D3CC",
    "border_strong": "#4F6860",
    "text": "#101E1A",
    "text_muted": "#3F5750",
    "primary": "#0B6B50",
    "primary_hover": "#08543F",
    "primary_subtle": "#E4F4EE",
    "volt": "#B54708",
    "volt_subtle": "#FDF0E6",
    "cobalt": "#1D4ED8",
    "cobalt_subtle": "#E8F0FE",
    "danger": "#B42318",
    "danger_subtle": "#FDECEC",
    "rail_bg": "#0F231F",
    "rail_surface": "#17332D",
    "rail_border": "#2B4E46",
    "rail_text": "#F2F8F6",
    "rail_muted": "#B6CEC7",
    "rail_accent": "#5EEAD4",
}

# Accessible high-contrast Plotly colorway (all >= 3.5:1 against #FFFFFF)
PLOTLY_COLORWAY: List[str] = [
    DESIGN_TOKENS["primary"],  # Regenerative Pine
    DESIGN_TOKENS["volt"],     # High-Voltage Copper
    DESIGN_TOKENS["cobalt"],   # Oscilloscope Cobalt
    DESIGN_TOKENS["danger"],   # Fault Crimson
    "#0F766E",                 # Deep Teal
    "#4338CA",                 # Instrument Indigo
    "#334155",                 # Graphite Steel
]

_TONE_ICONS: Dict[str, str] = {
    "success": "✓",
    "warning": "!",
    "danger": "×",
    "info": "i",
}


def load_stylesheet_css() -> str:
    """Return the full EcoRoute stylesheet CSS string."""
    return STYLES_CSS_PATH.read_text(encoding="utf-8")


def inject_design_system() -> None:
    """Inject the EcoRoute Volt Paper & Graphite Telemetry stylesheet into Streamlit."""
    import streamlit as st

    css = load_stylesheet_css()
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def render_sidebar_brand() -> None:
    """Render the custom EcoRoute SVG monogram and instrumentation lockup in the sidebar."""
    import streamlit as st

    st.sidebar.markdown(
        """
        <div class="er-brand">
          <div class="er-brand-mark" aria-hidden="true">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="M4 17.5C6.8 11.2 10.6 7.5 19.5 6.5" stroke="#5EEAD4" stroke-width="2.2" stroke-linecap="round"/>
              <path d="M13.5 3.5L9.2 12.2H14.2L10.5 20.5" stroke="#FFFFFF" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </div>
          <div>
            <div class="er-brand-title">EcoRoute</div>
            <div class="er-brand-sub">EV Telemetry &amp; GSL-321 Lab</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str, lab_code: str = "") -> None:
    """Render a confident display page header (one <h1> per view, zero eyebrow clutter)."""
    import streamlit as st

    safe_title = html.escape(title)
    safe_sub = html.escape(subtitle)
    code_html = f'<span class="er-lab-code">{html.escape(lab_code)}</span>' if lab_code else ""
    st.markdown(
        f"""
        <header class="er-page-header">
          <div class="er-page-header-row">
            <h1 class="er-page-title">{safe_title}</h1>
            {code_html}
          </div>
          <p class="er-page-meta">{safe_sub}</p>
        </header>
        """,
        unsafe_allow_html=True,
    )


def render_section_heading(title: str) -> None:
    """Render a clean semantic <h2> section heading with whisper hairline divider."""
    import streamlit as st

    st.markdown(
        f'<h2 class="er-section-heading">{html.escape(title)}</h2>',
        unsafe_allow_html=True,
    )


def render_kpi_strip(
    items: Sequence[Dict[str, str]],
) -> None:
    """Render a symmetrical container-query KPI strip with tabular monospace figures.

    Each item dict accepts:
        - ``label`` (str): Metric name
        - ``value`` (str): Formatted numeric value
        - ``sub`` (str, optional): Compact contextual note
        - ``tone`` (str, optional): ``"primary" | "volt" | "cobalt" | "danger" | ""``
    """
    import streamlit as st

    tiles: List[str] = []
    for item in items:
        label = html.escape(str(item.get("label", "")))
        value = html.escape(str(item.get("value", "")))
        sub = str(item.get("sub", "")).strip()
        tone = str(item.get("tone", "")).strip()
        tone_attr = f' data-tone="{html.escape(tone)}"' if tone else ""
        sub_html = f'<div class="er-kpi-sub">{html.escape(sub)}</div>' if sub else ""
        tiles.append(
            f'<div class="er-kpi-tile"{tone_attr}>'
            f'<div class="er-kpi-label">{label}</div>'
            f'<div class="er-kpi-value">{value}</div>'
            f"{sub_html}"
            f"</div>"
        )
    st.markdown(
        f'<div class="er-kpi-wrap"><div class="er-kpi-grid">{"".join(tiles)}</div></div>',
        unsafe_allow_html=True,
    )


def render_status_banner(
    title: str,
    body: str,
    tone: str = "info",
) -> None:
    """Render an accessible diagnostic banner pairing icon + title + text (WCAG 1.4.1)."""
    import streamlit as st

    safe_tone = tone if tone in _TONE_ICONS else "info"
    icon = _TONE_ICONS[safe_tone]
    role = "alert" if safe_tone in {"warning", "danger"} else "status"
    st.markdown(
        f"""
        <div class="er-banner" data-tone="{safe_tone}" role="{role}">
          <span class="er-banner-icon" aria-hidden="true">{icon}</span>
          <div>
            <span class="er-banner-title">{html.escape(title)}:</span>
            <span>{html.escape(body)}</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_chip_row(chips: Sequence[Tuple[str, str]]) -> None:
    """Render compact semantic verification chips: sequence of (text, tone)."""
    import streamlit as st

    parts: List[str] = []
    for text, tone in chips:
        safe_tone = tone if tone in _TONE_ICONS else "info"
        icon = _TONE_ICONS[safe_tone]
        parts.append(
            f'<span class="er-chip" data-tone="{safe_tone}">'
            f'<span aria-hidden="true">{icon}</span>'
            f"<span>{html.escape(text)}</span>"
            f"</span>"
        )
    st.markdown(
        f'<div style="display:flex;flex-wrap:wrap;gap:0.45rem;margin-block:0.4rem 0.9rem;">{"".join(parts)}</div>',
        unsafe_allow_html=True,
    )


def render_chart_caption(caption: str) -> None:
    """Render an accessible plain-text summary caption beneath a Plotly figure."""
    import streamlit as st

    st.markdown(
        f'<p class="er-chart-caption">{html.escape(caption)}</p>',
        unsafe_allow_html=True,
    )


def render_semantic_matrix_table(
    matrix: Sequence[Sequence[float]],
    caption: str,
    row_prefix: str = "R",
    col_prefix: str = "C",
    precision: int = 5,
) -> None:
    """Render an accessible semantic <table> with <caption> and <th scope> for matrices."""
    import streamlit as st

    n_rows = len(matrix)
    n_cols = len(matrix[0]) if n_rows else 0
    header_cells = "".join(
        f'<th scope="col">{html.escape(f"{col_prefix}{j + 1}")}</th>'
        for j in range(n_cols)
    )
    body_rows: List[str] = []
    for i, row in enumerate(matrix):
        vals = "".join(
            f"<td>{float(v):.{precision}f}</td>" for v in row
        )
        body_rows.append(
            f'<tr><th scope="row">{html.escape(f"{row_prefix}{i + 1}")}</th>{vals}</tr>'
        )
    st.markdown(
        f"""
        <div class="er-table-scroll">
          <table class="er-table">
            <caption>{html.escape(caption)}</caption>
            <thead><tr><th scope="col">Index</th>{header_cells}</tr></thead>
            <tbody>{"".join(body_rows)}</tbody>
          </table>
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_ecoroute_figure_theme(
    fig: Any,
    height: int = 390,
    xaxis_title: Optional[str] = None,
    yaxis_title: Optional[str] = None,
    legend_top: bool = True,
) -> Any:
    """Apply EcoRoute's Volt Paper & Graphite Telemetry theme consistently to any Plotly Figure."""
    layout_kwargs: Dict[str, Any] = {
        "template": "plotly_white",
        "colorway": PLOTLY_COLORWAY,
        "paper_bgcolor": DESIGN_TOKENS["bg"],
        "plot_bgcolor": DESIGN_TOKENS["bg"],
        "font": {
            "family": "IBM Plex Sans, system-ui, sans-serif",
            "size": 12,
            "color": DESIGN_TOKENS["text"],
        },
        "height": height,
        "margin": {"l": 56, "r": 22, "t": 44 if legend_top else 24, "b": 48},
        "hovermode": "x unified",
        "hoverlabel": {
            "bgcolor": DESIGN_TOKENS["text"],
            "bordercolor": DESIGN_TOKENS["primary"],
            "font": {
                "family": "IBM Plex Mono, monospace",
                "size": 12,
                "color": "#FFFFFF",
            },
        },
        "xaxis": {
            "showgrid": True,
            "gridcolor": DESIGN_TOKENS["border_row"],
            "gridwidth": 1,
            "zeroline": True,
            "zerolinecolor": DESIGN_TOKENS["border"],
            "linecolor": DESIGN_TOKENS["border"],
            "tickfont": {"family": "IBM Plex Mono, monospace", "size": 11, "color": DESIGN_TOKENS["text_muted"]},
            "title_font": {"size": 12, "color": DESIGN_TOKENS["text"]},
        },
        "yaxis": {
            "showgrid": True,
            "gridcolor": DESIGN_TOKENS["border_row"],
            "gridwidth": 1,
            "zeroline": True,
            "zerolinecolor": DESIGN_TOKENS["border"],
            "linecolor": DESIGN_TOKENS["border"],
            "tickfont": {"family": "IBM Plex Mono, monospace", "size": 11, "color": DESIGN_TOKENS["text_muted"]},
            "title_font": {"size": 12, "color": DESIGN_TOKENS["text"]},
        },
    }
    if legend_top:
        layout_kwargs["legend"] = {
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "left",
            "x": 0.0,
            "bgcolor": "rgba(255,255,255,0.85)",
            "font": {"size": 11, "color": DESIGN_TOKENS["text"]},
        }
    if xaxis_title is not None:
        layout_kwargs["xaxis"]["title"] = xaxis_title
    if yaxis_title is not None:
        layout_kwargs["yaxis"]["title"] = yaxis_title

    fig.update_layout(**layout_kwargs)
    return fig
