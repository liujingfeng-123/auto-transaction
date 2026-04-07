"""
Stock ranking module for A-share quantitative trading system.

Provides functions for:
- Momentum score calculation based on recent returns
- Composite score calculation combining technical and momentum scores
- Stock ranking and Top-N selection

Composite score formula:
- Technical score (from technical_indicators.py): 0-4 range
- Momentum score: 0-100 range (normalized from returns)
- Composite score = (technical_score / 4) * 100 * 0.6 + momentum_score * 0.4
"""

from typing import Dict, List, Tuple, Optional
import pandas as pd
import numpy as np

from utils.logger import get_logger
from utils.exceptions import DataError


# Initialize logger
logger = get_logger(__name__)


# Default weights for composite score
DEFAULT_WEIGHTS = (0.6, 0.4)  # (technical_weight, momentum_weight)


def calculate_momentum_score(df: pd.DataFrame) -> float:
    """
    Calculate momentum score based on recent returns.
    
    Uses 5-day and 10-day returns to assess momentum.
    Score is normalized to 0-100 range for fair comparison.
    
    Momentum score calculation:
    - Higher positive returns = higher score
    - Negative returns = lower score
    - Score = average of recent returns, normalized
    
    Args:
        df: DataFrame with stock data (should contain 'return_5d', 'return_10d')
        
    Returns:
        Momentum score in 0-100 range
        Returns 0 if data is insufficient or columns missing
        
    Example:
        >>> df = pd.DataFrame({'return_5d': [0.10], 'return_10d': [0.15]})
        >>> score = calculate_momentum_score(df)
        >>> # Returns ~85 (high momentum)
    """
    # Handle empty DataFrame
    if df.empty:
        logger.debug("Empty DataFrame passed to calculate_momentum_score")
        return 0.0
    
    # Check for return columns
    return_cols = ['return_5d', 'return_10d']
    available_returns = [col for col in return_cols if col in df.columns]
    
    if not available_returns:
        logger.debug("No return columns found in DataFrame")
        return 0.0
    
    # Calculate average return from available columns
    # Use only the latest row (last row)
    returns = []
    for col in available_returns:
        # Get the last valid value
        last_value = df[col].iloc[-1] if not df[col].empty else np.nan
        
        if pd.notna(last_value):
            returns.append(last_value)
    
    if not returns:
        logger.debug("No valid return values found")
        return 0.0
    
    # Average return (could be negative)
    avg_return = np.mean(returns)
    
    # Normalize to 0-100 scale
    # Strategy: use sigmoid-like normalization
    # - returns around 0% -> score around 50
    # - positive returns increase score
    # - negative returns decrease score
    
    # Using simple linear normalization with bounds
    # Assume realistic return range: -0.15 to 0.30 (i.e., -15% to 30%)
    # Scale: 0% return -> 50 score
    # +10% return -> 83 score (50 + 33)
    # -10% return -> 17 score (50 - 33)
    
    min_return = -0.15  # -15%
    max_return = 0.30   # 30%
    
    # Clamp return to bounds
    clamped_return = np.clip(avg_return, min_return, max_return)
    
    # Linear mapping to 0-100
    # Formula: score = 50 + (return / 0.15) * 50
    # But we want symmetric behavior around 50
    # score = 50 + (avg_return - 0) * (50 / 0.15)
    # Simplified: score = 50 + avg_return * 333.33
    
    score = 50 + (clamped_return - 0) * (50 / 0.15)
    
    # Clamp score to 0-100 range
    score = np.clip(score, 0, 100)
    
    logger.debug(f"Calculated momentum score: {score:.2f} from avg_return={avg_return:.4f}")
    
    return float(score)


def calculate_composite_score(
    technical_score: float,
    momentum_score: float,
    weights: Optional[Tuple[float, float]] = None
) -> float:
    """
    Calculate composite score combining technical and momentum scores.
    
    Formula:
    - Composite = (technical_normalized) * weight_tech + momentum * weight_mom
    - technical_normalized = (technical_score / 4) * 100
    - Default weights: 60% technical, 40% momentum
    
    Args:
        technical_score: Technical score from filters (0-4 range)
        momentum_score: Momentum score (0-100 range)
        weights: Optional tuple of (technical_weight, momentum_weight)
                 Default is (0.6, 0.4)
        
    Returns:
        Composite score in 0-100 range
        
    Example:
        >>> composite = calculate_composite_score(4, 80)
        >>> # Returns 92.0 (excellent score)
        >>> # Formula: (4/4)*100*0.6 + 80*0.4 = 60 + 32 = 92
    """
    # Use default weights if not provided
    if weights is None:
        weights = DEFAULT_WEIGHTS
    
    tech_weight, mom_weight = weights
    
    # Validate weights sum to 1.0 (approximately)
    weight_sum = tech_weight + mom_weight
    if not np.isclose(weight_sum, 1.0, atol=0.01):
        logger.warning(f"Weights sum to {weight_sum}, normalizing to 1.0")
        tech_weight = tech_weight / weight_sum
        mom_weight = mom_weight / weight_sum
    
    # Normalize technical score to 0-100 range
    # Technical score is 0-4, so divide by 4 and multiply by 100
    tech_normalized = (technical_score / 4.0) * 100.0
    
    # Calculate weighted composite
    composite = tech_normalized * tech_weight + momentum_score * mom_weight
    
    # Clamp to 0-100 range (handle edge cases)
    composite = np.clip(composite, 0, 100)
    
    logger.debug(
        f"Calculated composite score: {composite:.2f} "
        f"(tech={technical_score}, mom={momentum_score:.2f})"
    )
    
    return float(composite)


