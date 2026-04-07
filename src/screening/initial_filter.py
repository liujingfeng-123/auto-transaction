"""
股票池初筛模块
排除风险股：ST/*ST、上市<6月、成交<1亿、股价>50元、科创板(688)
"""

import time
from datetime import datetime, timedelta
from typing import List, Optional
import pandas as pd
import akshare as ak

from utils.logger import get_logger
from utils.exceptions import DataError


logger = get_logger(__name__)

# Rate limiting
MIN_REQUEST_INTERVAL = 3.0
_last_request_time: Optional[float] = None


def _enforce_rate_limit() -> None:
    """
    限制API请求频率，确保每次请求间隔至少MIN_REQUEST_INTERVAL秒
    """
    global _last_request_time
    current_time = time.time()
    
    if _last_request_time is not None:
        elapsed = current_time - _last_request_time
        if elapsed < MIN_REQUEST_INTERVAL:
            sleep_time = MIN_REQUEST_INTERVAL - elapsed
            logger.debug(f"Rate limiting: sleeping for {sleep_time:.2f}s")
            time.sleep(sleep_time)
    
    _last_request_time = time.time()


def _get_stock_realtime_data() -> pd.DataFrame:
    """
    获取A股实时行情数据
    
    Returns:
        DataFrame包含股票代码、名称、价格、成交额等
        
    Raises:
        DataError: 数据获取失败
    """
    try:
        _enforce_rate_limit()
        logger.info("Fetching real-time A-share stock data...")
        
        # 使用AkShare获取A股实时行情
        df = ak.stock_zh_a_spot_em()
        
        if df.empty:
            raise DataError("Empty data returned from AkShare")
        
        logger.info(f"Successfully fetched {len(df)} stocks real-time data")
        return df
        
    except Exception as e:
        raise DataError(
            f"Failed to fetch real-time stock data",
            {"error": str(e)}
        )


def _get_stock_listing_info() -> pd.DataFrame:
    """
    获取股票上市日期信息
    
    Returns:
        DataFrame包含股票代码和上市日期
        
    Raises:
        DataError: 数据获取失败
    """
    try:
        _enforce_rate_limit()
        logger.info("Fetching stock listing information...")
        
        # 获取A股股票列表（含上市日期）
        df = ak.stock_info_a_code_name()
        
        if df.empty:
            raise DataError("Empty listing data returned from AkShare")
        
        logger.info(f"Successfully fetched {len(df)} stocks listing info")
        return df
        
    except Exception as e:
        raise DataError(
            f"Failed to fetch stock listing information",
            {"error": str(e)}
        )


def _is_st_stock(name: str) -> bool:
    """
    判断是否为ST或*ST股票
    
    Args:
        name: 股票名称
        
    Returns:
        True if ST/*ST, False otherwise
    """
    # ST股票名称包含"ST"或"*ST"
    return "ST" in name.upper()


def _is_star_market(code: str) -> bool:
    """
    判断是否为科创板股票
    
    Args:
        code: 股票代码
        
    Returns:
        True if 科创板 (688xxx), False otherwise
    """
    # 科创板代码以688开头
    return code.startswith("688")


def _is_newly_listed(listing_date: Optional[datetime], min_months: int = 6) -> bool:
    """
    判断是否为新股（上市时间少于指定月份）
    
    Args:
        listing_date: 上市日期
        min_months: 最小上市月数要求
        
    Returns:
        True if 新股, False otherwise
    """
    if listing_date is None:
        return True  # 无上市日期信息，保守排除
    
    today = datetime.now()
    min_listing_date = today - timedelta(days=min_months * 30)
    
    return listing_date > min_listing_date


def _parse_listing_date(date_str: str) -> Optional[datetime]:
    """
    解析上市日期字符串
    
    Args:
        date_str: 日期字符串（格式如：2020-01-15）
        
    Returns:
        datetime对象，解析失败返回None
    """
    if pd.isna(date_str) or date_str == "":
        return None
    
    try:
        return pd.to_datetime(date_str)
    except:
        return None


