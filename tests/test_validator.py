"""
Test script for data validator module.

验证数据验证模块的各项功能是否正常工作，
包括无效数据检测、异常检测、停牌处理等。
"""

import sys
import os

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import pandas as pd
import numpy as np
from datetime import datetime, timedelta

from data.validator import (
    validate_ohlc,
    validate_volume,
    check_missing_dates,
    handle_suspension,
    detect_anomalies,
    generate_quality_report,
    clean_data
)
from utils.logger import get_logger


logger = get_logger(__name__)


def create_test_data():
    """创建测试数据集，包含正常和异常数据。"""
    # 创建基础数据 - 14个交易日
    dates = pd.date_range(start='2023-01-03', periods=14, freq='B')
    n = len(dates)
    
    data = {
        'date': dates,
        'open': [10.0 + i * 0.1 for i in range(n)],
        'high': [10.2 + i * 0.1 for i in range(n)],
        'low': [9.8 + i * 0.1 for i in range(n)],
        'close': [10.1 + i * 0.1 for i in range(n)],
        'volume': [1000000 + i * 10000 for i in range(n)]
    }
    
    df = pd.DataFrame(data)
    return df


def test_validate_ohlc():
    """测试 OHLC 验证功能。"""
    print("\n" + "="*60)
    print("TEST 1: OHLC Logic Validation")
    print("="*60)
    
    # 正常数据
    df_normal = create_test_data()
    is_valid, invalid = validate_ohlc(df_normal)
    result = "PASS" if is_valid else "FAIL"
    print(f"[PASS] Normal data validation: {result}")
    assert is_valid == True, "Normal data should pass validation"
    
    # 无效数据：high < low
    df_invalid = df_normal.copy()
    df_invalid.loc[0, 'high'] = 8.0
    is_valid, invalid = validate_ohlc(df_invalid)
    result = "PASS" if not is_valid else "FAIL"
    print(f"[PASS] Invalid data detection (high < low): {result}")
    assert is_valid == False, "Should detect high < low error"
    assert len(invalid) == 1, "Should detect 1 invalid row"
    
    # 无效数据：close = 0
    df_zero = df_normal.copy()
    df_zero.loc[1, 'close'] = 0
    is_valid, invalid = validate_ohlc(df_zero)
    result = "PASS" if not is_valid else "FAIL"
    print(f"[PASS] Invalid data detection (close = 0): {result}")
    assert is_valid == False, "Should detect close = 0 error"
    
    # 无效数据：high < open
    df_high_open = df_normal.copy()
    df_high_open.loc[2, 'high'] = df_high_open.loc[2, 'open'] - 1
    is_valid, invalid = validate_ohlc(df_high_open)
    result = "PASS" if not is_valid else "FAIL"
    print(f"[PASS] Invalid data detection (high < open): {result}")
    assert is_valid == False, "Should detect high < open error"
    
    # 无效数据：low > close
    df_low_close = df_normal.copy()
    df_low_close.loc[3, 'low'] = df_low_close.loc[3, 'close'] + 1
    is_valid, invalid = validate_ohlc(df_low_close)
    result = "PASS" if not is_valid else "FAIL"
    print(f"[PASS] Invalid data detection (low > close): {result}")
    assert is_valid == False, "Should detect low > close error"
    
    print("[SUCCESS] All OHLC validation tests passed!")


