"""
Vectorized technical indicator calculations.

All calculations use pandas/numpy vectorized operations for performance.
No LLM is involved — these are pure mathematical computations.

Indicators implemented (Requirement 6.2):
  - 14-day RSI
  - 12/26/9 MACD (line, signal, histogram)
  - 20-day Bollinger Bands (upper, middle, lower)
  - 50-day Simple Moving Average
  - 200-day Simple Moving Average
  - 14-day Momentum

RSI classification (Requirement 6.3):
  - Overbought: RSI > 70
  - Oversold:   RSI < 30
  - Neutral:    30 ≤ RSI ≤ 70

Correctness invariant (Requirement 6.8 / Property 5):
  SMA50[i] == mean(close[i-49 : i+1])  for all i ≥ 49
"""
from __future__ import annotations

from typing import List, Literal, Optional

import numpy as np
import pandas as pd
import structlog

from app.agents.schemas import TechnicalIndicators

logger = structlog.get_logger(__name__)


def compute_indicators(close: pd.Series) -> TechnicalIndicators:
    """
    Compute all technical indicators from a closing price series.

    Args:
        close: pandas Series of daily closing prices, sorted ascending by date.
               Index should be DatetimeIndex.

    Returns a TechnicalIndicators object with all time-series arrays aligned
    to the same date index. NaN values are represented as None in the output
    lists for JSON serialisation compatibility.
    """
    if close.empty:
        raise ValueError("Cannot compute indicators on an empty price series.")

    dates = [d.strftime("%Y-%m-%d") for d in close.index]

    rsi = _compute_rsi(close, period=14)
    macd_line, macd_signal, macd_histogram = _compute_macd(close, fast=12, slow=26, signal=9)
    bb_upper, bb_middle, bb_lower = _compute_bollinger_bands(close, period=20, std_dev=2.0)
    sma_50 = _compute_sma(close, period=50)
    sma_200 = _compute_sma(close, period=200)
    momentum = _compute_momentum(close, period=14)

    logger.debug(
        "indicators_computed",
        data_points=len(close),
        current_rsi=float(rsi.iloc[-1]) if not rsi.empty and not pd.isna(rsi.iloc[-1]) else None,
    )

    return TechnicalIndicators(
        dates=dates,
        rsi_14=_to_nullable_list(rsi),
        macd_line=_to_nullable_list(macd_line),
        macd_signal=_to_nullable_list(macd_signal),
        macd_histogram=_to_nullable_list(macd_histogram),
        bb_upper=_to_nullable_list(bb_upper),
        bb_middle=_to_nullable_list(bb_middle),
        bb_lower=_to_nullable_list(bb_lower),
        sma_50=_to_nullable_list(sma_50),
        sma_200=_to_nullable_list(sma_200),
        momentum_14=_to_nullable_list(momentum),
    )


# ------------------------------------------------------------------ #
# Individual indicator functions
# ------------------------------------------------------------------ #

def _compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """
    Compute the Relative Strength Index (RSI).

    Formula:
      delta = close.diff()
      gain  = delta.clip(lower=0).rolling(period).mean()
      loss  = (-delta.clip(upper=0)).rolling(period).mean()
      rs    = gain / loss
      rsi   = 100 - (100 / (1 + rs))
    """
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(window=period, min_periods=period).mean()
    loss = (-delta.clip(upper=0)).rolling(window=period, min_periods=period).mean()

    # Avoid division by zero
    rs = gain / loss.replace(0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi


def _compute_macd(
    close: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """
    Compute MACD line, signal line, and histogram.

    Formula:
      ema_fast     = close.ewm(span=fast).mean()
      ema_slow     = close.ewm(span=slow).mean()
      macd_line    = ema_fast - ema_slow
      signal_line  = macd_line.ewm(span=signal).mean()
      histogram    = macd_line - signal_line
    """
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def _compute_bollinger_bands(
    close: pd.Series,
    period: int = 20,
    std_dev: float = 2.0,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """
    Compute Bollinger Bands (upper, middle, lower).

    Formula:
      middle = close.rolling(period).mean()
      std    = close.rolling(period).std()
      upper  = middle + std_dev * std
      lower  = middle - std_dev * std
    """
    middle = close.rolling(window=period, min_periods=period).mean()
    std = close.rolling(window=period, min_periods=period).std()
    upper = middle + std_dev * std
    lower = middle - std_dev * std
    return upper, middle, lower


def _compute_sma(close: pd.Series, period: int) -> pd.Series:
    """
    Compute Simple Moving Average.

    SMA[i] = mean(close[i-period+1 : i+1])

    This satisfies the computational correctness invariant (Requirement 6.8):
    For all i ≥ period-1: SMA[i] == mean(close[i-period+1 : i+1])
    """
    return close.rolling(window=period, min_periods=period).mean()


def _compute_momentum(close: pd.Series, period: int = 14) -> pd.Series:
    """
    Compute price momentum.

    Formula: momentum[i] = close[i] - close[i - period]
    """
    return close - close.shift(period)


# ------------------------------------------------------------------ #
# RSI classification (Requirement 6.3)
# ------------------------------------------------------------------ #

def classify_rsi(rsi_value: float) -> Literal["Overbought", "Oversold", "Neutral"]:
    """
    Classify an RSI value into one of three categories.

    Boundaries (Requirement 6.3):
      Overbought: RSI > 70
      Oversold:   RSI < 30
      Neutral:    30 ≤ RSI ≤ 70

    This function is deterministic and has no side effects (Property 6).
    """
    if rsi_value > 70.0:
        return "Overbought"
    elif rsi_value < 30.0:
        return "Oversold"
    else:
        return "Neutral"


def get_current_rsi(indicators: TechnicalIndicators) -> Optional[float]:
    """Return the most recent non-None RSI value from the indicators."""
    for val in reversed(indicators.rsi_14):
        if val is not None:
            return val
    return None


# ------------------------------------------------------------------ #
# Helpers
# ------------------------------------------------------------------ #

def _to_nullable_list(series: pd.Series) -> List[Optional[float]]:
    """
    Convert a pandas Series to a list of Optional[float].
    NaN values become None for JSON serialisation compatibility.
    """
    return [
        None if pd.isna(v) else round(float(v), 6)
        for v in series
    ]