def filter_risky_stocks(stock_list: Optional[List[str]] = None) -> List[str]:
    """
    股票池初筛：排除风险股
    
    排除规则：
    1. ST/*ST 股票
    2. 上市不足6个月的新股
    3. 成交额低于1亿元
    4. 股价超过50元
    5. 科创板股票（代码688开头）
    
    Args:
        stock_list: 待筛选的股票代码列表（可选）
                   如果为None，则筛选全部A股
        
    Returns:
        通过筛选的股票代码列表
        
    Raises:
        DataError: 数据获取失败
        
    Example:
        >>> filtered = filter_risky_stocks()
        >>> print(f"筛选后剩余 {len(filtered)} 只股票")
        >>> # 测试特定股票列表
        >>> filtered = filter_risky_stocks(["000001", "600000", "688001"])
    """
    logger.info("Starting initial stock screening...")
    
    # 获取实时行情数据
    realtime_df = _get_stock_realtime_data()
    
    # 获取上市日期信息
    listing_df = _get_stock_listing_info()
    
    # 合并数据
    # realtime_df columns: 代码, 名称, 最新价, 成交额, ...
    # listing_df columns: code, name, 上市日期
    
    # 标准化列名
    realtime_df = realtime_df.rename(columns={
        '代码': 'code',
        '名称': 'name',
        '最新价': 'price',
        '成交额': 'amount'
    })
    
    # 确保code为字符串
    realtime_df['code'] = realtime_df['code'].astype(str).str.strip()
    
    # 处理上市日期
    if '上市日期' in listing_df.columns:
        listing_df = listing_df.rename(columns={
            listing_df.columns[0]: 'code',
            '上市日期': 'listing_date'
        })
    else:
        # 有些版本列名不同，尝试其他名称
        listing_df.columns = ['code', 'name', 'listing_date'] if len(listing_df.columns) >= 3 else ['code', 'name']
    
    listing_df['code'] = listing_df['code'].astype(str).str.strip()
    
    # 合并数据（以实时行情为主）
    merged_df = realtime_df.merge(
        listing_df[['code', 'listing_date']] if 'listing_date' in listing_df.columns else listing_df[['code']],
        on='code',
        how='left'
    )
    
    # 解析上市日期
    if 'listing_date' in merged_df.columns:
        merged_df['listing_date_parsed'] = merged_df['listing_date'].apply(_parse_listing_date)
    else:
        merged_df['listing_date_parsed'] = None
    
    # 如果提供了股票列表，只处理指定的股票
    if stock_list:
        merged_df = merged_df[merged_df['code'].isin(stock_list)]
        logger.info(f"Filtering {len(stock_list)} specified stocks")
    
    # 初始股票数量
    total_count = len(merged_df)
    logger.info(f"Total stocks to filter: {total_count}")
    
    # 排除规则1：ST/*ST 股票
    st_mask = merged_df['name'].apply(_is_st_stock)
    st_count = st_mask.sum()
    merged_df = merged_df[~st_mask]
    logger.info(f"Excluded {st_count} ST/*ST stocks")
    
    # 排除规则2：科创板股票（688开头）
    star_mask = merged_df['code'].apply(_is_star_market)
    star_count = star_mask.sum()
    merged_df = merged_df[~star_mask]
    logger.info(f"Excluded {star_count} STAR Market (688) stocks")
    
    # 排除规则3：上市不足6个月
    newly_mask = merged_df['listing_date_parsed'].apply(lambda x: _is_newly_listed(x, 6))
    newly_count = newly_mask.sum()
    merged_df = merged_df[~newly_mask]
    logger.info(f"Excluded {newly_count} newly listed stocks (<6 months)")
    
    # 排除规则4：成交额低于1亿元
    # amount字段可能是字符串，需要转换
    merged_df['amount'] = pd.to_numeric(merged_df['amount'], errors='coerce')
    low_volume_mask = merged_df['amount'] < 1e8  # 1亿 = 1e8
    low_volume_count = low_volume_mask.sum()
    merged_df = merged_df[~low_volume_mask]
    logger.info(f"Excluded {low_volume_count} stocks with trading volume < 100M yuan")
    
    # 排除规则5：股价超过50元
    merged_df['price'] = pd.to_numeric(merged_df['price'], errors='coerce')
    high_price_mask = merged_df['price'] > 50
    high_price_count = high_price_mask.sum()
    merged_df = merged_df[~high_price_mask]
    logger.info(f"Excluded {high_price_count} stocks with price > 50 yuan")
    
    # 返回筛选后的股票代码列表
    filtered_codes = merged_df['code'].tolist()
    
    logger.info(
        f"Screening complete: {total_count} -> {len(filtered_codes)} stocks "
        f"(excluded {total_count - len(filtered_codes)} risky stocks)"
    )
    
    return filtered_codes


