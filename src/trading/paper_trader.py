"""
Paper trading engine for A-share quantitative trading system.

This module provides simulated trading functionality with:
- Position tracking and management
- T+1 constraint enforcement (cannot sell on same day as purchase)
- SQLite persistence for state recovery
- A-share trading constraints (100-share minimum lot size)

A 股模拟交易引擎
提供模拟交易功能，包括持仓跟踪、T+1 约束、SQLite 持久化和 A 股交易约束。
"""

import os
from datetime import date, datetime
from typing import Optional, Dict, List
from dataclasses import dataclass, field
from sqlalchemy import create_engine, Column, Integer, String, Float, Date, DateTime, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session, sessionmaker
from sqlalchemy.orm import relationship

from config.settings import get_settings
from src.utils.exceptions import TradingError
from src.utils.logger import get_logger


# Initialize logger
logger = get_logger(__name__)


# ============================================================================
# Custom Exceptions
# ============================================================================

class TPlusOneError(TradingError):
    """
    Exception raised when attempting to sell shares before T+1 day.
    
    A 股 T+1 约束：当天买入的股票不能在当天卖出。
    """
    pass


class InsufficientSharesError(TradingError):
    """
    Exception raised when attempting to sell more shares than available.
    
    卖出股份不足错误。
    """
    pass


class InsufficientCapitalError(TradingError):
    """
    Exception raised when attempting to buy with insufficient capital.
    
    买入资金不足错误。
    """
    pass


# ============================================================================
# ORM Models for Database
# ============================================================================

class Base(DeclarativeBase):
    """Declarative base class for ORM models."""
    pass


class PositionModel(Base):
    """
    Position database model - stores current holdings.
    
    持仓数据库模型 - 存储当前持仓信息。
    """
    __tablename__ = "positions"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(10), unique=True, nullable=False, comment="Stock symbol")
    shares: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="Number of shares")
    avg_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, comment="Average cost per share")
    first_purchase_date: Mapped[date] = mapped_column(Date, nullable=False, comment="First purchase date")
    last_updated: Mapped[datetime] = mapped_column(DateTime, nullable=False, comment="Last update timestamp")
    
    def __repr__(self) -> str:
        return f"<Position(symbol={self.symbol}, shares={self.shares}, avg_cost={self.avg_cost})>"


class TransactionModel(Base):
    """
    Transaction database model - stores trading history.
    
    交易记录数据库模型 - 存储交易历史。
    """
    __tablename__ = "transactions"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    trade_date: Mapped[date] = mapped_column('date', Date, nullable=False, comment="Trade date")
    symbol: Mapped[str] = mapped_column(String(10), nullable=False, comment="Stock symbol")
    action: Mapped[str] = mapped_column(String(10), nullable=False, comment="BUY or SELL")
    shares: Mapped[int] = mapped_column(Integer, nullable=False, comment="Number of shares")
    price: Mapped[float] = mapped_column(Float, nullable=False, comment="Price per share")
    total_value: Mapped[float] = mapped_column(Float, nullable=False, comment="Total transaction value")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, comment="Record creation timestamp")
    
    def __repr__(self) -> str:
        return f"<Transaction(date={self.trade_date}, symbol={self.symbol}, action={self.action}, shares={self.shares})>"


# ============================================================================
# Position Dataclass
# ============================================================================

@dataclass
class Position:
    """
    Position dataclass for tracking holdings.
    
    持仓数据类，用于跟踪持仓信息。
    
    Attributes:
        symbol: Stock symbol (6-digit code)
        shares: Number of shares held
        avg_cost: Average cost per share
        first_purchase_date: Date of first purchase (for T+1 tracking)
    """
    symbol: str
    shares: int
    avg_cost: float
    first_purchase_date: date
    
    def get_value(self, current_price: float) -> float:
        """
        Calculate current position value.
        
        计算持仓当前价值。
        
        Args:
            current_price: Current market price
            
        Returns:
            Position value (shares × current_price)
        """
        if current_price < 0:
            raise TradingError("Price cannot be negative", {"price": current_price})
        return self.shares * current_price
    
    def add_shares(self, shares: int, price: float, purchase_date: date):
        """
        Add shares to position and update average cost.
        
        加仓并更新平均成本。
        
        Args:
            shares: Number of shares to add
            price: Price per share
            purchase_date: Date of purchase
        """
        total_cost = (self.shares * self.avg_cost) + (shares * price)
        self.shares += shares
        if self.shares > 0:
            self.avg_cost = total_cost / self.shares
        self.first_purchase_date = min(self.first_purchase_date, purchase_date)
    
    def reduce_shares(self, shares: int):
        """
        Reduce shares in position.
        
        减仓。
        
        Args:
            shares: Number of shares to reduce
            
        Raises:
            ValueError: If reduction would result in negative shares
        """
        if self.shares < shares:
            raise ValueError(f"Cannot reduce {shares} shares from position with {self.shares} shares")
        self.shares -= shares


