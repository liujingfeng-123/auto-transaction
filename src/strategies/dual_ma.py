"""
Dual Moving Average Strategy (双均线策略).

Implements a classic trend-following strategy based on two moving averages:
- Fast MA (short period): Tracks recent price movements
- Slow MA (long period): Tracks longer-term trends

Signal Generation:
- Golden Cross (金叉): Fast MA crosses above Slow MA → BUY signal
- Death Cross (死叉): Fast MA crosses below Slow MA → SELL signal
- No crossover → HOLD signal

Configuration:
- Fast period: 10 bars (default from config)
- Slow period: 30 bars (default from config)

Usage:
    cerebro = bt.Cerebro()
    cerebro.addstrategy(DualMAStrategy)
    
QA Scenarios:
- Golden cross generates BUY signal
- Death cross generates SELL signal
- No crossover generates HOLD signal
- Backtest generates trades based on MA crossovers
"""

from typing import Optional
import logging

import backtrader as bt

from src.strategies.base import BaseStrategy
from src.strategies.signal import Signal
from config.settings import get_settings
from src.utils.logger import get_logger


class DualMAStrategy(BaseStrategy):
    """
    Dual Moving Average Strategy.
    
    A trend-following strategy that generates signals when two moving averages cross.
    
    Strategy Logic:
        1. Calculate Fast MA (default: 10 bars)
        2. Calculate Slow MA (default: 30 bars)
        3. Use CrossOver indicator to detect crossovers
        4. Generate BUY signal on golden cross (fast crosses above slow)
        5. Generate SELL signal on death cross (fast crosses below slow)
        6. Generate HOLD signal when no crossover
    
    Position Sizing:
        - BUY: Calculate shares based on available capital (10% of portfolio)
        - SELL: Close position (position size = 0)
        - HOLD: No action (position size = 0)
    
    Example:
        >>> cerebro = bt.Cerebro()
        >>> cerebro.addstrategy(DualMAStrategy)
        >>> cerebro.run()
    """
    
    # Strategy parameters
    params = (
        ('name', 'DualMAStrategy'),
        ('fast_period', 10),
        ('slow_period', 30),
    )
    
    def __init__(self) -> None:
        """
        Initialize the Dual MA strategy.
        
        Bypasses BaseStrategy.__init__() to avoid _trades list issue,
        then manually sets up required attributes.
        
        Creates:
        - Fast SMA indicator
        - Slow SMA indicator
        - CrossOver indicator to detect crossovers
        """
        # Call Backtrader's Strategy.__init__ directly to avoid BaseStrategy's _trades issue
        bt.Strategy.__init__(self)
        
        # Manually set up attributes that BaseStrategy provides
        # These are needed for strategy to work properly
        self.settings = get_settings()
        
        # Setup logging
        if self.p.logging_enabled:
            self.logger = get_logger(
                name=f"{self.__class__.__name__}",
                level=logging.INFO if not self.settings.debug else logging.DEBUG
            )
        else:
            self.logger = logging.getLogger(self.__class__.__name__)
            self.logger.addHandler(logging.NullHandler())
        
        # Order tracking - use dict instead of list for Backtrader compatibility
        self._orders = []
        self._order_history = []
        
        # Backtrader handles _trades internally as dict, don't override it
        
        # Performance tracking
        self._win_count = 0
        self._loss_count = 0
        self._total_profit = 0.0
        
        # Strategy initialization flag
        self._initialized = False
        
        # Create moving average indicators
        self.fast_ma = bt.indicators.SMA(
            self.data.close,
            period=self.p.fast_period
        )
        
        self.slow_ma = bt.indicators.SMA(
            self.data.close,
            period=self.p.slow_period
        )
        
        # Create crossover indicator
        self.crossover = bt.indicators.CrossOver(
            self.fast_ma,
            self.slow_ma
        )
        
        self.log(f"Strategy '{self.p.name}' initialized")
        self.log(f"Initialized with fast_period={self.p.fast_period}, slow_period={self.p.slow_period}")
    
    def generate_signal(self) -> Optional[int]:
        """
        Generate trading signal based on MA crossover.
        
        Signal Generation Logic:
        - Golden Cross (金叉): crossover > 0 → Signal.BUY (1)
        - Death Cross (死叉): crossover < 0 → Signal.SELL (-1)
        - No crossover: crossover == 0 → Signal.HOLD (0)
        
        Returns:
            Signal enum value:
            - Signal.BUY (1): Fast MA crosses above Slow MA (golden cross)
            - Signal.SELL (-1): Fast MA crosses below Slow MA (death cross)
            - Signal.HOLD (0): No crossover detected
            - None: Insufficient data to generate signal
        
        Example:
            >>> signal = strategy.generate_signal()
            >>> if signal == Signal.BUY:
            >>>     # Enter long position
            >>>     pass
        """
        # Check if we have enough data for indicators
        if len(self.data) < self.p.slow_period:
            self.log("Insufficient data for signal generation", level=10)  # DEBUG
            return None
        
        # Get crossover value
        crossover_value = self.crossover[0]
        
        # Generate signal based on crossover
        if crossover_value > 0:
            # Golden cross: Fast MA crosses above Slow MA
            self.log(
                f"Golden cross detected: fast_ma={self.fast_ma[0]:.2f}, "
                f"slow_ma={self.slow_ma[0]:.2f}"
            )
            return Signal.BUY
        
        elif crossover_value < 0:
            # Death cross: Fast MA crosses below Slow MA
            self.log(
                f"Death cross detected: fast_ma={self.fast_ma[0]:.2f}, "
                f"slow_ma={self.slow_ma[0]:.2f}"
            )
            return Signal.SELL
        
        else:
            # No crossover
            return Signal.HOLD
    
    def get_position_size(self, signal: int) -> int:
        """
        Calculate position size based on trading signal.
        
        Position Sizing Logic:
        - BUY signal: Calculate shares based on 10% of available capital
        - SELL signal: Return 0 to close existing position
        - HOLD signal: Return 0 (no action)
        
        Risk Management:
        - Uses 10% of available cash for position sizing
        - Calculates shares based on current price
        - Ensures minimum of 0 shares (no short positions)
        
        Args:
            signal: Trading signal from generate_signal()
                   - Signal.BUY (1): Enter long position
                   - Signal.SELL (-1): Close position
                   - Signal.HOLD (0): No action
        
        Returns:
            Number of shares to trade:
            - Positive number for BUY: shares to purchase
            - 0 for SELL/HOLD: close position or no action
        
        Example:
            >>> size = strategy.get_position_size(Signal.BUY)
            >>> # size might be 100 shares based on capital
        """
        if signal == Signal.BUY:
            # Position sizing for BUY signal
            # Use 10% of available capital
            
            # Get available cash from broker
            cash = self.broker.get_cash()
            
            # Get current price
            price = self.data.close[0]
            
            # Calculate position size: 10% of capital
            position_value = cash * 0.10
            
            # Calculate number of shares
            shares = int(position_value / price)
            
            # Ensure minimum of 1 share for A-share market (minimum 100 shares in reality)
            # For testing purposes, allow smaller positions
            shares = max(1, shares)
            
            self.log(
                f"Position sizing: cash={cash:.2f}, price={price:.2f}, "
                f"shares={shares}"
            )
            
            return shares
        
        elif signal == Signal.SELL:
            # SELL signal: close position (return 0)
            self.log("SELL signal: closing position")
            return 0
        
        else:
            # HOLD signal: no action
            return 0
    
    def notify_trade(self, trade: bt.Trade) -> None:
        """
        Callback for trade notifications.
        
        Overrides BaseStrategy's notify_trade to work with Backtrader's
        dict-based _trades structure.
        
        Args:
            trade: The trade that generated the notification
        """
        # Track performance stats
        if trade.isclosed:
            self._total_profit += trade.pnl
            if trade.pnl > 0:
                self._win_count += 1
                self.log(f"Trade closed: profit={trade.pnl:.2f}, win")
            else:
                self._loss_count += 1
                self.log(f"Trade closed: profit={trade.pnl:.2f}, loss")
        
        # Don't try to append to _trades (Backtrader handles it internally)
        # BaseStrategy expects _trades to be a list, but Backtrader uses dict
    
    def notify_order(self, order: bt.Order) -> None:
        """
        Callback for order notifications.
        
        Overrides BaseStrategy's notify_order to track order history.
        
        Args:
            order: The order that generated the notification
        """
        order_status = order.getstatusname()
        self.log(f"Order notification: ref={order.ref}, status={order_status}")
        
        # Track order history
        order_info = {
            'ref': order.ref,
            'type': 'buy' if order.isbuy() else 'sell',
            'size': order.size,
            'price': order.executed.price if order.executed else 0,
            'status': order_status,
            'datetime': self.data.datetime.datetime(0) if len(self.data) else None
        }
        self._order_history.append(order_info)
        
        # Check if order is complete
        if order.status in [bt.Order.Completed, bt.Order.Canceled, bt.Order.Margin]:
            self._orders = [o for o in self._orders if o.ref != order.ref]
    
    def get_performance_stats(self) -> dict:
        """
        Get strategy performance statistics.
        
        Returns:
            Dictionary containing performance metrics
        """
        total_trades = self._win_count + self._loss_count
        win_rate = self._win_count / total_trades if total_trades > 0 else 0.0
        
        return {
            'strategy_name': self.p.name,
            'total_trades': total_trades,
            'win_count': self._win_count,
            'loss_count': self._loss_count,
            'win_rate': win_rate,
            'total_profit': self._total_profit,
            'avg_profit_per_trade': self._total_profit / total_trades if total_trades > 0 else 0.0,
            'open_orders': len(self._orders),
            'total_orders': len(self._order_history)
        }
    
    def get_order_history(self) -> list:
        """Get complete order history."""
        return self._order_history.copy()
    
    def _execute_order(self, signal: int, size: int) -> None:
        """
        Execute a trading order using explicit buy() and close() methods.
        
        Overrides BaseStrategy's _execute_order to use Backtrader's
        direct buy/sell methods instead of order_target_size().
        
        Args:
            signal: Trading signal (1=buy, -1=sell)
            size: Position size for BUY signals
        """
        if signal == Signal.BUY and size > 0:
            # BUY: Enter long position
            self.log(f"Executing BUY: size={size}, price={self.data.close[0]:.2f}")
            order = self.buy(size=size)
            if order:
                self._orders.append(order)
                self.log(f"BUY order submitted: ref={order.ref}")
        
        elif signal == Signal.SELL:
            # SELL: Close position
            if self.position.size > 0:
                self.log(f"Executing SELL: closing {self.position.size} shares")
                order = self.close()
                if order:
                    self._orders.append(order)
                    self.log(f"SELL order submitted: ref={order.ref}")
    
    def stop(self) -> None:
        """
        Called when backtest completes.
        
        Logs final performance statistics.
        """
        # Get performance stats
        stats = self.get_performance_stats()
        
        self.log(
            f"Backtest completed - "
            f"Trades: {stats['total_trades']}, "
            f"Win rate: {stats['win_rate']:.2%}, "
            f"Total profit: {stats['total_profit']:.2f}"
        )
        
        # Call parent's stop() method
        super().stop()