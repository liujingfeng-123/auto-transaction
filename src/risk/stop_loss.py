"""
止盈止损模块

提供固定止损、追踪止损、固定止盈、移动止盈等功能。

主要功能:
- 固定止损 (Fixed Stop Loss): 价格下跌到固定百分比触发
- 追踪止损 (Trailing Stop Loss): 价格从最高点回落固定百分比触发
- 固定止盈 (Fixed Take Profit): 价格上涨到固定百分比触发
- 移动止盈 (Trailing Take Profit): 动态调整止盈价位

使用示例:
    >>> from src.risk.stop_loss import StopLossManager
    >>> 
    >>> # 创建管理器 (默认参数: 止损5%, 止盈10%, 追踪止损10%)
    >>> manager = StopLossManager(stop_loss_pct=0.05, take_profit_pct=0.10)
    >>> 
    >>> # 更新最高价 (用于追踪止损)
    >>> manager.update_highest_price(120.0)
    >>> 
    >>> # 检查是否触发止损
    >>> result = manager.check_stop_loss(entry_price=100.0, current_price=94.0)
    >>> if result.should_trigger:
    ...     print(f"止损触发! 类型: {result.trigger_type}, 价格: {result.trigger_price}")
"""

from dataclasses import dataclass
from typing import Optional
import math

from config.settings import get_settings


# 浮点数比较的精度
def _float_ge(a: float, b: float, epsilon: float = 1e-9) -> bool:
    """浮点数 >= 比较，考虑精度误差"""
    return a >= b - epsilon


def _float_le(a: float, b: float, epsilon: float = 1e-9) -> bool:
    """浮点数 <= 比较，考虑精度误差"""
    return a <= b + epsilon


@dataclass
class StopLossResult:
    """
    止盈止损检查结果
    
    Attributes:
        should_trigger: 是否应该触发止盈/止损
        trigger_type: 触发类型 ('fixed_stop', 'trailing_stop', 'fixed_take_profit')
        trigger_price: 触发价格
    
    Example:
        >>> result = StopLossResult(should_trigger=True, trigger_type='fixed_stop', trigger_price=95.0)
        >>> print(f"触发类型: {result.trigger_type}")
        触发类型: fixed_stop
    """
    should_trigger: bool
    trigger_type: str
    trigger_price: float


