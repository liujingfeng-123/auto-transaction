"""
Configuration management system for quantitative trading system.
Uses Pydantic Settings for type-safe configuration with environment variable support.
"""

from typing import Literal
from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# ============================================================================
# Strategy Configuration
# ============================================================================

class DualMAStrategyConfig(BaseModel):
    """Dual Moving Average strategy configuration."""
    
    fast_period: int = Field(
        default=10,
        ge=1,
        le=100,
        description="Fast moving average period"
    )
    slow_period: int = Field(
        default=30,
        ge=1,
        le=200,
        description="Slow moving average period"
    )
    
    @field_validator('slow_period')
    @classmethod
    def validate_periods(cls, v: int, info) -> int:
        """Ensure slow period is greater than fast period."""
        fast_period = info.data.get('fast_period', 10)
        if v <= fast_period:
            raise ValueError(f'slow_period ({v}) must be greater than fast_period ({fast_period})')
        return v


class BollingerStrategyConfig(BaseModel):
    """Bollinger Bands strategy configuration."""
    
    period: int = Field(
        default=20,
        ge=1,
        le=100,
        description="Bollinger Bands period"
    )
    std_dev: float = Field(
        default=2.0,
        ge=0.1,
        le=5.0,
        description="Standard deviation multiplier"
    )


class GridStrategyConfig(BaseModel):
    """Grid trading strategy configuration."""
    
    grid_range: float = Field(
        default=0.05,
        ge=0.01,
        le=0.50,
        description="Grid range as percentage (e.g., 0.05 = 5%)"
    )
    grid_size: int = Field(
        default=10,
        ge=2,
        le=100,
        description="Number of grid levels"
    )


class StrategyConfig(BaseModel):
    """Strategy configurations container."""
    
    dual_ma: DualMAStrategyConfig = Field(
        default_factory=DualMAStrategyConfig,
        description="Dual Moving Average strategy config"
    )
    bollinger: BollingerStrategyConfig = Field(
        default_factory=BollingerStrategyConfig,
        description="Bollinger Bands strategy config"
    )
    grid: GridStrategyConfig = Field(
        default_factory=GridStrategyConfig,
        description="Grid trading strategy config"
    )


# ============================================================================
# Risk Management Configuration
# ============================================================================

class RiskConfig(BaseModel):
    """Risk management configuration."""
    
    stop_loss_pct: float = Field(
        default=0.05,
        ge=0.01,
        le=0.50,
        description="Stop loss percentage (e.g., 0.05 = 5%)"
    )
    take_profit_pct: float = Field(
        default=0.10,
        ge=0.01,
        le=1.00,
        description="Take profit percentage (e.g., 0.10 = 10%)"
    )
    max_drawdown_pct: float = Field(
        default=0.15,
        ge=0.05,
        le=0.50,
        description="Maximum drawdown percentage (e.g., 0.15 = 15%)"
    )
    max_positions: int = Field(
        default=3,
        ge=1,
        le=20,
        description="Maximum number of concurrent positions"
    )
    
    @field_validator('take_profit_pct')
    @classmethod
    def validate_take_profit(cls, v: float, info) -> float:
        """Ensure take profit is greater than stop loss."""
        stop_loss = info.data.get('stop_loss_pct', 0.05)
        if v <= stop_loss:
            raise ValueError(
                f'take_profit_pct ({v}) must be greater than stop_loss_pct ({stop_loss})'
            )
        return v


# ============================================================================
# Data Configuration
# ============================================================================

class DataConfig(BaseModel):
    """Data management configuration."""
    
    cache_dir: str = Field(
        default="data/",
        description="Directory for caching market data"
    )
    rate_limit_seconds: float = Field(
        default=3.0,
        ge=0.1,
        le=60.0,
        description="Rate limit delay between API calls in seconds"
    )


# ============================================================================
# UI Configuration
# ============================================================================

class UIConfig(BaseModel):
    """User interface configuration."""
    
    theme: Literal["light", "dark"] = Field(
        default="light",
        description="UI theme (light or dark)"
    )
    default_page: Literal["dashboard", "strategy", "backtest", "settings"] = Field(
        default="dashboard",
        description="Default landing page"
    )


# ============================================================================
# Capital Configuration
# ============================================================================

class CapitalConfig(BaseModel):
    """Capital management configuration."""
    
    initial_capital: float = Field(
        default=5000.0,
        ge=100.0,
        description="Initial trading capital"
    )


# ============================================================================
# Main Settings
# ============================================================================

class Settings(BaseSettings):
    """
    Main application settings.
    
    Supports environment variable override with prefix 'APP_' and nested delimiter '__'.
    
    Example environment variables:
        APP_STRATEGY__DUAL_MA__FAST_PERIOD=15
        APP_RISK__STOP_LOSS_PCT=0.03
        APP_UI__THEME=dark
    """
    
    model_config = SettingsConfigDict(
        env_prefix='APP_',
        env_nested_delimiter='__',
        env_file='.env',
        env_file_encoding='utf-8',
        case_sensitive=False,
        extra='ignore'
    )
    
    # Nested configuration models
    strategy: StrategyConfig = Field(
        default_factory=StrategyConfig,
        description="Strategy configurations"
    )
    risk: RiskConfig = Field(
        default_factory=RiskConfig,
        description="Risk management configuration"
    )
    data: DataConfig = Field(
        default_factory=DataConfig,
        description="Data management configuration"
    )
    ui: UIConfig = Field(
        default_factory=UIConfig,
        description="UI configuration"
    )
    capital: CapitalConfig = Field(
        default_factory=CapitalConfig,
        description="Capital configuration"
    )
    
    # Application metadata
    app_name: str = Field(
        default="A股量化交易系统",
        description="Application name"
    )
    debug: bool = Field(
        default=False,
        description="Debug mode"
    )
    
    def to_dict(self) -> dict:
        """Export settings as dictionary for serialization."""
        return self.model_dump()
    
    @classmethod
    def from_dict(cls, data: dict) -> 'Settings':
        """Create settings from dictionary."""
        return cls(**data)


# ============================================================================
# Convenience Functions
# ============================================================================

# Global settings instance (singleton pattern)
_settings_instance: Settings | None = None


def get_settings() -> Settings:
    """
    Get global settings instance.
    
    Returns:
        Settings: The singleton settings instance
    """
    global _settings_instance
    if _settings_instance is None:
        _settings_instance = Settings()
    return _settings_instance


def reload_settings() -> Settings:
    """
    Reload settings from environment variables and .env file.
    
    Returns:
        Settings: Fresh settings instance
    """
    global _settings_instance
    _settings_instance = Settings()
    return _settings_instance