def test_validate_volume():
    """测试成交量验证功能。"""
    print("\n" + "="*60)
    print("TEST 2: Volume Validation")
    print("="*60)
    
    # 正常数据
    df_normal = create_test_data()
    is_valid, invalid = validate_volume(df_normal)
    result = "PASS" if is_valid else "FAIL"
    print(f"[PASS] Normal data validation: {result}")
    assert is_valid == True, "Normal data should pass validation"
    
    # 无效数据：volume < 0
    df_invalid = df_normal.copy()
    df_invalid.loc[0, 'volume'] = -100
    is_valid, invalid = validate_volume(df_invalid)
    result = "PASS" if not is_valid else "FAIL"
    print(f"[PASS] Invalid data detection (volume < 0): {result}")
    assert is_valid == False, "Should detect negative volume"
    
    # 无效数据：volume = NaN
    df_nan = df_normal.copy()
    df_nan.loc[1, 'volume'] = np.nan
    is_valid, invalid = validate_volume(df_nan)
    result = "PASS" if not is_valid else "FAIL"
    print(f"[PASS] Invalid data detection (volume = NaN): {result}")
    assert is_valid == False, "Should detect NaN volume"
    
    # 边界值：volume = 0 (这是允许的，表示停牌)
    df_zero = df_normal.copy()
    df_zero.loc[2, 'volume'] = 0
    is_valid, invalid = validate_volume(df_zero)
    result = "PASS" if is_valid else "FAIL"
    print(f"[PASS] Boundary test (volume = 0): {result}")
    assert is_valid == True, "volume = 0 should pass (suspension)"
    
    print("[SUCCESS] All volume validation tests passed!")


def test_check_missing_dates():
    """测试缺失日期检测功能。"""
    print("\n" + "="*60)
    print("TEST 3: Missing Trading Dates Detection")
    print("="*60)
    
    # 创建有缺失日期的数据
    dates = [
        '2023-01-03', '2023-01-04', '2023-01-05',
        '2023-01-09',
        '2023-01-10',
        '2023-01-12',
    ]
    
    df = pd.DataFrame({
        'date': pd.to_datetime(dates),
        'open': [10.0] * 6,
        'high': [11.0] * 6,
        'low': [9.0] * 6,
        'close': [10.5] * 6,
        'volume': [1000000] * 6
    })
    
    missing = check_missing_dates(df, '2023-01-03', '2023-01-13')
    result = "PASS" if len(missing) > 0 else "FAIL"
    print(f"[PASS] Detected {len(missing)} missing trading dates: {result}")
    if missing:
        print(f"  Missing dates: {[d.strftime('%Y-%m-%d') for d in missing]}")
    
    assert len(missing) > 0, "Should detect missing trading dates"
    
    print("[SUCCESS] Missing dates detection test passed!")


def test_detect_anomalies():
    """测试异常价格检测功能。"""
    print("\n" + "="*60)
    print("TEST 4: Anomaly Detection")
    print("="*60)
    
    df = create_test_data()
    
    # 添加异常数据点：单日涨幅超过30%
    df.loc[5, 'close'] = df.loc[4, 'close'] * 1.5
    
    anomalies = detect_anomalies(df)
    result = "PASS" if len(anomalies) > 0 else "FAIL"
    print(f"[PASS] Detected {len(anomalies)} anomalous price movements: {result}")
    if not anomalies.empty:
        print(f"  Anomaly details: {anomalies[['date', 'close', 'daily_change_pct']].to_string()}")
    
    assert len(anomalies) > 0, "Should detect anomalous price movements"
    
    print("[SUCCESS] Anomaly detection test passed!")


def test_handle_suspension():
    """测试停牌处理功能。"""
    print("\n" + "="*60)
    print("TEST 5: Suspension Handling")
    print("="*60)
    
    df = create_test_data()
    
    # 模拟停牌日：volume = 0, 价格不变
    df.loc[3, 'volume'] = 0
    df.loc[3, 'open'] = df.loc[3, 'close']
    df.loc[3, 'high'] = df.loc[3, 'close']
    df.loc[3, 'low'] = df.loc[3, 'close']
    
    # 测试 'mark' 策略
    df_marked = handle_suspension(df, strategy='mark')
    suspended_count = df_marked['is_suspended'].sum()
    result = "PASS" if suspended_count == 1 else "FAIL"
    print(f"[PASS] Mark strategy: detected {suspended_count} suspension days: {result}")
    assert suspended_count == 1, "Should detect 1 suspension day"
    
    # 测试 'remove' 策略
    df_removed = handle_suspension(df, strategy='remove')
    removed_count = len(df) - len(df_removed)
    result = "PASS" if removed_count == 1 else "FAIL"
    print(f"[PASS] Remove strategy: removed {removed_count} suspension days: {result}")
    assert removed_count == 1, "Should remove 1 suspension day"
    
    # 测试 'interpolate' 策略
    df_interpolated = handle_suspension(df, strategy='interpolate')
    result = "PASS" if len(df_interpolated) == len(df) else "FAIL"
    print(f"[PASS] Interpolate strategy: preserved {len(df_interpolated)} rows: {result}")
    assert len(df_interpolated) == len(df), "Interpolate should keep all rows"
    
    print("[SUCCESS] All suspension handling tests passed!")


