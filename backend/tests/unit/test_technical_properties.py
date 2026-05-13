"""
Property-based tests for the Technical Analysis Engine.

Properties covered:
  Property 5: SMA Computational Correctness     (Requirement 6.8)
  Property 6: RSI Classification Boundary Invariant (Requirement 6.3)
"""
import sys
import os
from typing import List

import pytest
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

try:
    from hypothesis import given, settings, HealthCheck
    from hypothesis import strategies as st
    HYPOTHESIS_AVAILABLE = True
except ImportError:
    HYPOTHESIS_AVAILABLE = False

pytestmark = pytest.mark.skipif(
    not HYPOTHESIS_AVAILABLE,
    reason="hypothesis not installed",
)

from app.agents.technical.indicators import (
    _compute_sma,
    _compute_rsi,
    _compute_macd,
    _compute_bollinger_bands,
    _compute_momentum,
    classify_rsi,
    compute_indicators,
)


# ------------------------------------------------------------------ #
# Property 5: SMA Computational Correctness
# ------------------------------------------------------------------ #

@given(
    closes=st.lists(
        st.floats(
            min_value=1.0,
            max_value=10_000.0,
            allow_nan=False,
            allow_infinity=False,
        ),
        min_size=51,   # Need at least 51 values to have one valid SMA-50
        max_size=500,
    )
)
@settings(
    max_examples=100,
    suppress_health_check=[HealthCheck.too_slow],
    deadline=10_000,
)
def test_sma_50_computational_correctness(closes: List[float]) -> None:
    """
    Feature: wealth-market-intelligence-suite, Property 5: SMA Computational Correctness
    Validates: Requirements 6.8

    For any OHLCV dataset with ≥50 trading days, the computed 50-day SMA
    value on any given day SHALL equal the arithmetic mean of the closing
    prices for the 50 preceding trading days.

    Invariant: SMA50[i] == mean(close[i-49 : i+1])  for all i ≥ 49
    """
    close_series = pd.Series(closes, dtype=float)
    computed_sma = _compute_sma(close_series, period=50)

    # Check every index where SMA is defined (index >= 49)
    for i in range(49, len(closes)):
        expected = np.mean(closes[i - 49 : i + 1])  # mean of 50 values
        actual = computed_sma.iloc[i]

        assert not pd.isna(actual), (
            f"SMA50 should not be NaN at index {i} (have {i+1} data points)"
        )
        assert abs(float(actual) - expected) < 1e-6, (
            f"SMA50 mismatch at index {i}: "
            f"expected {expected:.8f}, got {float(actual):.8f}, "
            f"diff={abs(float(actual) - expected):.2e}"
        )


@given(
    closes=st.lists(
        st.floats(min_value=1.0, max_value=10_000.0, allow_nan=False, allow_infinity=False),
        min_size=201,
        max_size=500,
    )
)
@settings(max_examples=50, suppress_health_check=[HealthCheck.too_slow], deadline=10_000)
def test_sma_200_computational_correctness(closes: List[float]) -> None:
    """
    Feature: wealth-market-intelligence-suite, Property 5 (SMA-200 variant)
    Validates: Requirements 6.8

    SMA200[i] == mean(close[i-199 : i+1])  for all i ≥ 199
    """
    close_series = pd.Series(closes, dtype=float)
    computed_sma = _compute_sma(close_series, period=200)

    for i in range(199, len(closes)):
        expected = np.mean(closes[i - 199 : i + 1])
        actual = computed_sma.iloc[i]
        assert not pd.isna(actual)
        assert abs(float(actual) - expected) < 1e-6, (
            f"SMA200 mismatch at index {i}: expected {expected:.8f}, got {float(actual):.8f}"
        )


# ------------------------------------------------------------------ #
# Property 6: RSI Classification Boundary Invariant
# ------------------------------------------------------------------ #

@given(
    rsi_value=st.floats(min_value=0.0, max_value=100.0, allow_nan=False)
)
@settings(max_examples=200, deadline=5_000)
def test_rsi_classification_boundary_invariant(rsi_value: float) -> None:
    """
    Feature: wealth-market-intelligence-suite, Property 6: RSI Classification Boundary Invariant
    Validates: Requirements 6.3

    For any RSI value in [0, 100]:
      - Exactly one classification is returned
      - No overlap or gap at boundaries 30 and 70
      - Classification is deterministic (same input → same output)
    """
    result = classify_rsi(rsi_value)

    # Exactly one of the three valid values
    assert result in ("Overbought", "Oversold", "Neutral"), (
        f"classify_rsi({rsi_value}) returned unexpected value: {result!r}"
    )

    # Boundary correctness
    if rsi_value > 70.0:
        assert result == "Overbought", (
            f"RSI={rsi_value} > 70 should be Overbought, got {result!r}"
        )
    elif rsi_value < 30.0:
        assert result == "Oversold", (
            f"RSI={rsi_value} < 30 should be Oversold, got {result!r}"
        )
    else:
        assert result == "Neutral", (
            f"RSI={rsi_value} in [30, 70] should be Neutral, got {result!r}"
        )

    # Determinism: calling twice with same input returns same result
    result2 = classify_rsi(rsi_value)
    assert result == result2, "classify_rsi must be deterministic"


