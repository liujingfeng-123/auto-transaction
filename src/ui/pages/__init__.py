"""
Page components for Streamlit web interface.

Each module provides a show() function for rendering its page.
"""

from src.ui.pages.home import show as show_home
from src.ui.pages.positions import show as show_positions
from src.ui.pages.signals import show as show_signals
from src.ui.pages.performance import show as show_performance
from src.ui.pages.config import show as show_config

__all__ = [
    "show_home",
    "show_positions",
    "show_signals",
    "show_performance",
    "show_config",
]