class StopLossManager:
    """
    止盈止损管理器
    
    管理止盈止损逻辑，支持固定止损和追踪止损。
    
    固定止损:
        当 current_price <= entry_price * (1 - stop_loss_pct) 时触发
    
    追踪止损:
        当 current_price <= highest_price * (1 - trailing_stop_pct) 时触发
        highest_price 通过 update_highest_price() 方法更新
    
    固定止盈:
        当 current_price >= entry_price * (1 + take_profit_pct) 时触发
    
    Attributes:
        stop_loss_pct: 固定止损百分比 (默认 0.05 = 5%)
        take_profit_pct: 止盈百分比 (默认 0.10 = 10%)
        trailing_stop_pct: 追踪止损百分比 (默认 0.10 = 10%)
        highest_price: 记录的最高价格，用于追踪止损
    
    Example:
        >>> manager = StopLossManager(stop_loss_pct=0.05, take_profit_pct=0.10)
        >>> 
        >>> # 检查止损 (入场价100, 当前价94, 止损5% -> 触发)
        >>> result = manager.check_stop_loss(100.0, 94.0)
        >>> print(result.should_trigger)
        True
        >>> 
        >>> # 更新最高价
        >>> manager.update_highest_price(120.0)
        >>> 
        >>> # 检查追踪止损 (从120回落10%到108 -> 触发)
        >>> result = manager.check_stop_loss(100.0, 108.0)
        >>> print(result.trigger_type)
        trailing_stop
    """
    
    def __init__(
        self,
        stop_loss_pct: Optional[float] = None,
        take_profit_pct: Optional[float] = None,
        trailing_stop_pct: Optional[float] = None
    ):
        """
        初始化止盈止损管理器
        
        如果没有提供参数，将从配置文件中读取默认值。
        
        Args:
            stop_loss_pct: 固定止损百分比 (如 0.05 表示 5%)
            take_profit_pct: 止盈百分比 (如 0.10 表示 10%)
            trailing_stop_pct: 追踪止损百分比 (如 0.10 表示 10%)
        
        Example:
            >>> # 使用默认配置
            >>> manager = StopLossManager()
            >>> 
            >>> # 使用自定义参数
            >>> manager = StopLossManager(stop_loss_pct=0.03, take_profit_pct=0.15)
        """
        # 获取配置
        settings = get_settings()
        
        # 设置参数 (优先使用传入的参数，否则使用配置)
        self.stop_loss_pct = stop_loss_pct if stop_loss_pct is not None else settings.risk.stop_loss_pct
        self.take_profit_pct = take_profit_pct if take_profit_pct is not None else settings.risk.take_profit_pct
        # 追踪止损默认使用 take_profit_pct (10%)，因为通常追踪止损幅度更大
        self.trailing_stop_pct = trailing_stop_pct if trailing_stop_pct is not None else settings.risk.take_profit_pct
        
        # 追踪止损需要的最高价记录
        self.highest_price: Optional[float] = None
    
    def _validate_price(self, price: float, name: str = "Price") -> None:
        """
        验证价格是否有效
        
        Args:
            price: 要验证的价格
            name: 价格名称 (用于错误消息)
        
        Raises:
            ValueError: 当价格小于等于0时
        
        Example:
            >>> manager = StopLossManager()
            >>> manager._validate_price(100.0, "Entry price")
            >>> manager._validate_price(0.0, "Entry price")
            Traceback (most recent call last):
                ...
            ValueError: Entry price must be positive, got 0.0
        """
        if price <= 0:
            raise ValueError(f"{name} must be positive, got {price}")
    
    def update_highest_price(self, current_price: float) -> None:
        """
        更新最高价 (用于追踪止损)
        
        当价格创新高时更新 highest_price，用于计算追踪止损价位。
        
        Args:
            current_price: 当前价格
        
        Example:
            >>> manager = StopLossManager()
            >>> manager.update_highest_price(100.0)
            >>> manager.highest_price
            100.0
            >>> manager.update_highest_price(110.0)  # 更新
            >>> manager.highest_price
            110.0
            >>> manager.update_highest_price(105.0)  # 不更新
            >>> manager.highest_price
            110.0
        """
        self._validate_price(current_price, "Current price")
        
        if self.highest_price is None or current_price > self.highest_price:
            self.highest_price = current_price
    
    def check_stop_loss(
        self,
        entry_price: float,
        current_price: float
    ) -> StopLossResult:
        """
        检查是否触发止损
        
        优先检查追踪止损 (如果 highest_price 已设置)，
        否则检查固定止损。
        
        Args:
            entry_price: 入场价格
            current_price: 当前价格
        
        Returns:
            StopLossResult: 包含是否触发、触发类型和触发价格
        
        Raises:
            ValueError: 当价格小于等于0时
        
        Example:
            >>> manager = StopLossManager(stop_loss_pct=0.05)
            >>> 
            >>> # 固定止损触发 (100 * 0.95 = 95, 当前价94)
            >>> result = manager.check_stop_loss(100.0, 94.0)
            >>> result.should_trigger
            True
            >>> result.trigger_type
            'fixed_stop'
            >>> 
            >>> # 未触发 (当前价96 > 95)
            >>> result = manager.check_stop_loss(100.0, 96.0)
            >>> result.should_trigger
            False
        """
        # 验证价格
        self._validate_price(entry_price, "Entry price")
        self._validate_price(current_price, "Current price")
        
        # 如果设置了最高价，优先检查追踪止损
        if self.highest_price is not None:
            trailing_stop_price = self.highest_price * (1 - self.trailing_stop_pct)
            if _float_le(current_price, trailing_stop_price):
                return StopLossResult(
                    should_trigger=True,
                    trigger_type='trailing_stop',
                    trigger_price=current_price
                )
        
        # 检查固定止损
        fixed_stop_price = entry_price * (1 - self.stop_loss_pct)
        if _float_le(current_price, fixed_stop_price):
            return StopLossResult(
                should_trigger=True,
                trigger_type='fixed_stop',
                trigger_price=current_price
            )
        
        # 未触发
        return StopLossResult(
            should_trigger=False,
            trigger_type='',
            trigger_price=0.0
        )
    
    def check_take_profit(
        self,
        entry_price: float,
        current_price: float
    ) -> StopLossResult:
        """
        检查是否触发止盈
        
        Args:
            entry_price: 入场价格
            current_price: 当前价格
        
        Returns:
            StopLossResult: 包含是否触发、触发类型和触发价格
        
        Raises:
            ValueError: 当价格小于等于0时
        
        Example:
            >>> manager = StopLossManager(take_profit_pct=0.10)
            >>> 
            >>> # 止盈触发 (100 * 1.10 = 110, 当前价110)
            >>> result = manager.check_take_profit(100.0, 110.0)
            >>> result.should_trigger
            True
            >>> result.trigger_type
            'fixed_take_profit'
            >>> 
            >>> # 未触发 (当前价109 < 110)
            >>> result = manager.check_take_profit(100.0, 109.0)
            >>> result.should_trigger
            False
        """
        # 验证价格
        self._validate_price(entry_price, "Entry price")
        self._validate_price(current_price, "Current price")
        
        # 检查固定止盈
        take_profit_price = entry_price * (1 + self.take_profit_pct)
        if _float_ge(current_price, take_profit_price):
            return StopLossResult(
                should_trigger=True,
                trigger_type='fixed_take_profit',
                trigger_price=current_price
            )
        
        # 未触发
        return StopLossResult(
            should_trigger=False,
            trigger_type='',
            trigger_price=0.0
        )
    
    def reset(self) -> None:
        """
        重置管理器状态
        
        清除 highest_price 记录，用于新的交易周期。
        
        Example:
            >>> manager = StopLossManager()
            >>> manager.update_highest_price(150.0)
            >>> manager.highest_price
            150.0
            >>> manager.reset()
            >>> manager.highest_price is None
            True
        """
        self.highest_price = None


