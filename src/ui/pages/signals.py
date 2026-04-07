"""
Signals page component for Streamlit web interface.

Displays:
- Strategy signals (BUY/SELL/HOLD)
- Stock pool recommendations
- Signal history and analysis
"""

import streamlit as st
from datetime import date, datetime
from typing import Dict, List, Optional

import pandas as pd
import numpy as np

from config.settings import get_settings
from src.strategies.signal import Signal, get_signal_priority, signal_to_string
from src.trading.paper_trader import PaperTrader
from src.utils.logger import get_logger

logger = get_logger(__name__)


def get_trader() -> PaperTrader:
    """
    Get or create PaperTrader instance from session state.
    
    Returns:
        PaperTrader instance
    """
    settings = get_settings()
    
    if "trader" not in st.session_state:
        trader = PaperTrader(
            initial_capital=settings.capital.initial_capital,
            db_path="data/quant.db"
        )
        try:
            trader.load_state()
        except Exception as e:
            logger.info(f"No existing state found, starting fresh: {e}")
        
        st.session_state.trader = trader
    
    return st.session_state.trader


def generate_mock_stock_pool() -> pd.DataFrame:
    """
    Generate mock stock pool data for demonstration.
    
    In a real system, this would come from the screening module.
    
    Returns:
        DataFrame with stock pool data
    """
    # Mock data for demonstration
    stocks = [
        {"symbol": "000001", "name": "平安银行", "score": 85.5, "signal": Signal.BUY, "price": 12.5, "change": 2.3},
        {"symbol": "000002", "name": "万科A", "score": 78.2, "signal": Signal.HOLD, "price": 8.5, "change": -0.5},
        {"symbol": "600036", "name": "招商银行", "score": 92.1, "signal": Signal.BUY, "price": 35.2, "change": 1.8},
        {"symbol": "600519", "name": "贵州茅台", "score": 65.3, "signal": Signal.HOLD, "price": 1800.0, "change": 0.0},
        {"symbol": "000858", "name": "五粮液", "score": 72.4, "signal": Signal.SELL, "price": 150.0, "change": -1.2},
        {"symbol": "601318", "name": "中国平安", "score": 88.9, "signal": Signal.BUY, "price": 45.0, "change": 3.5},
        {"symbol": "600000", "name": "浦发银行", "score": 70.1, "signal": Signal.HOLD, "price": 9.0, "change": 0.5},
        {"symbol": "000651", "name": "格力电器", "score": 75.6, "signal": Signal.BUY, "price": 32.0, "change": 2.0},
        {"symbol": "600887", "name": "伊利股份", "score": 82.3, "signal": Signal.BUY, "price": 28.5, "change": 1.5},
        {"symbol": "002415", "name": "海康威视", "score": 68.9, "signal": Signal.HOLD, "price": 25.0, "change": -0.8},
    ]
    
    return pd.DataFrame(stocks)


