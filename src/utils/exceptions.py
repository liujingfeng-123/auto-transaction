"""
Exception module for A-share quantitative trading system.
Defines custom exceptions for error handling.
"""

from typing import Any, Optional


class QuantError(Exception):
    """
    Base exception for all quantitative trading system errors.
    
    All custom exceptions inherit from this class for unified error handling.
    
    Attributes:
        message: Human-readable error description
        details: Additional context or debugging information
    """
    
    def __init__(self, message: str, details: Optional[Any] = None):
        """
        Initialize the exception.
        
        Args:
            message: Human-readable error description
            details: Additional context or debugging information
        """
        self.message = message
        self.details = details
        super().__init__(self.message)
    
    def __str__(self) -> str:
        """
        Return a detailed error message.
        
        Returns:
            Formatted error message with details if available
        """
        if self.details is not None:
            return f"{self.__class__.__name__}: {self.message} | Details: {self.details}"
        return f"{self.__class__.__name__}: {self.message}"
    
    def __repr__(self) -> str:
        """Return representation for debugging."""
        return f"{self.__class__.__name__}(message={self.message!r}, details={self.details!r})"


class DataError(QuantError):
    """
    Exception raised for data-related errors.
    
    Used when there are issues with:
    - Data fetching (API calls, database queries)
    - Data validation (missing fields, invalid formats)
    - Data processing (transformation, cleaning)
    
    Example:
        >>> raise DataError("Failed to fetch stock data", {"symbol": "000001", "error": "Timeout"})
    """
    pass


class StrategyError(QuantError):
    """
    Exception raised for strategy-related errors.
    
    Used when there are issues with:
    - Strategy initialization
    - Strategy execution logic
    - Signal generation
    - Backtesting failures
    
    Example:
        >>> raise StrategyError("Invalid strategy parameters", {"param": "window", "value": -5})
    """
    pass


class TradingError(QuantError):
    """
    Exception raised for trading-related errors.
    
    Used when there are issues with:
    - Order placement
    - Order execution
    - Position management
    - Broker connection
    
    Example:
        >>> raise TradingError("Order rejected", {"order_id": "12345", "reason": "Insufficient funds"})
    """
    pass


class ConfigError(QuantError):
    """
    Exception raised for configuration-related errors.
    
    Used when there are issues with:
    - Missing configuration files
    - Invalid configuration values
    - Configuration parsing errors
    - Missing required settings
    
    Example:
        >>> raise ConfigError("Missing required configuration", {"key": "API_KEY"})
    """
    pass


# Exception hierarchy for reference:
# Exception
#   └── QuantError
#         ├── DataError
#         ├── StrategyError
#         ├── TradingError
#         └── ConfigError