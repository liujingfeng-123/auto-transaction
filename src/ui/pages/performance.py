"""
Performance page component for Streamlit web interface.

Displays:
- Equity curve chart
- Drawdown curve chart
- Performance metrics
- Trade analysis
"""

import streamlit as st
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional

import pandas as pd
import numpy as np

from config.settings import get_settings
from src.trading.paper_trader import PaperTrader
from src.performance.metrics import (
    calculate_all_metrics,
    calculate_total_return,
    calculate_annualized_return,
    calculate_max_drawdown,
    calculate_sharpe_ratio,
    calculate_sortino_ratio,
    calculate_calmar_ratio,
    calculate_win_rate,
    calculate_profit_factor
)
from src.performance.report import (
    generate_equity_curve,
    generate_drawdown_curve,
    BacktestReport
)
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


def generate_mock_performance_data(initial_capital: float) -> Dict:
    """
    Generate mock performance data for demonstration.
    
    In a real system, this would come from actual trading history.
    
    Args:
        initial_capital: Initial capital amount
    
    Returns:
        Dictionary containing portfolio_values, dates, and trades
    """
    # Generate mock equity curve (180 trading days)
    days = 180
    dates = [date.today() - timedelta(days=i) for i in range(days)][::-1]
    
    # Simulate a moderately successful strategy
    np.random.seed(42)
    
    # Daily returns with slight positive drift (one return per day transition)
    daily_returns = np.random.normal(0.001, 0.02, days - 1)
    
    # Calculate portfolio values (one per date)
    portfolio_values = [initial_capital]
    for r in daily_returns:
        new_value = portfolio_values[-1] * (1 + r)
        portfolio_values.append(new_value)
    
    # Generate mock trades
    trades = []
    trade_dates = dates[::20]  # Trade every 20 days
    
    for i, trade_date in enumerate(trade_dates[:5]):
        pnl = np.random.uniform(-50, 150)
        trades.append({
            'symbol': f'00000{i+1}',
            'entry_date': trade_date - timedelta(days=5),
            'exit_date': trade_date,
            'entry_price': 10.0,
            'exit_price': 10.0 + pnl / 100,
            'quantity': 100,
            'side': 'BUY',
            'pnl': pnl
        })
    
    return {
        'portfolio_values': portfolio_values,
        'dates': dates,
        'trades': trades
    }


