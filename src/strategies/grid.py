"""
Grid Trading Strategy (网格交易策略).

Implements a range-bound trading strategy based on grid levels:
- Define a price range [lower_bound, upper_bound]
- Create evenly spaced grid levels within the range
- When price drops through a grid level → BUY (accumulate)
- When price rises through a grid level → SELL (take profit)
- No trading outside the grid range

Configuration:
- Grid range: 5% (default from config)
- Grid size: 10 levels (default from config)

Usage:
    cerebro = bt.Cerebro()
    cerebro.addstrategy(GridTradingStrategy)

Strategy Logic:
    1. Calculate grid levels based on base_price and grid_range
    2. Track current price position relative to grid levels
    3. Generate BUY signal when price crosses downward through a grid level
    4. Generate SELL signal when price crosses upward through a grid level
    5. Generate HOLD signal when price is outside grid range or no crossing

Example:
    - Base price: 10.00
    - Grid range: 5% → [9.50, 10.50]
    - Grid size: 10 → Levels: 9.50, 9.61, 9.72, ..., 10.50
    - Current price 10.00 drops to 9.61 → BUY
    - Current price 9.61 rises to 9.72 → SELL

QA Scenarios:
- Grid level calculation is correct
- BUY signal on downward cross through grid level
- SELL signal on upward cross through grid level
- HOLD signal when price outside grid range
- Backtest with Backtrader generates trades
"""

from typing import Optional, List
import logging

import backtrader as bt

from src.strategies.base import BaseStrategy
from src.strategies.signal import Signal
from config.settings import get_settings
from src.utils.logger import get_logger