# 便捷函数

def check_stop_loss(
    entry_price: float,
    current_price: float,
    highest_price: Optional[float] = None,
    stop_loss_pct: float = 0.05,
    trailing_stop_pct: float = 0.10
) -> StopLossResult:
    """
    便捷函数：检查是否触发止损
    
    快速检查止损条件，无需创建 StopLossManager 实例。
    
    Args:
        entry_price: 入场价格
        current_price: 当前价格
        highest_price: 最高价 (用于追踪止损，None表示不使用追踪止损)
        stop_loss_pct: 固定止损百分比
        trailing_stop_pct: 追踪止损百分比
    
    Returns:
        StopLossResult: 包含是否触发、触发类型和触发价格
    
    Example:
        >>> # 固定止损
        >>> result = check_stop_loss(100.0, 94.0, stop_loss_pct=0.05)
        >>> result.should_trigger
        True
        >>> 
        >>> # 追踪止损 (从120回落10%)
        >>> result = check_stop_loss(100.0, 108.0, highest_price=120.0, trailing_stop_pct=0.10)
        >>> result.should_trigger
        True
        >>> result.trigger_type
        'trailing_stop'
    """
    manager = StopLossManager(
        stop_loss_pct=stop_loss_pct,
        trailing_stop_pct=trailing_stop_pct
    )
    
    if highest_price is not None:
        manager.highest_price = highest_price
    
    return manager.check_stop_loss(entry_price, current_price)


def check_take_profit(
    entry_price: float,
    current_price: float,
    take_profit_pct: float = 0.10
) -> StopLossResult:
    """
    便捷函数：检查是否触发止盈
    
    快速检查止盈条件，无需创建 StopLossManager 实例。
    
    Args:
        entry_price: 入场价格
        current_price: 当前价格
        take_profit_pct: 止盈百分比
    
    Returns:
        StopLossResult: 包含是否触发、触发类型和触发价格
    
    Example:
        >>> result = check_take_profit(100.0, 110.0, take_profit_pct=0.10)
        >>> result.should_trigger
        True
        >>> result.trigger_type
        'fixed_take_profit'
    """
    manager = StopLossManager(take_profit_pct=take_profit_pct)
    return manager.check_take_profit(entry_price, current_price)