def test_generate_quality_report():
    """测试质量报告生成功能。"""
    print("\n" + "="*60)
    print("TEST 6: Quality Report Generation")
    print("="*60)
    
    df = create_test_data()
    
    # 添加一些问题和异常
    df.loc[2, 'volume'] = -100  # 无效成交量
    df.loc[5, 'close'] = df.loc[4, 'close'] * 1.5  # 异常价格
    
    report = generate_quality_report(df)
    
    print(f"[INFO] Data quality score: {report['quality_score']:.1f}%")
    print(f"[INFO] Status: {report['status']}")
    print(f"[INFO] Total issues: {report['issues']['total_issues']}")
    
    # 验证报告包含必要信息
    assert 'quality_score' in report
    assert 'validations' in report
    assert 'issues' in report
    
    result = "PASS" if report['quality_score'] < 100 else "FAIL"
    print(f"[PASS] Quality score below 100% with bad data: {result}")
    assert report['quality_score'] < 100, "Score should be below 100 with bad data"
    
    # 检查具体的验证结果
    if 'ohlc' in report['validations']:
        status = "pass" if report['validations']['ohlc']['passed'] else "fail"
        print(f"  - OHLC validation: {status}")
    if 'volume' in report['validations']:
        status = "pass" if report['validations']['volume']['passed'] else "fail"
        print(f"  - Volume validation: {status}")
    if 'anomalies' in report['validations']:
        print(f"  - Anomaly count: {report['validations']['anomalies']['count']}")
    
    print("[SUCCESS] Quality report generation test passed!")


def test_clean_data():
    """测试数据清洗功能。"""
    print("\n" + "="*60)
    print("TEST 7: Data Cleaning Pipeline")
    print("="*60)
    
    df = create_test_data()
    
    # 添加停牌日
    df.loc[4, 'volume'] = 0
    df.loc[4, 'open'] = df.loc[4, 'close']
    df.loc[4, 'high'] = df.loc[4, 'close']
    df.loc[4, 'low'] = df.loc[4, 'close']
    
    # 测试正常清洗
    try:
        df_clean = clean_data(df, remove_suspension=False)
        result = "PASS" if 'is_suspended' in df_clean.columns else "FAIL"
        print(f"[PASS] Standard cleaning success: {len(df_clean)} rows: {result}")
        assert 'is_suspended' in df_clean.columns
    except Exception as e:
        print(f"[FAIL] Standard cleaning failed: {e}")
        raise
    
    # 测试删除停牌
    df_no_suspension = clean_data(df, remove_suspension=True)
    result = "PASS" if len(df_no_suspension) == len(df) - 1 else "FAIL"
    print(f"[PASS] Remove suspension: {len(df)} -> {len(df_no_suspension)} rows: {result}")
    assert len(df_no_suspension) == len(df) - 1, "Should remove 1 suspension row"
    
    print("[SUCCESS] Data cleaning test passed!")


def run_all_tests():
    """运行所有测试。"""
    print("\n" + "="*60)
    print("Data Validator Module Tests")
    print("="*60)
    
    try:
        test_validate_ohlc()
        test_validate_volume()
        test_check_missing_dates()
        test_detect_anomalies()
        test_handle_suspension()
        test_generate_quality_report()
        test_clean_data()
        
        print("\n" + "="*60)
        print("[SUCCESS] ALL TESTS PASSED!")
        print("="*60)
        return True
        
    except AssertionError as e:
        print(f"\n[FAIL] Test failed: {e}")
        return False
    except Exception as e:
        print(f"\n[FAIL] Test error: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
