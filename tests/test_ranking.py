"""
Tests for stock ranking module.

Tests cover:
- Momentum score calculation
- Composite score calculation  
- Stock ranking and Top-N selection
- Edge cases: empty pool, insufficient data, partial results
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

from screening.ranking import (
    calculate_momentum_score,
    calculate_composite_score,
    rank_stocks
)


class TestCalculateMomentumScore:
    """Tests for momentum score calculation."""
    
    def test_basic_momentum_calculation(self):
        """Test basic momentum score calculation with positive returns."""
        # Create DataFrame with recent returns
        df = pd.DataFrame({
            'return_5d': [0.05, 0.10, 0.15],
            'return_10d': [0.08, 0.12, 0.20],
            'close': [10.0, 11.0, 12.0]
        })
        
        score = calculate_momentum_score(df)
        
        # Score should be in 0-100 range
        assert 0 <= score <= 100
        # Higher returns should yield higher score
        assert score > 50  # All positive returns
        
    def test_negative_returns_lower_score(self):
        """Test that negative returns yield lower momentum score."""
        df_negative = pd.DataFrame({
            'return_5d': [-0.05, -0.10],
            'return_10d': [-0.08, -0.12],
            'close': [10.0, 9.0]
        })
        
        df_positive = pd.DataFrame({
            'return_5d': [0.05, 0.10],
            'return_10d': [0.08, 0.12],
            'close': [10.0, 11.0]
        })
        
        score_negative = calculate_momentum_score(df_negative)
        score_positive = calculate_momentum_score(df_positive)
        
        # Negative returns should have lower score
        assert score_negative < score_positive
        # Negative returns should be below 50
        assert score_negative < 50
        
    def test_empty_dataframe_returns_zero(self):
        """Test that empty DataFrame returns zero momentum score."""
        df_empty = pd.DataFrame()
        
        score = calculate_momentum_score(df_empty)
        
        assert score == 0
        
    def test_missing_return_columns_returns_zero(self):
        """Test that missing return columns returns zero."""
        df_no_returns = pd.DataFrame({
            'close': [10.0, 11.0],
            'volume': [1000, 1200]
        })
        
        score = calculate_momentum_score(df_no_returns)
        
        assert score == 0
        
    def test_nan_returns_handled_gracefully(self):
        """Test that NaN returns are handled without errors."""
        df_nan = pd.DataFrame({
            'return_5d': [0.05, np.nan, 0.10],
            'return_10d': [0.08, np.nan, np.nan],
            'close': [10.0, 11.0, 12.0]
        })
        
        score = calculate_momentum_score(df_nan)
        
        # Should still calculate score from available data
        assert 0 <= score <= 100
        
    def test_single_row_dataframe(self):
        """Test momentum calculation with single row of data."""
        df_single = pd.DataFrame({
            'return_5d': [0.08],
            'return_10d': [0.10],
            'close': [10.5]
        })
        
        score = calculate_momentum_score(df_single)
        
        assert 0 <= score <= 100


class TestCalculateCompositeScore:
    """Tests for composite score calculation."""
    
    def test_default_weight_calculation(self):
        """Test composite score with default weights (60/40)."""
        technical_score = 4  # Maximum technical score
        momentum_score = 80
        
        composite = calculate_composite_score(technical_score, momentum_score)
        
        # Formula: (technical/4) * 100 * 0.6 + momentum * 0.4
        # = (4/4) * 100 * 0.6 + 80 * 0.4
        # = 100 * 0.6 + 32
        # = 60 + 32 = 92
        expected = 60 + 32
        assert composite == pytest.approx(expected, abs=0.1)
        
    def test_custom_weights(self):
        """Test composite score with custom weights."""
        technical_score = 3
        momentum_score = 70
        weights = (0.5, 0.5)  # 50/50 split
        
        composite = calculate_composite_score(
            technical_score, 
            momentum_score, 
            weights=weights
        )
        
        # Formula: (3/4) * 100 * 0.5 + 70 * 0.5
        # = 75 * 0.5 + 35
        # = 37.5 + 35 = 72.5
        expected = 37.5 + 35
        assert composite == pytest.approx(expected, abs=0.1)
        
    def test_zero_scores(self):
        """Test composite score with zero inputs."""
        composite = calculate_composite_score(0, 0)
        
        # Should be 0 when both scores are 0
        assert composite == 0
        
    def test_max_scores(self):
        """Test composite score with maximum inputs."""
        composite = calculate_composite_score(4, 100)
        
        # Formula: 100 * 0.6 + 100 * 0.4 = 100
        assert composite == pytest.approx(100, abs=0.1)
        
    def test_score_range_is_0_to_100(self):
        """Test that composite score stays within 0-100 range."""
        # Test various combinations
        test_cases = [
            (0, 0),
            (1, 20),
            (2, 50),
            (3, 80),
            (4, 100)
        ]
        
        for tech, momentum in test_cases:
            composite = calculate_composite_score(tech, momentum)
            assert 0 <= composite <= 100


class TestRankStocks:
    """Tests for stock ranking and Top-N selection."""
    
    def test_basic_ranking_returns_top_n(self):
        """Test basic ranking returns exactly top N stocks."""
        # Create mock stock data with scores
        stock_data = {
            '000001': pd.DataFrame({
                'technical_score': [4],
                'return_5d': [0.10],
                'return_10d': [0.15],
                'close': [10.0]
            }),
            '000002': pd.DataFrame({
                'technical_score': [3],
                'return_5d': [0.05],
                'return_10d': [0.08],
                'close': [11.0]
            }),
            '000003': pd.DataFrame({
                'technical_score': [2],
                'return_5d': [0.02],
                'return_10d': [0.03],
                'close': [12.0]
            })
        }
        
        ranked = rank_stocks(stock_data, top_n=2)
        
        # Should return exactly 2 stocks
        assert len(ranked) == 2
        # First stock should have highest score
        assert ranked[0] == '000001'
        
    def test_ranking_correct_sort_order(self):
        """Test that stocks are sorted by composite score descending."""
        stock_data = {
            'STOCK_A': pd.DataFrame({
                'technical_score': [1],
                'return_5d': [0.01],
                'return_10d': [0.02],
                'close': [10.0]
            }),
            'STOCK_B': pd.DataFrame({
                'technical_score': [4],
                'return_5d': [0.10],
                'return_10d': [0.15],
                'close': [10.0]
            }),
            'STOCK_C': pd.DataFrame({
                'technical_score': [2],
                'return_5d': [0.03],
                'return_10d': [0.05],
                'close': [10.0]
            })
        }
        
        ranked = rank_stocks(stock_data, top_n=10)
        
        # Should be sorted by composite score: B > C > A
        assert ranked == ['STOCK_B', 'STOCK_C', 'STOCK_A']
        
    def test_empty_pool_returns_empty_list(self):
        """Test that empty stock pool returns empty list."""
        ranked = rank_stocks({}, top_n=10)
        
        assert ranked == []
        assert isinstance(ranked, list)
        
    def test_pool_smaller_than_top_n(self):
        """Test ranking when pool size is smaller than requested top_n."""
        stock_data = {
            '000001': pd.DataFrame({
                'technical_score': [4],
                'return_5d': [0.10],
                'return_10d': [0.15],
                'close': [10.0]
            })
        }
        
        ranked = rank_stocks(stock_data, top_n=10)
        
        # Should return only 1 stock (pool size)
        assert len(ranked) == 1
        assert ranked[0] == '000001'
        
    def test_top_n_default_is_10(self):
        """Test that default top_n value is 10."""
        # Create 15 stocks to test default behavior
        stock_data = {}
        for i in range(15):
            code = f'{i:06d}'
            stock_data[code] = pd.DataFrame({
                'technical_score': [i % 5],  # 0-4 cycling
                'return_5d': [0.01 * i],
                'return_10d': [0.02 * i],
                'close': [10.0]
            })
        
        ranked = rank_stocks(stock_data)  # No top_n specified
        
        # Should return exactly 10 stocks (default)
        assert len(ranked) == 10
        
    def test_stocks_with_zero_scores_excluded_from_top(self):
        """Test that stocks with zero scores rank lower."""
        stock_data = {
            'HIGH_SCORE': pd.DataFrame({
                'technical_score': [4],
                'return_5d': [0.10],
                'return_10d': [0.15],
                'close': [10.0]
            }),
            'ZERO_SCORE': pd.DataFrame({
                'technical_score': [0],
                'return_5d': [0.0],
                'return_10d': [0.0],
                'close': [10.0]
            })
        }
        
        ranked = rank_stocks(stock_data, top_n=2)
        
        # Both should be returned, but HIGH_SCORE first
        assert len(ranked) == 2
        assert ranked[0] == 'HIGH_SCORE'
        assert ranked[1] == 'ZERO_SCORE'
        
    def test_return_value_is_list_of_codes(self):
        """Test that return value is a list of stock codes."""
        stock_data = {
            '000001': pd.DataFrame({
                'technical_score': [3],
                'return_5d': [0.05],
                'return_10d': [0.08],
                'close': [10.0]
            })
        }
        
        ranked = rank_stocks(stock_data)
        
        assert isinstance(ranked, list)
        assert all(isinstance(code, str) for code in ranked)
        
    def test_handles_missing_technical_score(self):
        """Test handling when technical_score column is missing."""
        stock_data = {
            'NO_TECH_SCORE': pd.DataFrame({
                'return_5d': [0.05],
                'return_10d': [0.08],
                'close': [10.0]
            })
        }
        
        ranked = rank_stocks(stock_data)
        
        # Should handle gracefully (use 0 as default)
        assert len(ranked) == 1
        assert ranked[0] == 'NO_TECH_SCORE'
        
    def test_handles_nan_technical_score(self):
        """Test handling when technical_score contains NaN."""
        stock_data = {
            'NAN_SCORE': pd.DataFrame({
                'technical_score': [np.nan],
                'return_5d': [0.05],
                'return_10d': [0.08],
                'close': [10.0]
            })
        }
        
        ranked = rank_stocks(stock_data)
        
        # Should handle NaN gracefully
        assert len(ranked) == 1


class TestIntegration:
    """Integration tests combining all ranking functions."""
    
    def test_full_ranking_workflow(self):
        """Test complete workflow: momentum -> composite -> ranking."""
        # Create realistic stock data
        stock_data = {
            'TOP_PERFORMER': pd.DataFrame({
                'technical_score': [4],
                'return_5d': [0.12],
                'return_10d': [0.18],
                'close': [15.0]
            }),
            'MID_PERFORMER': pd.DataFrame({
                'technical_score': [3],
                'return_5d': [0.06],
                'return_10d': [0.10],
                'close': [12.0]
            }),
            'LOW_PERFORMER': pd.DataFrame({
                'technical_score': [1],
                'return_5d': [0.02],
                'return_10d': [0.03],
                'close': [10.0]
            })
        }
        
        ranked = rank_stocks(stock_data, top_n=3)
        
        # Verify ranking order
        assert ranked == ['TOP_PERFORMER', 'MID_PERFORMER', 'LOW_PERFORMER']
        
    def test_large_pool_ranking(self):
        """Test ranking with large stock pool."""
        # Create 50 stocks
        stock_data = {}
        for i in range(50):
            code = f'{i:06d}'
            # Varying quality
            tech_score = 4 if i < 10 else (3 if i < 25 else 2)
            return_5d = 0.10 if i < 10 else (0.05 if i < 25 else 0.02)
            
            stock_data[code] = pd.DataFrame({
                'technical_score': [tech_score],
                'return_5d': [return_5d],
                'return_10d': [return_5d * 1.5],
                'close': [10.0 + i]
            })
        
        ranked = rank_stocks(stock_data, top_n=10)
        
        # Should return exactly 10
        assert len(ranked) == 10
        # Top stocks should be those with highest scores (first 10 created)
        top_10_codes = [f'{i:06d}' for i in range(10)]
        assert set(ranked) == set(top_10_codes)