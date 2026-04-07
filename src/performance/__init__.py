"""
绩效分析模块
交易记录分析、收益统计、可视化报表
"""

from src.performance.metrics import (
    calculate_total_return,
    calculate_annualized_return,
    calculate_max_drawdown,
    calculate_sharpe_ratio,
    calculate_sortino_ratio,
    calculate_calmar_ratio,
    calculate_win_rate,
    calculate_profit_factor,
    calculate_all_metrics,
)

from src.performance.report import (
    generate_equity_curve,
    generate_drawdown_curve,
    generate_html_report,
    generate_metrics_table_html,
    generate_trade_table_html,
    BacktestReport,
)