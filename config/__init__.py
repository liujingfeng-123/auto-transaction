"""
Configuration module for A股量化交易系统.

Provides centralized configuration management with type safety and environment variable support.
"""

from .settings import (
    Settings,
    StrategyConfig,
    RiskConfig,
    DataConfig,
    UIConfig,
    CapitalConfig,
    DualMAStrategyConfig,
    BollingerStrategyConfig,
    GridStrategyConfig,
    get_settings,
    reload_settings,
)

__all__ = [
    'Settings',
    'StrategyConfig',
    'RiskConfig',
    'DataConfig',
    'UIConfig',
    'CapitalConfig',
    'DualMAStrategyConfig',
    'BollingerStrategyConfig',
    'GridStrategyConfig',
    'get_settings',
    'reload_settings',
]