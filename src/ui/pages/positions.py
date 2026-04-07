"""
Positions page component for Streamlit web interface.

Displays:
- Current positions with detailed information
- Position P&L calculation
- Transaction history
- Position management actions
"""

import streamlit as st
from datetime import date, datetime
from typing import Dict, List, Optional

from config.settings import get_settings
from src.trading.paper_trader import PaperTrader, Position, TPlusOneError, InsufficientSharesError, InsufficientCapitalError
from src.utils.exceptions import TradingError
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


def show():
    """
    Display the positions management page.
    
    Shows current holdings, P&L, and transaction history.
    """
    st.title("持仓管理")
    
    trader = get_trader()
    settings = get_settings()
    
    # Section 1: Current Positions
    st.header("当前持仓")
    
    positions = trader.get_all_positions()
    
    if positions:
        # Create detailed position table
        position_data = []
        for pos in positions:
            # Calculate P&L (using avg cost as reference price)
            market_price = pos.avg_cost  # Placeholder for real market price
            position_value = pos.shares * market_price
            cost_value = pos.shares * pos.avg_cost
            pnl = position_value - cost_value
            pnl_pct = (pnl / cost_value) * 100 if cost_value > 0 else 0
            
            position_data.append({
                "股票代码": pos.symbol,
                "持仓数量": f"{pos.shares}股",
                "成本价": f"¥{pos.avg_cost:.2f}",
                "市值": f"¥{position_value:.2f}",
                "盈亏": f"¥{pnl:.2f}",
                "盈亏率": f"{pnl_pct:.1f}%",
                "买入日期": pos.first_purchase_date.strftime("%Y-%m-%d"),
                "持有天数": (date.today() - pos.first_purchase_date).days
            })
        
        st.dataframe(position_data, use_container_width=True)
        
        # Position summary metrics
        total_position_value = sum(p.shares * p.avg_cost for p in positions)
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric(
                label="持仓总市值",
                value=f"¥{total_position_value:.2f}",
                delta=None
            )
        
        with col2:
            st.metric(
                label="持仓数量",
                value=f"{len(positions)}只",
                delta=None
            )
        
        with col3:
            avg_position = total_position_value / len(positions) if positions else 0
            st.metric(
                label="平均持仓",
                value=f"¥{avg_position:.2f}",
                delta=None
            )
    else:
        st.info("暂无持仓，请在信号页面查看推荐股票并执行交易")
    
    st.markdown("---")
    
    # Section 2: Manual Trading
    st.header("模拟交易")
    
    # Create tabs for buy and sell
    tab1, tab2 = st.tabs(["买入", "卖出"])
    
    with tab1:
        st.subheader("买入股票")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            buy_symbol = st.text_input(
                "股票代码",
                value="000001",
                max_chars=6,
                help="输入6位股票代码，如000001"
            )
        
        with col2:
            buy_price = st.number_input(
                "买入价格",
                min_value=0.01,
                max_value=1000.0,
                value=10.0,
                step=0.01,
                format="%.2f",
                help="每股买入价格"
            )
        
        with col3:
            # Calculate max shares based on available cash
            max_shares = int(trader.cash / buy_price / 100) * 100
            buy_shares = st.number_input(
                "买入数量",
                min_value=100,
                max_value=max(100, max_shares),
                value=min(100, max_shares) if max_shares >= 100 else 100,
                step=100,
                help="必须为100股的整数倍"
            )
        
        buy_date = st.date_input(
            "交易日期",
            value=date.today(),
            help="买入日期"
        )
        
        # Calculate total cost
        buy_cost = buy_shares * buy_price
        
        st.write(f"预估成本: ¥{buy_cost:.2f}")
        
        if buy_cost > trader.cash:
            st.error(f"资金不足! 需要 ¥{buy_cost:.2f}, 可用 ¥{trader.cash:.2f}")
        else:
            if st.button("执行买入", type="primary", use_container_width=True):
                try:
                    trader.buy(
                        symbol=buy_symbol,
                        shares=buy_shares,
                        price=buy_price,
                        trade_date=buy_date
                    )
                    trader.save_state()
                    st.success(f"买入成功! {buy_symbol} {buy_shares}股 @ ¥{buy_price:.2f}")
                    st.rerun()
                except TradingError as e:
                    st.error(f"买入失败: {e}")
    
    with tab2:
        st.subheader("卖出股票")
        
        positions = trader.get_all_positions()
        
        if positions:
            col1, col2, col3 = st.columns(3)
            
            with col1:
                sell_symbol = st.selectbox(
                    "股票代码",
                    options=[p.symbol for p in positions],
                    help="选择要卖出的持仓股票"
                )
            
            with col2:
                sell_price = st.number_input(
                    "卖出价格",
                    min_value=0.01,
                    max_value=1000.0,
                    value=10.0,
                    step=0.01,
                    format="%.2f",
                    help="每股卖出价格"
                )
            
            with col3:
                # Get current position
                current_position = trader.get_position(sell_symbol)
                max_sell = current_position.shares if current_position else 0
                
                sell_shares = st.number_input(
                    "卖出数量",
                    min_value=100,
                    max_value=max(100, max_sell),
                    value=min(100, max_sell) if max_sell >= 100 else 100,
                    step=100,
                    help="必须为100股的整数倍，且不超过持仓数量"
                )
            
            sell_date = st.date_input(
                "交易日期",
                value=date.today(),
                help="卖出日期"
            )
            
            # Calculate total value
            sell_value = sell_shares * sell_price
            
            st.write(f"预估收入: ¥{sell_value:.2f}")
            
            # T+1 warning
            if current_position and current_position.first_purchase_date == sell_date:
                st.warning("⚠️ 注意: A股T+1规则，当天买入的股票不能在当天卖出")
            
            if st.button("执行卖出", type="primary", use_container_width=True):
                try:
                    trader.sell(
                        symbol=sell_symbol,
                        shares=sell_shares,
                        price=sell_price,
                        trade_date=sell_date
                    )
                    trader.save_state()
                    st.success(f"卖出成功! {sell_symbol} {sell_shares}股 @ ¥{sell_price:.2f}")
                    st.rerun()
                except TPlusOneError as e:
                    st.error(f"T+1限制: {e}")
                except InsufficientSharesError as e:
                    st.error(f"持仓不足: {e}")
                except TradingError as e:
                    st.error(f"卖出失败: {e}")
        else:
            st.info("暂无持仓，无法卖出")
    
    st.markdown("---")
    
    # Section 3: Transaction History
    st.header("交易记录")
    
    # Filters
    col1, col2, col3 = st.columns(3)
    
    with col1:
        symbol_filter = st.text_input(
            "股票代码筛选",
            value="",
            help="输入股票代码进行筛选，空表示全部"
        )
    
    with col2:
        action_filter = st.selectbox(
            "操作类型",
            options=["全部", "买入", "卖出"],
            index=0
        )
    
    with col3:
        days_filter = st.selectbox(
            "时间范围",
            options=["全部", "近7天", "近30天", "近90天"],
            index=0
        )
    
    # Apply filters
    start_date = None
    end_date = date.today()
    
    if days_filter == "近7天":
        start_date = date.today() - __import__('datetime').timedelta(days=7)
    elif days_filter == "近30天":
        start_date = date.today() - __import__('datetime').timedelta(days=30)
    elif days_filter == "近90天":
        start_date = date.today() - __import__('datetime').timedelta(days=90)
    
    action = None
    if action_filter == "买入":
        action = "BUY"
    elif action_filter == "卖出":
        action = "SELL"
    
    # Get filtered transactions
    transactions = trader.get_transaction_history(
        symbol=symbol_filter if symbol_filter else None,
        start_date=start_date,
        end_date=end_date
    )
    
    # Filter by action if specified
    if action:
        transactions = [t for t in transactions if t['action'] == action]
    
    if transactions:
        txn_data = []
        for txn in transactions:
            txn_data.append({
                "日期": txn['date'].strftime("%Y-%m-%d") if isinstance(txn['date'], date) else str(txn['date']),
                "股票": txn['symbol'],
                "操作": "买入" if txn['action'] == "BUY" else "卖出",
                "数量": f"{txn['shares']}股",
                "价格": f"¥{txn['price']:.2f}",
                "金额": f"¥{txn['total_value']:.2f}",
                "记录时间": txn['created_at'].strftime("%H:%M:%S") if isinstance(txn['created_at'], datetime) else ""
            })
        
        st.dataframe(txn_data, use_container_width=True)
        
        # Transaction statistics
        buy_count = sum(1 for t in transactions if t['action'] == 'BUY')
        sell_count = sum(1 for t in transactions if t['action'] == 'SELL')
        total_buy_value = sum(t['total_value'] for t in transactions if t['action'] == 'BUY')
        total_sell_value = sum(t['total_value'] for t in transactions if t['action'] == 'SELL')
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("买入次数", f"{buy_count}笔")
        
        with col2:
            st.metric("卖出次数", f"{sell_count}笔")
        
        with col3:
            st.metric("买入总额", f"¥{total_buy_value:.2f}")
        
        with col4:
            st.metric("卖出总额", f"¥{total_sell_value:.2f}")
    else:
        st.info("暂无符合条件的交易记录")