def show():
    """
    Display the signals and stock pool page.
    
    Shows strategy signals, stock recommendations, and signal history.
    """
    st.title("信号与股票池")
    
    trader = get_trader()
    settings = get_settings()
    
    # Section 1: Current Signals Overview
    st.header("信号概览")
    
    # Signal statistics (mock for demonstration)
    signal_counts = {
        Signal.BUY: 4,
        Signal.SELL: 1,
        Signal.HOLD: 5,
        Signal.STOP_LOSS: 0,
        Signal.TAKE_PROFIT: 0
    }
    
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric(
            label="买入信号",
            value=signal_counts[Signal.BUY],
            delta=None
        )
    
    with col2:
        st.metric(
            label="卖出信号",
            value=signal_counts[Signal.SELL],
            delta=None
        )
    
    with col3:
        st.metric(
            label="持有信号",
            value=signal_counts[Signal.HOLD],
            delta=None
        )
    
    with col4:
        st.metric(
            label="止损信号",
            value=signal_counts[Signal.STOP_LOSS],
            delta=None
        )
    
    with col5:
        st.metric(
            label="止盈信号",
            value=signal_counts[Signal.TAKE_PROFIT],
            delta=None
        )
    
    st.markdown("---")
    
    # Section 2: Signal Priority Explanation
    st.header("信号优先级")
    
    st.info("""
    **信号优先级规则** (从高到低):
    1. **止损信号 (STOP_LOSS)** - 风险管理信号，立即执行
    2. **止盈信号 (TAKE_PROFIT)** - 利润保护信号
    3. **卖出信号 (SELL)** - 正常卖出信号
    4. **买入信号 (BUY)** - 正常买入信号
    5. **持有信号 (HOLD)** - 默认信号，不执行操作
    """)
    
    # Priority visualization
    priorities = [
        ("止损信号", Signal.STOP_LOSS, 100, "#DC2626"),
        ("止盈信号", Signal.TAKE_PROFIT, 90, "#F59E0B"),
        ("卖出信号", Signal.SELL, 70, "#EF4444"),
        ("买入信号", Signal.BUY, 50, "#16A34A"),
        ("持有信号", Signal.HOLD, 10, "#6B7280"),
    ]
    
    for name, signal, priority, color in priorities:
        st.markdown(
            f"<div style='background-color: {color}; padding: 8px 16px; border-radius: 4px; color: white; font-weight: 500;'>"
            f"{name} (优先级: {priority})"
            f"</div>",
            unsafe_allow_html=True
        )
    
    st.markdown("---")
    
    # Section 3: Stock Pool Recommendations
    st.header("股票池推荐")
    
    # Strategy selection
    strategy = st.selectbox(
        "选择策略",
        options=["双均线策略", "布林带策略", "网格交易策略", "综合评分"],
        index=0,
        help="选择不同的策略查看推荐股票"
    )
    
    # Generate stock pool
    stock_pool = generate_mock_stock_pool()
    
    # Display stock pool
    st.subheader(f"Top-10 推荐股票 ({strategy})")
    
    # Filter by signal
    signal_filter = st.multiselect(
        "信号筛选",
        options=["买入", "卖出", "持有"],
        default=["买入", "持有"],
        help="选择要显示的信号类型"
    )
    
    # Apply filter
    signal_map = {"买入": Signal.BUY, "卖出": Signal.SELL, "持有": Signal.HOLD}
    filtered_signals = [signal_map[s] for s in signal_filter]
    filtered_pool = stock_pool[stock_pool['signal'].isin(filtered_signals)]
    
    # Display filtered stock pool
    if not filtered_pool.empty:
        # Sort by score descending
        filtered_pool = filtered_pool.sort_values('score', ascending=False)
        
        pool_data = []
        for _, row in filtered_pool.iterrows():
            row_signal = Signal(row['signal'])  # Explicit cast to Signal
            signal_name = signal_to_string(row_signal)
            signal_color = "#16A34A" if row_signal == Signal.BUY else "#EF4444" if row_signal == Signal.SELL else "#6B7280"
            
            pool_data.append({
                "股票代码": row['symbol'],
                "股票名称": row['name'],
                "综合评分": f"{row['score']:.1f}",
                "信号": signal_name,
                "当前价格": f"¥{row['price']:.2f}",
                "涨跌幅": f"{row['change']:+.1f}%",
                "优先级": get_signal_priority(row_signal)
            })
        
        st.dataframe(pool_data, use_container_width=True)
        
        # Quick trade action
        st.subheader("快速交易")
        
        selected_stock = st.selectbox(
            "选择股票",
            options=[f"{row['symbol']} - {row['name']}" for _, row in filtered_pool.iterrows()],
            help="选择要交易的股票"
        )
        
        if selected_stock:
            symbol = selected_stock.split(" - ")[0]
            stock_info = stock_pool[stock_pool['symbol'] == symbol].iloc[0]
            stock_signal = Signal(stock_info['signal'])  # Explicit cast
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric("推荐价格", f"¥{stock_info['price']:.2f}")
            
            with col2:
                st.metric("推荐信号", signal_to_string(stock_signal))
            
            with col3:
                st.metric("综合评分", f"{stock_info['score']:.1f}")
            
            # Trade action
            if stock_signal == Signal.BUY:
                if st.button(f"买入 {symbol}", type="primary", use_container_width=True):
                    st.success(f"建议买入 {symbol}，价格 ¥{stock_info['price']:.2f}")
                    # In real implementation, this would trigger a buy order
            elif stock_signal == Signal.SELL:
                # Check if position exists
                position = trader.get_position(symbol)
                if position:
                    if st.button(f"卖出 {symbol}", type="primary", use_container_width=True):
                        st.success(f"建议卖出 {symbol}，价格 ¥{stock_info['price']:.2f}")
                else:
                    st.info(f"当前无 {symbol} 持仓")
    else:
        st.info("暂无符合条件的推荐股票")
    
    st.markdown("---")
    
    # Section 4: Signal History (Mock for demonstration)
    st.header("信号历史")
    
    # Generate mock signal history
    signal_history = [
        {"date": "2024-01-15", "symbol": "000001", "strategy": "双均线", "signal": Signal.BUY, "price": 12.0, "executed": True},
        {"date": "2024-01-15", "symbol": "600036", "strategy": "布林带", "signal": Signal.BUY, "price": 34.0, "executed": True},
        {"date": "2024-01-16", "symbol": "000002", "strategy": "双均线", "signal": Signal.HOLD, "price": 8.5, "executed": False},
        {"date": "2024-01-17", "symbol": "000858", "strategy": "布林带", "signal": Signal.SELL, "price": 152.0, "executed": True},
        {"date": "2024-01-18", "symbol": "601318", "strategy": "网格交易", "signal": Signal.BUY, "price": 44.0, "executed": True},
    ]
    
    history_data = []
    for hist in signal_history:
        signal_name = signal_to_string(hist['signal'])
        executed = "已执行" if hist['executed'] else "未执行"
        
        history_data.append({
            "日期": hist['date'],
            "股票": hist['symbol'],
            "策略": hist['strategy'],
            "信号": signal_name,
            "价格": f"¥{hist['price']:.2f}",
            "执行状态": executed
        })
    
    st.dataframe(history_data, use_container_width=True)
    
    st.markdown("---")
    
    # Section 5: Current Position Signals
    st.header("持仓信号分析")
    
    positions = trader.get_all_positions()
    
    if positions:
        position_signals = []
        for pos in positions:
            # Mock signal analysis for each position
            mock_signal = Signal.HOLD  # Default
            if pos.avg_cost > 15.0:  # High cost position
                mock_signal = Signal.HOLD
            
            position_signals.append({
                "股票代码": pos.symbol,
                "持仓数量": f"{pos.shares}股",
                "成本价": f"¥{pos.avg_cost:.2f}",
                "当前信号": signal_to_string(mock_signal),
                "建议操作": "持有观望" if mock_signal == Signal.HOLD else "建议买入" if mock_signal == Signal.BUY else "建议卖出"
            })
        
        st.dataframe(position_signals, use_container_width=True)
    else:
        st.info("暂无持仓，无法分析信号")
    
    # Risk management signals
    st.subheader("风控信号检查")
    
    risk_settings = settings.risk
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric(
            label="止损阈值",
            value=f"{risk_settings.stop_loss_pct * 100:.0f}%",
            delta=None
        )
    
    with col2:
        st.metric(
            label="止盈阈值",
            value=f"{risk_settings.take_profit_pct * 100:.0f}%",
            delta=None
        )
    
    with col3:
        st.metric(
            label="最大回撤",
            value=f"{risk_settings.max_drawdown_pct * 100:.0f}%",
            delta=None
        )
    
    st.info("""
    **风控规则说明**:
    - 当持仓亏损达到止损阈值时，系统将生成止损信号
    - 当持仓盈利达到止盈阈值时，系统将生成止盈信号
    - 当组合回撤超过最大回撤阈值时，触发熔断机制
    """)