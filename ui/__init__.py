"""Streamlit UI views package for EcoRoute."""

from ui.page_errors_history import render_errors_history_page
from ui.page_integration import build_integration_context, render_integration_page
from ui.page_interp_diff import (
    build_interp_diff_context,
    format_difference_table_df,
    render_interp_diff_page,
)
from ui.page_ode_roots import render_ode_roots_page
from ui.page_optimizer import render_optimizer_page
from ui.page_overview import render_kpi_banner, render_overview_page
from ui.sidebar import render_sidebar

__all__ = [
    "render_sidebar",
    "render_kpi_banner",
    "render_overview_page",
    "format_difference_table_df",
    "build_interp_diff_context",
    "render_interp_diff_page",
    "build_integration_context",
    "render_integration_page",
    "render_ode_roots_page",
    "render_optimizer_page",
    "render_errors_history_page",
]