# ------------------------------------------------------------------ #
# Example-based unit tests
# ------------------------------------------------------------------ #

def _make_close(n: int = 300, start: float = 100.0, trend: float = 0.1) -> pd.Series:
    """Generate a synthetic price series with a slight upward trend."""
    prices = [start + i * trend + np.random.normal(0, 0.5) for i in range(n)]
    return pd.Series(prices, dtype=float)


def test_rsi_boundary_values() -> None:
    """Test exact boundary values for RSI classification."""
    assert classify_rsi(70.0) == "Neutral"    # exactly 70 → Neutral (not Overbought)
    assert classify_rsi(70.001) == "Overbought"
    assert classify_rsi(30.0) == "Neutral"    # exactly 30 → Neutral (not Oversold)
    assert classify_rsi(29.999) == "Oversold"
    assert classify_rsi(50.0) == "Neutral"
    assert classify_rsi(0.0) == "Oversold"
    assert classify_rsi(100.0) == "Overbought"


def test_sma_nan_for_insufficient_data() -> None:
    """SMA should be NaN for indices with insufficient data."""
    close = pd.Series([100.0] * 30)
    sma50 = _compute_sma(close, period=50)
    # All values should be NaN since we have fewer than 50 data points
    assert sma50.isna().all(), "SMA50 should be all NaN with only 30 data points"


def test_sma_first_valid_index() -> None:
    """SMA-50 should first be valid at index 49 (0-indexed)."""
    close = pd.Series([float(i + 1) for i in range(100)])
    sma50 = _compute_sma(close, period=50)
    assert pd.isna(sma50.iloc[48]), "SMA50 at index 48 should be NaN"
    assert not pd.isna(sma50.iloc[49]), "SMA50 at index 49 should be valid"
    # First valid SMA50 = mean(1..50) = 25.5
    assert abs(sma50.iloc[49] - 25.5) < 1e-6


def test_macd_line_is_ema_difference() -> None:
    """MACD line should equal EMA12 - EMA26."""
    close = _make_close(300)
    macd_line, signal, histogram = _compute_macd(close)
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    expected_macd = ema12 - ema26
    pd.testing.assert_series_equal(macd_line, expected_macd, check_names=False)


def test_bollinger_bands_symmetry() -> None:
    """Upper and lower bands should be equidistant from the middle band."""
    close = _make_close(100)
    upper, middle, lower = _compute_bollinger_bands(close, period=20)
    # upper - middle == middle - lower (within floating point tolerance)
    diff_upper = (upper - middle).dropna()
    diff_lower = (middle - lower).dropna()
    pd.testing.assert_series_equal(
        diff_upper.round(8),
        diff_lower.round(8),
        check_names=False,
    )


def test_momentum_formula() -> None:
    """Momentum[i] should equal close[i] - close[i-14]."""
    close = pd.Series([float(i) for i in range(50)])
    momentum = _compute_momentum(close, period=14)
    for i in range(14, len(close)):
        expected = close.iloc[i] - close.iloc[i - 14]
        assert abs(momentum.iloc[i] - expected) < 1e-9


def test_compute_indicators_returns_aligned_series() -> None:
    """All indicator series should have the same length as the input."""
    close = _make_close(300)
    close.index = pd.date_range("2023-01-01", periods=300, freq="B")
    indicators = compute_indicators(close)

    n = len(close)
    assert len(indicators.dates) == n
    assert len(indicators.rsi_14) == n
    assert len(indicators.macd_line) == n
    assert len(indicators.sma_50) == n
    assert len(indicators.sma_200) == n
    assert len(indicators.bb_upper) == n
    assert len(indicators.momentum_14) == n


def test_compute_indicators_sma50_correctness_spot_check() -> None:
    """Spot-check SMA50 correctness on a known price series."""
    prices = [float(i + 1) for i in range(200)]
    close = pd.Series(prices)
    close.index = pd.date_range("2023-01-01", periods=200, freq="B")
    indicators = compute_indicators(close)

    # SMA50 at index 49 = mean(1..50) = 25.5
    assert indicators.sma_50[49] is not None
    assert abs(indicators.sma_50[49] - 25.5) < 1e-4

    # SMA50 at index 99 = mean(51..100) = 75.5
    assert indicators.sma_50[99] is not None
    assert abs(indicators.sma_50[99] - 75.5) < 1e-4
