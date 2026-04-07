"""
Bollinger Bands Strategy module for A-share quantitative trading system.

Implements a mean-reversion strategy based on Bollinger Bands:
- Price touches lower band -> BUY signal (oversold condition)
- Price touches upper band -> SELL signal (overbought condition)
- Price within bands -> HOLD (no action)

Strategy Parameters:
    period: Bollinger Bands period (default: 20)
    devfactor: Standard deviation multiplier (default: 2.0)

Usage:
    cerebro = bt.Cerebro()
    cerebro.addstrategy(BollingerBandsStrategy, period=20, devfactor=2.0)
"""

from typing import Optional

import backtrader as bt

from src.strategies.base import BaseStrategy
from src.strategies.signal import Signal
from config.settings import get_settings


class BollingerBandsStrategy(BaseStrategy):
    """
    Bollinger Bands mean-reversion strategy.
    
    This strategy generates signals based on price position relative to
    Bollinger Bands. It's designed for range-bound markets where prices
    tend to revert to the mean.
    
    Signal Logic:
        - BUY: When price touches or crosses below lower band (oversold)
        - SELL: When price touches or crosses above upper band (overbought)
        - HOLD: When price is within the bands
    
    Attributes:
        boll: Bollinger Bands indicator instance
        settings: Application settings containing strategy config
    
    Example:
        >>> cerebro = bt.Cerebro()
        >>> cerebro.addstrategy(BollingerBandsStrategy)
        >>> cerebro.run()
    """
    
    # Strategy parameters
    params = (
        ('period', 20),          # Bollinger Bands period
        ('devfactor', 2.0),      # Standard deviation multiplier
        ('name', 'BollingerBandsStrategy'),
    )
    
    def __init__(self) -> None:
        """
        Initialize the Bollinger Bands strategy.
        
        Sets up the Bollinger Bands indicator with configured parameters.
        """
        super().__init__()
        
        # Get settings
        self.settings = get_settings()
        
        # Use config values if not overridden
        period = self.p.period
        devfactor = self.p.devfactor
        
        # Override with config if params are default
        if period == 20:
            period = self.settings.strategy.bollinger.period
        if devfactor == 2.0:
            devfactor = self.settings.strategy.bollinger.std_dev
        
        # Create Bollinger Bands indicator
        self.boll = bt.indicators.BollingerBands(
            self.data.close,
            period=period,
            devfactor=devfactor
        )
        
        self.log(f"Initialized with period={period}, devfactor={devfactor}")
    
    def generate_signal(self) -> Optional[int]:
        """
        Generate trading signal based on Bollinger Bands.
        
        Analyzes the current price position relative to Bollinger Bands
        to determine if the market is oversold (BUY), overbought (SELL),
        or neutral (HOLD).
        
        Returns:
            Signal enum value:
                Signal.BUY (1): Price at or below lower band
                Signal.SELL (-1): Price at or above upper band  
                Signal.HOLD (0): Price within bands
                None: Insufficient data to generate signal
        
        Note:
            Signal values are compatible with int because Signal is IntEnum:
            - Signal.BUY == 1
            - Signal.SELL == -1
            - Signal.HOLD == 0
        """
        # Need enough bars for indicator to be valid
        if len(self.data.close) < self.p.period:
            self.log("Insufficient data for signal generation", level=10)  # DEBUG
            return None
        
        # Get current values
        current_close = self.data.close[0]
        upper_band = self.boll.lines.top[0]
        lower_band = self.boll.lines.bot[0]
        
        self.log(
            f"Price: {current_close:.2f}, "
            f"Upper: {upper_band:.2f}, "
            f"Lower: {lower_band:.2f}",
            level=10  # DEBUG
        )
        
        # Check if price touches lower band (oversold)
        if current_close <= lower_band:
            self.log(
                f"BUY signal: Price {current_close:.2f} <= Lower band {lower_band:.2f}"
            )
            return Signal.BUY
        
        # Check if price touches upper band (overbought)
        elif current_close >= upper_band:
            self.log(
                f"SELL signal: Price {current_close:.2f} >= Upper band {upper_band:.2f}"
            )
            return Signal.SELL
        
        # Price is within bands - hold
        else:
            return Signal.HOLD
    
    def get_position_size(self, signal: int) -> int:
        """
        Calculate position size based on signal and capital.
        
        For BUY signals, calculates shares to purchase based on:
        - Available cash
        - Risk percentage from settings
        - Current price
        
        For SELL signals, returns 0 (position will be closed by broker).
        
        Args:
            signal: Trading signal (1=BUY, -1=SELL, 0=HOLD)
        
        Returns:
            Number of shares to trade:
                BUY: Positive number of shares to purchase
                SELL: 0 (close position)
                HOLD: 0 (no action)
        """
        # No action for SELL or HOLD
        if signal <= 0:
            return 0
        
        # Calculate position size for BUY
        try:
            # Get available cash
            cash = self.broker.get_cash()
            
            # Get current price
            price = self.data.close[0]
            
            if price <= 0:
                return 0
            
            # Use risk-based position sizing
            # Allocate up to 10% of capital per trade
            risk_pct = 0.10
            
            # Calculate max position size
            max_position_value = cash * risk_pct
            max_shares = int(max_position_value / price)
            
            # Ensure minimum position size
            if max_shares < 1:
                return 0
            
            self.log(
                f"Position size: {max_shares} shares at ${price:.2f} "
                f"(cash={cash:.2f}, allocation={risk_pct:.0%})"
            )
            
            return max_shares
            
        except Exception as e:
            self.log(f"Error calculating position size: {e}")
            return 0


# Export strategy
__all__ = ['BollingerBandsStrategy']