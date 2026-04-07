"""
Base Strategy module for A-share quantitative trading system.
Provides abstract base class for all trading strategies with Backtrader integration.
"""

from abc import abstractmethod
from typing import Any, Optional
import logging

import backtrader as bt
from backtrader.strategy import MetaStrategy

from config.settings import get_settings, Settings
from src.utils.logger import get_logger


class BaseStrategy(bt.Strategy, metaclass=MetaStrategy):
    """
    Abstract base class for all trading strategies.
    
    Inherits from backtrader.Strategy and provides:
    - Abstract methods for signal generation and position sizing
    - Common functionality: logging, order tracking, performance stats
    - Integration with project settings and configuration
    
    Subclasses must implement:
    - generate_signal(): Generate trading signals based on market data
    - get_position_size(): Calculate position size based on risk management
    
    Example:
        class DualMAStrategy(BaseStrategy):
            def generate_signal(self) -> Optional[int]:
                if self.fast_ma > self.slow_ma:
                    return 1  # Buy signal
                elif self.fast_ma < self.slow_ma:
                    return -1  # Sell signal
                return 0  # No signal
            
            def get_position_size(self, signal: int) -> int:
                return 100 if signal > 0 else 0
    """
    
    # Mark class as abstract by having abstract methods
    __abstractmethods__ = frozenset(['generate_signal', 'get_position_size'])
    
    # Class-level parameters
    params = (
        ('name', 'BaseStrategy'),
        ('logging_enabled', True),
    )
    
    def __init__(self) -> None:
        """Initialize the strategy with settings and logging."""
        super().__init__()
        
        # Load settings
        self.settings: Settings = get_settings()
        
        # Setup logging
        if self.p.logging_enabled:
            self.logger: logging.Logger = get_logger(
                name=f"{self.__class__.__name__}",
                level=logging.INFO if not self.settings.debug else logging.DEBUG
            )
        else:
            # Create a null logger if logging is disabled
            self.logger: logging.Logger = logging.getLogger(self.__class__.__name__)
            self.logger.addHandler(logging.NullHandler())
        
        # Order tracking
        self._orders: list[bt.Order] = []
        self._order_history: list[dict[str, Any]] = []
        
        # Performance tracking
        self._trades: list[bt.Trade] = []
        self._win_count: int = 0
        self._loss_count: int = 0
        self._total_profit: float = 0.0
        
        # Strategy initialization
        self._initialized: bool = False
        
        self.log(f"Strategy '{self.p.name}' initialized")
        self.log(f"Debug mode: {self.settings.debug}")
    
    def log(self, msg: str, level: int = logging.INFO) -> None:
        """
        Log a message with timestamp and strategy context.
        
        Args:
            msg: Message to log
            level: Logging level (default: INFO)
        """
        if self.p.logging_enabled:
            self.logger.log(level, f"[{self.p.name}] {msg}")
    
    @abstractmethod
    def generate_signal(self) -> Optional[int]:
        """
        Generate trading signal based on market data.
        
        Returns:
            Trading signal:
                - 1: Buy signal
                - -1: Sell signal
                - 0: Hold/No signal
                - None: Unable to generate signal
        
        Example:
            def generate_signal(self) -> Optional[int]:
                if not len(self.data.close):
                    return None
                
                # Simple moving average crossover
                if self.sma_fast[0] > self.sma_slow[0]:
                    return 1  # Buy
                elif self.sma-fast[0] < self.sma_slow[0]:
                    return -1  # Sell
                return 0  # Hold
        """
        pass
    
    @abstractmethod
    def get_position_size(self, signal: int) -> int:
        """
        Calculate position size based on signal and risk management.
        
        Args:
            signal: Trading signal from generate_signal()
        
        Returns:
            Number of shares/contracts to trade (0 for no position)
        
        Example:
            def get_position_size(self, signal: int) -> int:
                if signal <= 0:
                    return 0
                
                # Calculate position based on risk percentage
                risk_pct = self.settings.risk.stop_loss_pct
                capital = self.broker.get_cash()
                price = self.data.close[0]
                
                # Risk-based position sizing
                max_position = int((capital * 0.1) / price)
                return max(0, max_position)
        """
        pass
    
    def next(self) -> None:
        """
        Main strategy logic called on each bar.
        This is the entry point for Backtrader's execution loop.
        """
        if not self._initialized:
            self._initialized = True
            self.log("Strategy started")
        
        # Generate signal
        signal = self.generate_signal()
        
        if signal is None:
            self.log("No signal generated", logging.DEBUG)
            return
        
        # Get position size
        size = self.get_position_size(signal)
        
        # Execute order
        if size != 0:
            self._execute_order(signal, size)
    
    def _execute_order(self, signal: int, size: int) -> None:
        """
        Execute a trading order.
        
        Args:
            signal: Trading signal (1=buy, -1=sell)
            size: Position size
        """
        order_type = "buy" if signal > 0 else "sell"
        self.log(f"Executing {order_type} order: size={size}, price={self.data.close[0]:.2f}")
        
        # Submit order to broker
        order = self.order_target_size(size=size)
        
        if order:
            self._orders.append(order)
            self.log(f"Order submitted: ref={order.ref}, status={order.getstatusname()}")
    
    def notify_order(self, order: bt.Order) -> None:
        """
        Callback for order notifications.
        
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
    
    def notify_trade(self, trade: bt.Trade) -> None:
        """
        Callback for trade notifications.
        
        Args:
            trade: The trade that generated the notification
        """
        self._trades.append(trade)
        
        if trade.isclosed:
            self._total_profit += trade.pnl
            if trade.pnl > 0:
                self._win_count += 1
                self.log(f"Trade closed: profit={trade.pnl:.2f}, win")
            else:
                self._loss_count += 1
                self.log(f"Trade closed: profit={trade.pnl:.2f}, loss")
    
    def get_performance_stats(self) -> dict[str, Any]:
        """
        Get strategy performance statistics.
        
        Returns:
            Dictionary containing performance metrics
        
        Example:
            stats = strategy.get_performance_stats()
            print(f"Win rate: {stats['win_rate']:.2%}")
            print(f"Total profit: {stats['total_profit']:.2f}")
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
    
    def get_order_history(self) -> list[dict[str, Any]]:
        """
        Get complete order history.
        
        Returns:
            List of order information dictionaries
        """
        return self._order_history.copy()
    
    def get_open_orders(self) -> list[bt.Order]:
        """
        Get list of currently open orders.
        
        Returns:
            List of active Order objects
        """
        return self._orders.copy()
    
    def get_trades(self) -> list[bt.Trade]:
        """
        Get list of all trades.
        
        Returns:
            List of Trade objects
        """
        return self._trades.copy()
    
    def start(self) -> None:
        """Called when backtesting starts."""
        self.log("Backtest started")
        super().start()
    
    def stop(self) -> None:
        """Called when backtesting stops."""
        stats = self.get_performance_stats()
        self.log(f"Backtest completed - Win rate: {stats['win_rate']:.2%}, Total profit: {stats['total_profit']:.2f}")
        super().stop()