def get_excluded_stocks(stock_list: Optional[List[str]] = None) -> dict:
    """
    获取被排除股票的详细信息（用于验证）
    
    Args:
        stock_list: 待筛选的股票代码列表（可选）
        
    Returns:
        dict包含各类被排除股票的列表：
        {
            'st_stocks': [...],
            'star_market': [...],
            'newly_listed': [...],
            'low_volume': [...],
            'high_price': [...]
        }
    """
    logger.info("Analyzing excluded stocks...")
    
    # 获取实时行情数据
    realtime_df = _get_stock_realtime_data()
    listing_df = _get_stock_listing_info()
    
    # 标准化列名
    realtime_df = realtime_df.rename(columns={
        '代码': 'code',
        '名称': 'name',
        '最新价': 'price',
        '成交额': 'amount'
    })
    
    realtime_df['code'] = realtime_df['code'].astype(str).str.strip()
    realtime_df['name'] = realtime_df['name'].astype(str)
    
    # 处理上市日期
    if '上市日期' in listing_df.columns:
        listing_df = listing_df.rename(columns={
            listing_df.columns[0]: 'code',
            '上市日期': 'listing_date'
        })
    else:
        listing_df.columns = ['code', 'name', 'listing_date'] if len(listing_df.columns) >= 3 else ['code', 'name']
    
    listing_df['code'] = listing_df['code'].astype(str).str.strip()
    
    # 合并数据
    merged_df = realtime_df.merge(
        listing_df[['code', 'listing_date']] if 'listing_date' in listing_df.columns else listing_df[['code']],
        on='code',
        how='left'
    )
    
    if 'listing_date' in merged_df.columns:
        merged_df['listing_date_parsed'] = merged_df['listing_date'].apply(_parse_listing_date)
    else:
        merged_df['listing_date_parsed'] = None
    
    # 如果提供了股票列表，只处理指定的股票
    if stock_list:
        merged_df = merged_df[merged_df['code'].isin(stock_list)]
    
    # 转换数值列
    merged_df['amount'] = pd.to_numeric(merged_df['amount'], errors='coerce')
    merged_df['price'] = pd.to_numeric(merged_df['price'], errors='coerce')
    
    # 分类统计被排除股票
    excluded = {
        'st_stocks': merged_df[merged_df['name'].apply(_is_st_stock)][['code', 'name']].to_dict('records'),
        'star_market': merged_df[merged_df['code'].apply(_is_star_market)][['code', 'name']].to_dict('records'),
        'newly_listed': merged_df[merged_df['listing_date_parsed'].apply(lambda x: _is_newly_listed(x, 6))][['code', 'name']].to_dict('records'),
        'low_volume': merged_df[merged_df['amount'] < 1e8][['code', 'name', 'amount']].to_dict('records'),
        'high_price': merged_df[merged_df['price'] > 50][['code', 'name', 'price']].to_dict('records')
    }
    
    return excluded


if __name__ == "__main__":
    # 测试筛选功能
    print("=" * 50)
    print("股票池初筛测试")
    print("=" * 50)
    
    # 执行筛选
    filtered_stocks = filter_risky_stocks()
    print(f"\n筛选后股票数量: {len(filtered_stocks)}")
    print(f"示例股票代码: {filtered_stocks[:10]}")
    
    # 查看被排除的股票详情
    print("\n" + "=" * 50)
    print("被排除股票统计")
    print("=" * 50)
    
    excluded = get_excluded_stocks()
    print(f"\nST/*ST 股票: {len(excluded['st_stocks'])} 只")
    if excluded['st_stocks']:
        print(f"示例: {excluded['st_stocks'][:5]}")
    
    print(f"\n科创板股票: {len(excluded['star_market'])} 只")
    if excluded['star_market']:
        print(f"示例: {excluded['star_market'][:5]}")
    
    print(f"\n新股(<6月): {len(excluded['newly_listed'])} 只")
    if excluded['newly_listed']:
        print(f"示例: {excluded['newly_listed'][:5]}")
    
    print(f"\n成交额<1亿: {len(excluded['low_volume'])} 只")
    if excluded['low_volume']:
        print(f"示例: {excluded['low_volume'][:5]}")
    
    print(f"\n股价>50元: {len(excluded['high_price'])} 只")
    if excluded['high_price']:
        print(f"示例: {excluded['high_price'][:5]}")