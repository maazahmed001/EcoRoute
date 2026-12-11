"""Streamlit UI views package for EcoRoute."""

from ui.page_integration import build_integration_context, render_integration_page
from ui.page_interp_diff import (
    build_interp_diff_context,
    format_difference_table_df,
    render_interp_diff_page,
)

__all__ = [
    "format_difference_table_df",
    "build_interp_diff_context",
    "render_interp_diff_page",
    "build_integration_context",
    "render_integration_page",
]