def rank_stocks(
    stock_data_dict: Dict[str, pd.DataFrame],
    top_n: int = 10
) -> List[str]:
    """
    Rank stocks by composite score and return top N.
    
    Process:
    1. For each stock, calculate momentum score
    2. Get technical score from DataFrame (or default to 0)
    3. Calculate composite score using weighted formula
    4. Sort stocks by composite score descending
    5. Return top N stock codes
    
    Args:
        stock_data_dict: Dictionary mapping stock codes to DataFrame
                        Each DataFrame should have:
                        - 'technical_score': from technical filters (0-4)
                        - 'return_5d': 5-day return percentage
                        - 'return_10d': optional 10-day return
        top_n: Number of top stocks to return (default: 10)
        
    Returns:
        List of stock codes ranked by composite score (highest first)
        Returns empty list if stock_data_dict is empty
        Returns fewer than top_n if pool is smaller
        
    Example:
        >>> stock_data = {
        >>>     '000001': pd.DataFrame({'technical_score': [4], 'return_5d': [0.10]})
        >>> }
        >>> ranked = rank_stocks(stock_data, top_n=10)
        >>> # Returns ['000001'] (top performer)
    """
    # Handle empty pool
    if not stock_data_dict:
        logger.info("Empty stock pool passed to rank_stocks")
        return []
    
    logger.info(f"Ranking {len(stock_data_dict)} stocks, returning top {top_n}")
    
    # Calculate scores for each stock
    stock_scores = []
    
    for code, df in stock_data_dict.items():
        # Get technical score (default to 0 if missing)
        if 'technical_score' in df.columns and not df.empty:
            # Use last row's technical score
            tech_score = df['technical_score'].iloc[-1]
            
            # Handle NaN values
            if pd.isna(tech_score):
                tech_score = 0.0
        else:
            tech_score = 0.0
            logger.debug(f"Stock {code} missing technical_score, using 0")
        
        # Calculate momentum score
        mom_score = calculate_momentum_score(df)
        
        # Calculate composite score
        composite = calculate_composite_score(tech_score, mom_score)
        
        stock_scores.append({
            'code': code,
            'composite_score': composite,
            'technical_score': tech_score,
            'momentum_score': mom_score
        })
    
    # Sort by composite score descending
    stock_scores.sort(key=lambda x: x['composite_score'], reverse=True)
    
    # Take top N (or fewer if pool is smaller)
    top_stocks = stock_scores[:min(top_n, len(stock_scores))]
    
    # Extract just the codes
    ranked_codes = [item['code'] for item in top_stocks]
    
    # Log results
    if ranked_codes:
        logger.info(
            f"Top {len(ranked_codes)} stocks: {ranked_codes[:5]}... "
            f"(best score: {top_stocks[0]['composite_score']:.2f})"
        )
    
    return ranked_codes


def get_stock_ranking_details(
    stock_data_dict: Dict[str, pd.DataFrame],
    top_n: int = 10
) -> List[Dict]:
    """
    Get detailed ranking information for top N stocks.
    
    Similar to rank_stocks but returns full score details instead of just codes.
    
    Args:
        stock_data_dict: Dictionary mapping stock codes to DataFrame
        top_n: Number of top stocks to return (default: 10)
        
    Returns:
        List of dicts with ranking details:
        - 'code': Stock code
        - 'composite_score': Overall score (0-100)
        - 'technical_score': Technical filter score (0-4)
        - 'momentum_score': Momentum score (0-100)
        - 'rank': Position in ranking (1 = best)
        
    Example:
        >>> details = get_stock_ranking_details(stock_data, top_n=5)
        >>> print(details[0])  # {'code': '000001', 'composite_score': 92.0, ...}
    """
    # Handle empty pool
    if not stock_data_dict:
        logger.info("Empty stock pool passed to get_stock_ranking_details")
        return []
    
    logger.info(f"Getting detailed ranking for {len(stock_data_dict)} stocks")
    
    # Calculate scores for each stock
    stock_scores = []
    
    for code, df in stock_data_dict.items():
        # Get technical score
        if 'technical_score' in df.columns and not df.empty:
            tech_score = df['technical_score'].iloc[-1]
            if pd.isna(tech_score):
                tech_score = 0.0
        else:
            tech_score = 0.0
        
        # Calculate momentum score
        mom_score = calculate_momentum_score(df)
        
        # Calculate composite score
        composite = calculate_composite_score(tech_score, mom_score)
        
        stock_scores.append({
            'code': code,
            'composite_score': composite,
            'technical_score': tech_score,
            'momentum_score': mom_score
        })
    
    # Sort by composite score descending
    stock_scores.sort(key=lambda x: x['composite_score'], reverse=True)
    
    # Take top N and add rank
    top_stocks = stock_scores[:min(top_n, len(stock_scores))]
    
    # Add rank number (1-based)
    for i, item in enumerate(top_stocks):
        item['rank'] = i + 1
    
    logger.info(f"Returned detailed ranking for {len(top_stocks)} stocks")
    
    return top_stocks