class GridTradingStrategy(BaseStrategy):
    """
    Grid Trading Strategy.
    
    A range-bound strategy that generates signals when price crosses grid levels.
    
    Strategy Logic:
        1. Calculate grid levels: lower_bound = base_price * (1 - grid_range),
           upper_bound = base_price * (1 + grid_range)
        2. Create grid_size evenly spaced levels between bounds
        3. Track current grid level based on price position
        4. Generate BUY signal when price crosses downward through a grid level
        5. Generate SELL signal when price crosses upward through a grid level
        6. Generate HOLD signal when price is outside grid range or no crossing
    
    Position Sizing:
        - Fixed size per grid level (based on capital allocation)
        - BUY: Fixed shares per grid level
        - SELL: Fixed shares per grid level
        - HOLD: No action
    
    Example:
        >>> cerebro = bt.Cerebro()
        >>> cerebro.addstrategy(GridTradingStrategy)
        >>> cerebro.run()
    """
    
    # Strategy parameters
    params = (
        ('name', 'GridTradingStrategy'),
        ('grid_range', 0.05),  # 5% range
        ('grid_size', 10),     # 10 grid levels
    )
    
    def __init__(self) -> None:
        """
        Initialize the Grid Trading strategy.
        
        Bypasses BaseStrategy.__init__() to avoid _trades list issue,
        then manually sets up required attributes.
        
        Creates:
        - Grid level list
        - Price tracking variables
        - Last grid position tracker
        """
        # Call Backtrader's Strategy.__init__ directly to avoid BaseStrategy's _trades issue
        bt.Strategy.__init__(self)
        
        # Manually set up attributes that BaseStrategy provides
        self.settings = get_settings()
        
        # Setup logging
        if hasattr(self, 'p') and self.p.logging_enabled:
            self.logger = get_logger(
                name=f"{self.__class__.__name__}",
                level=logging.INFO if not self.settings.debug else logging.DEBUG
            )
        else:
            self.logger = logging.getLogger(self.__class__.__name__)
            self.logger.addHandler(logging.NullHandler())
        
        # Order tracking
        self._orders = []
        self._order_history = []
        
        # Performance tracking
        self._win_count = 0
        self._loss_count = 0
        self._total_profit = 0.0
        
        # Strategy initialization flag
        self._initialized = False
        
        # Grid trading specific variables
        self._grid_levels: List[float] = []
        self._base_price: float = 0.0
        self._lower_bound: float = 0.0
        self._upper_bound: float = 0.0
        self._last_grid_position: int = -1  # Track which grid level we're above
        self._initialized_price: bool = False
        
        self.log(f"Strategy '{self.p.name}' initialized")
        self.log(f"Grid range: {self.p.grid_range:.2%}, Grid size: {self.p.grid_size}")
    
    def _calculate_grid_levels(self, base_price: float) -> None:
        """
        Calculate grid levels based on base price and parameters.
        
        Args:
            base_price: Reference price for calculating grid levels
        
        Example:
            - base_price = 10.00, grid_range = 0.05 (5%), grid_size = 10
            - lower_bound = 10.00 * (1 - 0.05) = 9.50
            - upper_bound = 10.00 * (1 + 0.05) = 10.50
            - grid_levels = [9.50, 9.61, 9.72, ..., 10.50]
        """
        self._base_price = base_price
        
        # Calculate bounds
        self._lower_bound = base_price * (1 - self.p.grid_range)
        self._upper_bound = base_price * (1 + self.p.grid_range)
        
        # Calculate grid levels (evenly spaced)
        step = (self._upper_bound - self._lower_bound) / (self.p.grid_size - 1)
        self._grid_levels = [
            self._lower_bound + i * step
            for i in range(self.p.grid_size)
        ]
        
        self.log(
            f"Grid calculated: base_price={base_price:.2f}, "
            f"lower={self._lower_bound:.2f}, upper={self._upper_bound:.2f}, "
            f"levels={self.p.grid_size}"
        )
        self.log(f"Grid levels: {[f'{l:.2f}' for l in self._grid_levels]}")
    
    def _get_current_grid_position(self, price: float) -> int:
        """
        Get the current grid position (which level the price is above).
        
        Args:
            price: Current price
        
        Returns:
            Grid position index:
            - -1 if price is below all grid levels
            - grid_size - 1 if price is above all grid levels
            - i if price is between grid_levels[i] and grid_levels[i+1]
        
        Example:
            - Grid levels: [9.50, 9.61, 9.72, ..., 10.50]
            - price = 9.65 → position = 1 (above 2nd level)
            - price = 10.55 → position = 9 (above all levels)
        """
        for i, level in enumerate(self._grid_levels):
            if price < level:
                return i - 1
        
        # Price is above all levels
        return len(self._grid_levels) - 1
    
    def generate_signal(self) -> Optional[int]:
        """
        Generate trading signal based on grid level crossing.
        
        Signal Generation Logic:
        - Price crosses downward through a grid level → Signal.BUY (accumulate)
        - Price crosses upward through a grid level → Signal.SELL (take profit)
        - Price outside grid range → Signal.HOLD (no trading)
        - No crossing detected → Signal.HOLD
        
        Returns:
            Signal enum value:
            - Signal.BUY (1): Price dropped through a grid level
            - Signal.SELL (-1): Price rose through a grid level
            - Signal.HOLD (0): No crossing or outside grid range
            - None: Insufficient data to generate signal
        
        Example:
            >>> signal = strategy.generate_signal()
            >>> if signal == Signal.BUY:
            >>>     # Price dropped through grid level - accumulate
            >>>     pass
        """
        # Initialize grid on first bar
        if not self._initialized_price:
            # Wait for sufficient data
            if len(self.data) < 5:
                self.log("Waiting for initial price data", level=logging.DEBUG)
                return None
            
            # Use the first price as base price
            initial_price = self.data.close[0]
            self._calculate_grid_levels(initial_price)
            self._initialized_price = True
            self._last_grid_position = self._get_current_grid_position(initial_price)
            self.log(f"Initialized grid with base_price={initial_price:.2f}, initial_position={self._last_grid_position}")
            return Signal.HOLD
        
        # Get current price
        current_price = self.data.close[0]
        
        # Get current grid position
        current_position = self._get_current_grid_position(current_price)
        
        # Check if price is outside grid range
        if current_price < self._lower_bound or current_price > self._upper_bound:
            self.log(
                f"Price {current_price:.2f} outside grid range "
                f"[{self._lower_bound:.2f}, {self._upper_bound:.2f}] - HOLD",
                level=logging.DEBUG
            )
            return Signal.HOLD
        
        # Detect grid level crossing
        if current_position != self._last_grid_position:
            # Price moved to different grid position
            if current_position < self._last_grid_position:
                # Price moved downward - crossed a grid level downward → BUY
                self.log(
                    f"Price dropped from grid {self._last_grid_position} to {current_position} "
                    f"(price={current_price:.2f}) - BUY signal",
                    level=logging.INFO
                )
                self._last_grid_position = current_position
                return Signal.BUY
            
            elif current_position > self._last_grid_position:
                # Price moved upward - crossed a grid level upward → SELL
                self.log(
                    f"Price rose from grid {self._last_grid_position} to {current_position} "
                    f"(price={current_price:.2f}) - SELL signal",
                    level=logging.INFO
                )
                self._last_grid_position = current_position
                return Signal.SELL
        
        # No crossing detected
        return Signal.HOLD
    
    def get_position_size(self, signal: int) -> int:
        """
        Calculate position size based on trading signal.
        
        Position Sizing Logic:
        - BUY signal: Fixed shares per grid level (based on capital / grid levels)
        - SELL signal: Fixed shares per grid level (take profit)
        - HOLD signal: No action (position size = 0)
        
        Risk Management:
        - Uses fixed position sizing per grid level
        - Allocates capital across all grid levels
        - Ensures reasonable position size
        
        Args:
            signal: Trading signal from generate_signal()
                   - Signal.BUY (1): Add position at this grid level
                   - Signal.SELL (-1): Reduce position at this grid level
                   - Signal.HOLD (0): No action
        
        Returns:
            Number of shares to trade:
            - Positive number for BUY/SELL: fixed shares per grid level
            - 0 for HOLD: no action
        
        Example:
            >>> size = strategy.get_position_size(Signal.BUY)
            >>> # size might be 100 shares based on capital allocation
        """
        if signal == Signal.BUY:
            # Calculate position size for grid level
            # Allocate capital across grid levels (use 50% of available capital)
            cash = self.broker.get_cash()
            price = self.data.close[0]
            
            # Calculate shares per grid level
            # Divide capital by number of grid levels for diversification
            capital_per_level = cash * 0.5 / self.p.grid_size
            shares = int(capital_per_level / price)
            
            # Ensure minimum of 100 shares (A-share minimum lot)
            if shares < 100:
                shares = 100
            
            self.log(
                f"BUY position sizing: cash={cash:.2f}, price={price:.2f}, "
                f"shares={shares} ({shares // 100} lots)",
                level=logging.INFO
            )
            
            return shares
        
        elif signal == Signal.SELL:
            # Calculate position size for taking profit
            # Sell a portion of holdings (similar to buy size)
            cash = self.broker.get_cash()
            price = self.data.close[0]
            
            # Calculate shares per grid level (same as buy)
            capital_per_level = cash * 0.5 / self.p.grid_size
            shares = int(capital_per_level / price)
            
            # Ensure minimum of 100 shares
            if shares < 100:
                shares = 100
            
            self.log(
                f"SELL position sizing: cash={cash:.2f}, price={price:.2f}, "
                f"shares={shares} ({shares // 100} lots)",
                level=logging.INFO
            )
            
            return shares
        
        else:
            # HOLD signal: no action
            self.log("HOLD signal: no position change", level=logging.DEBUG)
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
        Execute a trading order using Backtrader's broker methods.
        
        Args:
            signal: Trading signal (1=buy, -1=sell)
            size: Position size
        """
        if signal == Signal.BUY and size > 0:
            # BUY: Enter long position
            self.log(f"Executing BUY: size={size}, price={self.data.close[0]:.2f}")
            
            # Use order_target_size to manage position
            current_position = self.position.size
            target_size = current_position + size
            
            order = self.order_target_size(size=target_size)
            if order:
                self._orders.append(order)
                self.log(f"BUY order submitted: ref={order.ref}, target={target_size}")
        
        elif signal == Signal.SELL and size > 0:
            # SELL: Reduce position
            self.log(f"Executing SELL: size={size}, price={self.data.close[0]:.2f}")
            
            # Only sell if we have position
            if self.position.size > 0:
                current_position = self.position.size
                target_size = max(0, current_position - size)
                
                order = self.order_target_size(size=target_size)
                if order:
                    self._orders.append(order)
                    self.log(f"SELL order submitted: ref={order.ref}, target={target_size}")
    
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