# ============================================================================
# Paper Trader
# ============================================================================

class PaperTrader:
    """
    Paper trading engine for simulated trading.
    
    模拟交易引擎，支持模拟交易功能。
    
    Features:
        - Position tracking with average cost calculation
        - T+1 constraint (cannot sell same-day purchases)
        - A-share constraints (100-share minimum lot)
        - SQLite persistence for state recovery
        
    Attributes:
        cash: Available cash balance
        positions: Dictionary of current positions by symbol
        db_path: Path to SQLite database file
    """
    
    # A-share trading constraints
    ROUND_LOT_SIZE = 100  # Minimum trade size (1 lot = 100 shares)
    
    def __init__(self, initial_capital: float = 5000.0, db_path: str = "data/quant.db"):
        """
        Initialize the paper trader.
        
        初始化模拟交易引擎。
        
        Args:
            initial_capital: Starting cash balance (default from settings)
            db_path: Path to SQLite database for persistence
        """
        self.cash = initial_capital
        self.positions: Dict[str, Position] = {}
        self.db_path = db_path
        self._engine = None
        self._session_factory = None
        
        # Ensure data directory exists
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
    
    def _dispose_engine(self):
        """Dispose of database engine to release file locks."""
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None
            self._session_factory = None
            logger.debug("Database engine disposed")
    
    def _get_engine(self):
        """Get or create database engine."""
        if self._engine is None:
            self._engine = create_engine(
                f"sqlite:///{self.db_path}",
                echo=False,
                connect_args={"check_same_thread": False}
            )
            Base.metadata.create_all(self._engine)
            logger.debug(f"Database engine created: {self.db_path}")
        return self._engine
    
    def _get_session_factory(self):
        """Get or create session factory."""
        if self._session_factory is None:
            engine = self._get_engine()
            self._session_factory = sessionmaker(bind=engine)
        return self._session_factory
    
    def buy(self, symbol: str, shares: int, price: float, trade_date: date):
        """
        Execute a buy order.
        
        执行买入订单。
        
        Args:
            symbol: Stock symbol (6-digit code)
            shares: Number of shares to buy
            price: Price per share
            trade_date: Trade date
            
        Raises:
            TradingError: If shares not multiple of 100, price invalid, or insufficient capital
        """
        # Validate inputs
        if price <= 0:
            raise TradingError("Price must be greater than zero", {"price": price, "symbol": symbol})
        
        # Check A-share constraints
        if shares < self.ROUND_LOT_SIZE:
            raise TradingError(
                f"Minimum order size is {self.ROUND_LOT_SIZE} shares (1 lot)",
                {"shares": shares, "symbol": symbol}
            )
        
        if shares % self.ROUND_LOT_SIZE != 0:
            raise TradingError(
                f"Order size must be multiple of {self.ROUND_LOT_SIZE}",
                {"shares": shares, "symbol": symbol}
            )
        
        # Check capital
        total_cost = shares * price
        if total_cost > self.cash:
            raise InsufficientCapitalError(
                f"Insufficient capital: need {total_cost}, have {self.cash}",
                {"required": total_cost, "available": self.cash, "symbol": symbol}
            )
        
        # Execute buy
        self.cash -= total_cost
        
        # Update or create position
        if symbol in self.positions:
            position = self.positions[symbol]
            position.add_shares(shares, price, trade_date)
        else:
            self.positions[symbol] = Position(
                symbol=symbol,
                shares=shares,
                avg_cost=price,
                first_purchase_date=trade_date
            )
        
        # Record transaction
        self._record_transaction(
            date=trade_date,
            symbol=symbol,
            action="BUY",
            shares=shares,
            price=price,
            total_value=total_cost
        )
        
        logger.info(
            f"PaperTrader BUY: {symbol} {shares} shares @ {price}, "
            f"total={total_cost}, cash={self.cash}"
        )
    
    def sell(self, symbol: str, shares: int, price: float, trade_date: date):
        """
        Execute a sell order with T+1 constraint.
        
        执行卖出订单（受 T+1 约束）。
        
        Args:
            symbol: Stock symbol (6-digit code)
            shares: Number of shares to sell
            price: Price per share
            trade_date: Trade date
            
        Raises:
            TPlusOneError: If attempting to sell shares bought on same day
            InsufficientSharesError: If insufficient shares in position
            TradingError: If price invalid or symbol not in portfolio
        """
        # Validate inputs
        if symbol not in self.positions:
            raise InsufficientSharesError(
                f"No position for symbol {symbol}",
                {"symbol": symbol}
            )
        
        if price <= 0:
            raise TradingError("Price must be greater than zero", {"price": price, "symbol": symbol})
        
        position = self.positions[symbol]
        
        # Check T+1 constraint
        if position.first_purchase_date == trade_date:
            raise TPlusOneError(
                f"Cannot sell {symbol}: shares purchased today ({trade_date}), T+1 constraint applies",
                {"symbol": symbol, "trade_date": trade_date, "first_purchase_date": position.first_purchase_date}
            )
        
        # Check sufficient shares
        if position.shares < shares:
            raise InsufficientSharesError(
                f"Insufficient shares: have {position.shares}, trying to sell {shares}",
                {"symbol": symbol, "available": position.shares, "requested": shares}
            )
        
        # Check A-share constraints
        if shares < self.ROUND_LOT_SIZE:
            raise TradingError(
                f"Minimum order size is {self.ROUND_LOT_SIZE} shares (1 lot)",
                {"shares": shares, "symbol": symbol}
            )
        
        if shares % self.ROUND_LOT_SIZE != 0:
            raise TradingError(
                f"Order size must be multiple of {self.ROUND_LOT_SIZE}",
                {"shares": shares, "symbol": symbol}
            )
        
        # Execute sell
        total_value = shares * price
        self.cash += total_value
        
        # Update position
        position.reduce_shares(shares)
        
        # Remove position if empty
        if position.shares == 0:
            del self.positions[symbol]
        
        # Record transaction
        self._record_transaction(
            date=trade_date,
            symbol=symbol,
            action="SELL",
            shares=shares,
            price=price,
            total_value=total_value
        )
        
        logger.info(
            f"PaperTrader SELL: {symbol} {shares} shares @ {price}, "
            f"total={total_value}, cash={self.cash}"
        )
    
    def _record_transaction(self, date: date, symbol: str, action: str, 
                           shares: int, price: float, total_value: float):
        """
        Record a transaction in memory (will be persisted with save_state).
        
        记录交易到内存（通过 save_state 持久化）。
        
        Args:
            date: Trade date
            symbol: Stock symbol
            action: "BUY" or "SELL"
            shares: Number of shares
            price: Price per share
            total_value: Total transaction value
        """
        try:
            session_factory = self._get_session_factory()
            with session_factory() as session:
                transaction = TransactionModel(
                    trade_date=date,
                    symbol=symbol,
                    action=action,
                    shares=shares,
                    price=price,
                    total_value=total_value,
                    created_at=datetime.now()
                )
                session.add(transaction)
                session.commit()
                logger.debug(f"Transaction recorded: {action} {symbol} {shares} shares")
                
                # Dispose engine to release file lock
                self._dispose_engine()
        except Exception as e:
            logger.error(f"Failed to record transaction: {e}")
            # Don't fail the trade, just log the error
    
    def get_position(self, symbol: str) -> Optional[Position]:
        """
        Get current position for a symbol.
        
        获取某股票的当前持仓。
        
        Args:
            symbol: Stock symbol
            
        Returns:
            Position object if exists, None otherwise
        """
        return self.positions.get(symbol)
    
    def get_all_positions(self) -> List[Position]:
        """
        Get all current positions.
        
        获取所有当前持仓。
        
        Returns:
            List of Position objects
        """
        return list(self.positions.values())
    
    def get_portfolio_value(self, current_prices: Optional[Dict[str, float]] = None) -> float:
        """
        Calculate total portfolio value.
        
        计算组合总价值。
        
        Args:
            current_prices: Optional dict of current market prices by symbol.
                           If not provided, uses average cost as fallback.
                           
        Returns:
            Total portfolio value (cash + position values)
        """
        # Start with cash
        total_value = self.cash
        
        # Add position values
        for symbol, position in self.positions.items():
            if current_prices and symbol in current_prices:
                price = current_prices[symbol]
            else:
                # Fallback to average cost if no current price
                price = position.avg_cost
            
            total_value += position.get_value(price)
        
        return total_value
    
    def save_state(self):
        """
        Persist current state to SQLite database.
        
        将当前状态持久化到 SQLite 数据库。
        """
        try:
            session_factory = self._get_session_factory()
            with session_factory() as session:
                # Clear existing positions and reload
                session.query(PositionModel).delete()
                
                # Save all positions
                for symbol, position in self.positions.items():
                    position_model = PositionModel(
                        symbol=symbol,
                        shares=position.shares,
                        avg_cost=position.avg_cost,
                        first_purchase_date=position.first_purchase_date,
                        last_updated=datetime.now()
                    )
                    session.add(position_model)
                
                session.commit()
                logger.info(f"PaperTrader state saved: {len(self.positions)} positions, cash={self.cash}")
                
                # Dispose engine to release file lock
                self._dispose_engine()
                
        except Exception as e:
            logger.error(f"Failed to save state: {e}")
            raise TradingError("Failed to save state", {"error": str(e)})
    
    def load_state(self):
        """
        Restore state from SQLite database.
        
        从 SQLite 数据库恢复状态。
        """
        try:
            session_factory = self._get_session_factory()
            with session_factory() as session:
                # Clear current positions
                self.positions.clear()
                
                # Load positions from database
                positions = session.query(PositionModel).all()
                for position_model in positions:
                    self.positions[position_model.symbol] = Position(
                        symbol=position_model.symbol,
                        shares=position_model.shares,
                        avg_cost=position_model.avg_cost,
                        first_purchase_date=position_model.first_purchase_date
                    )
                
                logger.info(f"PaperTrader state loaded: {len(self.positions)} positions, cash={self.cash}")
                
                # Dispose engine to release file lock
                self._dispose_engine()
                
        except Exception as e:
            logger.error(f"Failed to load state: {e}")
            raise TradingError("Failed to load state", {"error": str(e)})
    
    def get_transaction_history(self, symbol: Optional[str] = None, 
                               start_date: Optional[date] = None,
                               end_date: Optional[date] = None) -> List[dict]:
        """
        Get transaction history with optional filters.
        
        获取交易历史（支持筛选）。
        
        Args:
            symbol: Filter by stock symbol
            start_date: Filter by start date (inclusive)
            end_date: Filter by end date (inclusive)
            
        Returns:
            List of transaction records as dictionaries
        """
        try:
            session_factory = self._get_session_factory()
            with session_factory() as session:
                query = session.query(TransactionModel)
                
                if symbol:
                    query = query.filter(TransactionModel.symbol == symbol)
                if start_date:
                    query = query.filter(TransactionModel.trade_date >= start_date)
                if end_date:
                    query = query.filter(TransactionModel.trade_date <= end_date)
                
                transactions = query.order_by(TransactionModel.trade_date.desc()).all()
                
                return [
                    {
                        "id": t.id,
                        "date": t.trade_date,
                        "symbol": t.symbol,
                        "action": t.action,
                        "shares": t.shares,
                        "price": t.price,
                        "total_value": t.total_value,
                        "created_at": t.created_at
                    }
                    for t in transactions
                ]
                
        except Exception as e:
            logger.error(f"Failed to get transaction history: {e}")
            return []
