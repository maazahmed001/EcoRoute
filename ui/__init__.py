"""Streamlit UI views & design system package for EcoRoute."""

from ui.design_system import (
    DESIGN_TOKENS,
    PLOTLY_COLORWAY,
    apply_ecoroute_figure_theme,
    inject_design_system,
    load_stylesheet_css,
    render_chart_caption,
    render_chip_row,
    render_kpi_strip,
    render_page_header,
    render_section_heading,
    render_semantic_matrix_table,
    render_sidebar_brand,
    render_status_banner,
)
from ui.page_errors_history import build_errors_calculus_context, render_errors_history_page
from ui.page_integration import build_integration_context, render_integration_page
from ui.page_interp_diff import (
    build_interp_diff_context,
    format_difference_table_df,
    render_interp_diff_page,
)
from ui.page_lu_pack import build_lu_pack_context, render_lu_pack_page
from ui.page_ode_roots import build_ode_roots_context, render_ode_roots_page
from ui.page_optimizer import render_optimizer_page
from ui.page_overview import render_overview_page
from ui.sidebar import NAV_PAGES, render_sidebar

__all__ = [
    "DESIGN_TOKENS",
    "PLOTLY_COLORWAY",
    "NAV_PAGES",
    "load_stylesheet_css",
    "inject_design_system",
    "apply_ecoroute_figure_theme",
    "render_sidebar_brand",
    "render_page_header",
    "render_section_heading",
    "render_kpi_strip",
    "render_status_banner",
    "render_chip_row",
    "render_chart_caption",
    "render_semantic_matrix_table",
    "render_sidebar",
    "render_overview_page",
    "format_difference_table_df",
    "build_interp_diff_context",
    "render_interp_diff_page",
    "build_integration_context",
    "render_integration_page",
    "build_ode_roots_context",
    "render_ode_roots_page",
    "render_optimizer_page",
    "build_lu_pack_context",
    "render_lu_pack_page",
    "build_errors_calculus_context",
    "render_errors_history_page",
]
