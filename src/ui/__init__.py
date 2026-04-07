"""
UI components for Streamlit web interface.

This module provides components for the A-share quantitative trading system web UI:
- Sidebar navigation
- Page components (home, positions, signals, performance, config)
"""

from src.ui.sidebar import show_sidebar
from src.ui.pages import (
    home,
    positions,
    signals,
    performance,
    config,
)

__all__ = [
    "show_sidebar",
    "home",
    "positions",
    "signals",
    "performance",
    "config",
]