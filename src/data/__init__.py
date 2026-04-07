"""
数据管理模块
负责数据获取、清洗、存储和管理

Available modules:
- database: SQLite database access layer for state management
- downloader: AkShare data downloader for historical market data
"""

import sys
from pathlib import Path

# Ensure src path is in sys.path for imports
src_path = Path(__file__).parent.parent
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

# Import database module
import data.database as db_module

# Re-export database functions
init_db = db_module.init_db
add_to_pool = db_module.add_to_pool
get_pool = db_module.get_pool
clear_old_pools = db_module.clear_old_pools
add_trading_day = db_module.add_trading_day
get_trading_days = db_module.get_trading_days
is_trading_day = db_module.is_trading_day
get_db_info = db_module.get_db_info
get_session = db_module.get_session
StockPool = db_module.StockPool
TradingCalendar = db_module.TradingCalendar

__all__ = [
    # Database exports
    'init_db',
    'add_to_pool',
    'get_pool',
    'clear_old_pools',
    'add_trading_day',
    'get_trading_days',
    'is_trading_day',
    'get_db_info',
    'get_session',
    'StockPool',
    'TradingCalendar',
]