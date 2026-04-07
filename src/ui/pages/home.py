"""
Home/Dashboard page component for Streamlit web interface.

Displays:
- Portfolio summary (cash, positions, total value) with real-time prices
- Key performance metrics
- Recent transactions
- Market overview
"""

import streamlit as st
from datetime import date, datetime
from typing import Dict, List, Optional

from config.settings import get_settings
from src.trading.paper_trader import PaperTrader
from src.performance.metrics import calculate_total_return, calculate_max_drawdown
from src.performance.report import generate_equity_curve, generate_drawdown_curve
from src.utils.logger import get_logger
from src.data.realtime_service import is_trading_hours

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


def get_position_prices(trader: PaperTrader) -> Dict[str, float]:
    """
    Get current prices for positions (realtime if available, else avg_cost).
    
    Args:
        trader: PaperTrader instance
        
    Returns:
        Dict mapping symbol to current price
    """
    prices = {}
    realtime_quotes = st.session_state.get("realtime_quotes", {})
    
    for symbol, position in trader.positions.items():
        if symbol in realtime_quotes and realtime_quotes[symbol].get("price", 0) > 0:
            prices[symbol] = realtime_quotes[symbol]["price"]
        else:
            prices[symbol] = position.avg_cost
    
    return prices


def show():
    """
    Display the home/dashboard page.
    
    Shows portfolio summary, performance metrics, and recent activity.
    """
    st.title("首页 - 系统概览")
    
    trader = get_trader()
    settings = get_settings()
    
    # Portfolio value summary
    st.subheader("资金概况")
    
    # Calculate portfolio metrics
    initial_capital = settings.capital.initial_capital
    current_cash = trader.cash
    
    # Get position values with realtime prices if available
    position_prices = get_position_prices(trader)
    total_portfolio_value = trader.get_portfolio_value(position_prices)
    
    # Calculate position market value
    position_market_value = sum(
        pos.shares * position_prices.get(symbol, pos.avg_cost)
        for symbol, pos in trader.positions.items()
    )
    
    # Create metrics in columns
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            label="初始资金",
            value=f"¥{initial_capital:.2f}",
            delta=None
        )
    
    with col2:
        st.metric(
            label="可用现金",
            value=f"¥{current_cash:.2f}",
            delta=f"{(current_cash - initial_capital) / initial_capital * 100:.1f}%" if current_cash != initial_capital else None
        )
    
    with col3:
        st.metric(
            label="持仓市值",
            value=f"¥{total_portfolio_value - current_cash:.2f}",
            delta=None
        )
    
    with col4:
        total_return = (total_portfolio_value - initial_capital) / initial_capital if initial_capital > 0 else 0
        st.metric(
            label="总资产",
            value=f"¥{total_portfolio_value:.2f}",
            delta=f"{total_return * 100:.1f}%",
            delta_color="normal"
        )
    
    st.markdown("---")
    
    # Performance summary
    st.subheader("绩效概览")
    
    # Get transaction history for performance calculation
    transactions = trader.get_transaction_history()
    
    if transactions:
        # Build equity curve from transactions
        portfolio_values = [initial_capital]
        dates = [transactions[-1]['date'] if transactions else date.today()]
        
        # Reconstruct portfolio values from transaction history
        running_value = initial_capital
        for txn in sorted(transactions, key=lambda x: x['date']):
            if txn['action'] == 'BUY':
                running_value -= txn['total_value']
            elif txn['action'] == 'SELL':
                running_value += txn['total_value']
            portfolio_values.append(running_value + sum(
                p.shares * p.avg_cost for p in trader.positions.values()
            ))
            dates.append(txn['date'])
        
        # Add current state
        portfolio_values.append(total_portfolio_value)
        dates.append(date.today())
        
        # Calculate metrics
        if len(portfolio_values) >= 2:
            total_return_pct = calculate_total_return(
                portfolio_values[0],
                portfolio_values[-1]
            )
            max_dd = calculate_max_drawdown(portfolio_values)
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric(
                    label="累计收益率",
                    value=f"{total_return_pct * 100:.2f}%",
                    delta_color="normal"
                )
            
            with col2:
                st.metric(
                    label="最大回撤",
                    value=f"{max_dd * 100:.2f}%",
                    delta_color="inverse"
                )
            
            with col3:
                st.metric(
                    label="交易次数",
                    value=f"{len(transactions)}笔",
                    delta=None
                )
            
            # Display equity curve
            st.markdown("---")
            st.subheader("资金曲线")
            
            if len(portfolio_values) >= 2:
                fig = generate_equity_curve(portfolio_values, dates)
                st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("暂无交易记录，请先进行模拟交易")
    
    st.markdown("---")
    
    # Current positions summary
    st.subheader("当前持仓")
    
    positions = trader.get_all_positions()
    
    if positions:
        # Display positions as a table
        position_data = []
        for pos in positions:
            position_data.append({
                "股票代码": pos.symbol,
                "持仓数量": pos.shares,
                "成本价": f"¥{pos.avg_cost:.2f}",
                "持仓市值": f"¥{pos.shares * pos.avg_cost:.2f}",
                "买入日期": pos.first_purchase_date.strftime("%Y-%m-%d")
            })
        
        st.dataframe(position_data, use_container_width=True)
    else:
        st.info("暂无持仓")
    
    st.markdown("---")
    
    # Recent transactions
    st.subheader("最近交易")
    
    recent_transactions = trader.get_transaction_history()
    # Limit to 10 most recent
    recent_transactions = recent_transactions[:10] if recent_transactions else []
    
    if recent_transactions:
        txn_data = []
        for txn in recent_transactions:
            action_color = "买入" if txn['action'] == 'BUY' else "卖出"
            txn_data.append({
                "日期": txn['date'].strftime("%Y-%m-%d") if isinstance(txn['date'], date) else str(txn['date']),
                "股票": txn['symbol'],
                "操作": action_color,
                "数量": txn['shares'],
                "价格": f"¥{txn['price']:.2f}",
                "金额": f"¥{txn['total_value']:.2f}"
            })
        
        st.dataframe(txn_data, use_container_width=True)
    else:
        st.info("暂无交易记录")
    
    # Quick actions
    st.markdown("---")
    st.subheader("快捷操作")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("刷新数据", use_container_width=True):
            trader.load_state()
            st.success("数据已刷新")
            st.rerun()
    
    with col2:
        if st.button("重置系统", use_container_width=True):
            if st.session_state.get("confirm_reset", False):
                st.session_state.trader = PaperTrader(
                    initial_capital=settings.capital.initial_capital,
                    db_path="data/quant.db"
                )
                st.session_state.confirm_reset = False
                st.success("系统已重置")
                st.rerun()
            else:
                st.session_state.confirm_reset = True
                st.warning("再次点击确认重置")
    
    with col3:
        if st.button("保存状态", use_container_width=True):
            trader.save_state()
            st.success("状态已保存")