def show():
    """
    Display the performance analysis page.
    
    Shows equity curve, drawdown curve, and performance metrics.
    """
    st.title("绩效分析")
    
    trader = get_trader()
    settings = get_settings()
    
    initial_capital = settings.capital.initial_capital
    
    # Get transaction history
    transactions = trader.get_transaction_history()
    
    # Check if we have enough data
    has_trading_data = len(transactions) > 0
    
    if not has_trading_data:
        st.info("暂无交易数据，将显示示例数据用于演示")
        perf_data = generate_mock_performance_data(initial_capital)
        portfolio_values = perf_data['portfolio_values']
        dates = perf_data['dates']
        mock_trades = perf_data['trades']
    else:
        # Reconstruct equity curve from transactions
        portfolio_values = [initial_capital]
        dates = []
        
        # Sort transactions by date
        sorted_transactions = sorted(transactions, key=lambda x: x['date'])
        
        # Add initial date (one day before first transaction, or today if no transactions)
        if sorted_transactions:
            first_date = sorted_transactions[0]['date']
            initial_date = first_date - timedelta(days=1) if hasattr(first_date, '__sub__') else first_date
            dates.append(initial_date)
        else:
            dates.append(date.today())
        
        running_value = initial_capital
        for txn in sorted_transactions:
            if txn['action'] == 'BUY':
                running_value -= txn['total_value']
            elif txn['action'] == 'SELL':
                running_value += txn['total_value']
            
            # Add position values
            position_value = sum(
                p.shares * p.avg_cost for p in trader.positions.values()
            )
            
            portfolio_values.append(running_value + position_value)
            dates.append(txn['date'])
        
        # Add current state
        portfolio_values.append(trader.get_portfolio_value())
        dates.append(date.today())
        
        # Convert transactions to trade format
        mock_trades = []
        for txn in transactions:
            mock_trades.append({
                'symbol': txn['symbol'],
                'entry_date': txn['date'],
                'exit_date': txn['date'],
                'entry_price': txn['price'],
                'exit_price': txn['price'],
                'quantity': txn['shares'],
                'side': txn['action'],
                'pnl': 0  # Placeholder, would calculate from actual trades
            })
    
    # Section 1: Key Metrics Summary
    st.header("核心绩效指标")
    
    # Calculate metrics
    try:
        if len(mock_trades) > 0:
            metrics = calculate_all_metrics(portfolio_values, mock_trades)
        else:
            # Default metrics if no trades
            metrics = {
                'total_return': (portfolio_values[-1] - portfolio_values[0]) / portfolio_values[0],
                'annualized_return': 0.0,
                'max_drawdown': calculate_max_drawdown(portfolio_values),
                'sharpe_ratio': 0.0,
                'sortino_ratio': 0.0,
                'calmar_ratio': 0.0,
                'win_rate': 0.0,
                'profit_factor': 0.0
            }
    except Exception as e:
        logger.error(f"Failed to calculate metrics: {e}")
        metrics = {}
    
    # Display metrics in organized layout
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        total_return = metrics.get('total_return', 0)
        st.metric(
            label="累计收益率",
            value=f"{total_return * 100:.2f}%",
            delta_color="normal"
        )
    
    with col2:
        annualized_return = metrics.get('annualized_return', 0)
        st.metric(
            label="年化收益率",
            value=f"{annualized_return * 100:.2f}%",
            delta_color="normal"
        )
    
    with col3:
        max_dd = metrics.get('max_drawdown', 0)
        st.metric(
            label="最大回撤",
            value=f"{max_dd * 100:.2f}%",
            delta_color="inverse"
        )
    
    with col4:
        sharpe = metrics.get('sharpe_ratio', 0)
        st.metric(
            label="夏普比率",
            value=f"{sharpe:.2f}",
            delta_color="normal"
        )
    
    st.markdown("---")
    
    # Additional metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        sortino = metrics.get('sortino_ratio', 0)
        st.metric(
            label="索提诺比率",
            value=f"{sortino:.2f}",
            delta_color="normal"
        )
    
    with col2:
        calmar = metrics.get('calmar_ratio', 0)
        st.metric(
            label="卡玛比率",
            value=f"{calmar:.2f}",
            delta_color="normal"
        )
    
    with col3:
        win_rate = metrics.get('win_rate', 0)
        st.metric(
            label="胜率",
            value=f"{win_rate * 100:.1f}%",
            delta_color="normal"
        )
    
    with col4:
        profit_factor = metrics.get('profit_factor', 0)
        if profit_factor == float('inf'):
            st.metric(
                label="盈亏比",
                value="∞",
                delta_color="normal"
            )
        else:
            st.metric(
                label="盈亏比",
                value=f"{profit_factor:.2f}",
                delta_color="normal"
            )
    
    st.markdown("---")
    
    # Section 2: Equity Curve
    st.header("资金曲线")
    
    if len(portfolio_values) >= 2 and len(dates) >= 2:
        equity_fig = generate_equity_curve(portfolio_values, dates)
        st.plotly_chart(equity_fig, use_container_width=True)
        
        # Statistics
        st.subheader("资金统计")
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                label="初始资金",
                value=f"¥{portfolio_values[0]:.2f}",
                delta=None
            )
        
        with col2:
            st.metric(
                label="最终资金",
                value=f"¥{portfolio_values[-1]:.2f}",
                delta=f"{(portfolio_values[-1] - portfolio_values[0]) / portfolio_values[0] * 100:.1f}%"
            )
        
        with col3:
            peak_value = max(portfolio_values)
            st.metric(
                label="最高峰值",
                value=f"¥{peak_value:.2f}",
                delta=None
            )
        
        with col4:
            lowest_value = min(portfolio_values)
            st.metric(
                label="最低谷值",
                value=f"¥{lowest_value:.2f}",
                delta=None
            )
    else:
        st.info("数据不足，无法生成资金曲线")
    
    st.markdown("---")
    
    # Section 3: Drawdown Curve
    st.header("回撤分析")
    
    if len(portfolio_values) >= 2 and len(dates) >= 2:
        drawdown_fig = generate_drawdown_curve(portfolio_values, dates)
        st.plotly_chart(drawdown_fig, use_container_width=True)
        
        # Drawdown statistics
        st.subheader("回撤统计")
        
        # Calculate drawdown at each point
        peak = portfolio_values[0]
        drawdowns = []
        
        for value in portfolio_values:
            if value > peak:
                peak = value
            dd = (peak - value) / peak
            drawdowns.append(dd)
        
        drawdowns = np.array(drawdowns)
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            max_dd = max(drawdowns)
            st.metric(
                label="最大回撤",
                value=f"{max_dd * 100:.2f}%",
                delta_color="inverse"
            )
        
        with col2:
            avg_dd = np.mean(drawdowns)
            st.metric(
                label="平均回撤",
                value=f"{avg_dd * 100:.2f}%",
                delta_color="inverse"
            )
        
        with col3:
            # Count significant drawdowns (>5%)
            sig_dd_count = sum(1 for dd in drawdowns if dd > 0.05)
            st.metric(
                label="显著回撤次数",
                value=f"{sig_dd_count}次",
                delta=None
            )
        
        with col4:
            # Recovery days
            recovery_days = len([dd for dd in drawdowns if dd > 0.02])
            st.metric(
                label="回撤天数",
                value=f"{recovery_days}天",
                delta=None
            )
    else:
        st.info("数据不足，无法生成回撤曲线")
    
    st.markdown("---")
    
    # Section 4: Performance Benchmarks
    st.header("绩效对比")
    
    # Compare with benchmark (mock)
    benchmark_return = 0.05  # Assume 5% benchmark return
    
    col1, col2 = st.columns(2)
    
    with col1:
        total_return = metrics.get('total_return', 0)
        excess_return = total_return - benchmark_return
        
        st.metric(
            label="超额收益",
            value=f"{excess_return * 100:.2f}%",
            delta=f"vs 基准 {benchmark_return * 100:.1f}%"
        )
    
    with col2:
        information_ratio = sharpe - 0.5 if sharpe > 0.5 else 0  # Mock IR
        st.metric(
            label="信息比率",
            value=f"{information_ratio:.2f}",
            delta=None
        )
    
    st.markdown("---")
    
    # Section 5: Performance Rating
    st.header("绩效评级")
    
    # Calculate rating based on multiple factors
    sharpe_rating = "优秀" if sharpe > 1.5 else "良好" if sharpe > 1.0 else "一般" if sharpe > 0 else "较差"
    drawdown_rating = "优秀" if max_dd < 0.05 else "良好" if max_dd < 0.10 else "一般" if max_dd < 0.15 else "较差"
    return_rating = "优秀" if total_return > 0.20 else "良好" if total_return > 0.10 else "一般" if total_return > 0 else "较差"
    win_rate_rating = "优秀" if win_rate > 0.70 else "良好" if win_rate > 0.50 else "一般" if win_rate > 0.30 else "较差"
    
    rating_data = [
        {"指标": "收益率", "评级": return_rating, "分数": total_return * 100},
        {"指标": "夏普比率", "评级": sharpe_rating, "分数": sharpe},
        {"指标": "最大回撤", "评级": drawdown_rating, "分数": max_dd * 100},
        {"指标": "胜率", "评级": win_rate_rating, "分数": win_rate * 100},
    ]
    
    st.dataframe(rating_data, use_container_width=True)
    
    # Overall rating
    ratings = [return_rating, sharpe_rating, drawdown_rating, win_rate_rating]
    excellent_count = sum(1 for r in ratings if r == "优秀")
    good_count = sum(1 for r in ratings if r == "良好")
    
    if excellent_count >= 3:
        overall = "🏆 综合评级: 优秀"
        color = "#16A34A"
    elif excellent_count >= 1 or good_count >= 3:
        overall = "👍 综合评级: 良好"
        color = "#2563EB"
    elif good_count >= 1:
        overall = "📊 综合评级: 一般"
        color = "#F59E0B"
    else:
        overall = "⚠️ 综合评级: 需改进"
        color = "#DC2626"
    
    st.markdown(
        f"<div style='background-color: {color}; padding: 16px; border-radius: 8px; color: white; font-size: 18px; font-weight: 600; text-align: center;'>"
        f"{overall}"
        f"</div>",
        unsafe_allow_html=True
    )
    
    st.markdown("---")
    
    # Section 6: Export Options
    st.header("导出报告")
    
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("生成HTML报告", use_container_width=True):
            if len(mock_trades) > 0:
                try:
                    report = BacktestReport(
                        portfolio_values=portfolio_values,
                        trades=mock_trades,
                        dates=dates,
                        initial_capital=initial_capital
                    )
                    
                    report_path = "data/backtest_report.html"
                    report.generate(report_path, title="A股量化交易系统 - 绩效报告")
                    
                    st.success(f"报告已生成: {report_path}")
                except Exception as e:
                    st.error(f"生成报告失败: {e}")
            else:
                st.warning("数据不足，无法生成报告")
    
    with col2:
        if st.button("导出CSV数据", use_container_width=True):
            try:
                # Export portfolio values
                df = pd.DataFrame({
                    'date': dates,
                    'portfolio_value': portfolio_values
                })
                
                csv_path = "data/portfolio_values.csv"
                df.to_csv(csv_path, index=False)
                
                st.success(f"数据已导出: {csv_path}")
            except Exception as e:
                st.error(f"导出失败: {e}")