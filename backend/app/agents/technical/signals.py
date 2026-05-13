"""
Technical signal detection for the last 5 trading days.

Detects the following signals (Requirement 6.4):
  - Golden Cross:           50-day SMA crosses above 200-day SMA
  - Death Cross:            50-day SMA crosses below 200-day SMA
  - MACD Bullish Crossover: MACD line crosses above signal line
  - MACD Bearish Crossover: MACD line crosses below signal line
  - BB Upper Breach:        Close price touches or exceeds upper Bollinger Band
  - BB Lower Breach:        Close price touches or falls below lower Bollinger Band

A "crossover" is defined as: the indicator was on one side of the threshold
on day N-1 and crossed to the other side on day N.
"""
from datetime import date
from typing import List, Optional

import pandas as pd
import structlog

from app.agents.schemas import TechnicalIndicators, TechnicalSignal

logger = structlog.get_logger(__name__)

# Number of recent trading days to scan for signals
SIGNAL_LOOKBACK_DAYS = 5


def detect_signals(
    indicators: TechnicalIndicators,
    close: pd.Series,
    lookback: int = SIGNAL_LOOKBACK_DAYS,
) -> List[TechnicalSignal]:
    """
    Detect technical signals in the most recent *lookback* trading days.

    Args:
        indicators: Computed TechnicalIndicators (from compute_indicators).
        close:      Closing price series aligned with indicators.
        lookback:   Number of recent days to scan (default 5).

    Returns a list of TechnicalSignal objects for each detected signal.
    """
    signals: List[TechnicalSignal] = []
    n = len(indicators.dates)

    if n < 2:
        return signals

    # Scan the last `lookback` days (but not the very first day — need a prior day)
    scan_start = max(1, n - lookback)

    for i in range(scan_start, n):
        day = _parse_date(indicators.dates[i])
        prev_day = _parse_date(indicators.dates[i - 1])

        # ---- Golden Cross / Death Cross ----
        sma50_now = indicators.sma_50[i]
        sma50_prev = indicators.sma_50[i - 1]
        sma200_now = indicators.sma_200[i]
        sma200_prev = indicators.sma_200[i - 1]

        if all(v is not None for v in [sma50_now, sma50_prev, sma200_now, sma200_prev]):
            # Golden Cross: SMA50 crosses above SMA200
            if sma50_prev <= sma200_prev and sma50_now > sma200_now:
                signals.append(TechnicalSignal(
                    signal_type="golden_cross",
                    detected_date=day,
                    description=(
                        f"Golden Cross detected on {day}: "
                        f"50-day SMA ({sma50_now:.2f}) crossed above "
                        f"200-day SMA ({sma200_now:.2f}). "
                        "Historically a bullish long-term signal."
                    ),
                ))

            # Death Cross: SMA50 crosses below SMA200
            elif sma50_prev >= sma200_prev and sma50_now < sma200_now:
                signals.append(TechnicalSignal(
                    signal_type="death_cross",
                    detected_date=day,
                    description=(
                        f"Death Cross detected on {day}: "
                        f"50-day SMA ({sma50_now:.2f}) crossed below "
                        f"200-day SMA ({sma200_now:.2f}). "
                        "Historically a bearish long-term signal."
                    ),
                ))

        # ---- MACD Crossovers ----
        macd_now = indicators.macd_line[i]
        macd_prev = indicators.macd_line[i - 1]
        sig_now = indicators.macd_signal[i]
        sig_prev = indicators.macd_signal[i - 1]

        if all(v is not None for v in [macd_now, macd_prev, sig_now, sig_prev]):
            # Bullish crossover: MACD crosses above signal line
            if macd_prev <= sig_prev and macd_now > sig_now:
                signals.append(TechnicalSignal(
                    signal_type="macd_bullish_crossover",
                    detected_date=day,
                    description=(
                        f"MACD Bullish Crossover on {day}: "
                        f"MACD ({macd_now:.4f}) crossed above signal ({sig_now:.4f}). "
                        "Short-term bullish momentum signal."
                    ),
                ))

            # Bearish crossover: MACD crosses below signal line
            elif macd_prev >= sig_prev and macd_now < sig_now:
                signals.append(TechnicalSignal(
                    signal_type="macd_bearish_crossover",
                    detected_date=day,
                    description=(
                        f"MACD Bearish Crossover on {day}: "
                        f"MACD ({macd_now:.4f}) crossed below signal ({sig_now:.4f}). "
                        "Short-term bearish momentum signal."
                    ),
                ))

        # ---- Bollinger Band Breaches ----
        close_val = close.iloc[i] if i < len(close) else None
        bb_upper_val = indicators.bb_upper[i]
        bb_lower_val = indicators.bb_lower[i]

        if close_val is not None and bb_upper_val is not None:
            if close_val >= bb_upper_val:
                signals.append(TechnicalSignal(
                    signal_type="bb_upper_breach",
                    detected_date=day,
                    description=(
                        f"Bollinger Band Upper Breach on {day}: "
                        f"Close ({close_val:.2f}) ≥ Upper Band ({bb_upper_val:.2f}). "
                        "Price may be overextended; potential reversal zone."
                    ),
                ))

        if close_val is not None and bb_lower_val is not None:
            if close_val <= bb_lower_val:
                signals.append(TechnicalSignal(
                    signal_type="bb_lower_breach",
                    detected_date=day,
                    description=(
                        f"Bollinger Band Lower Breach on {day}: "
                        f"Close ({close_val:.2f}) ≤ Lower Band ({bb_lower_val:.2f}). "
                        "Price may be oversold; potential support zone."
                    ),
                ))

    if signals:
        logger.info(
            "signals_detected",
            count=len(signals),
            types=[s.signal_type for s in signals],
        )
    else:
        logger.debug("no_signals_detected", lookback=lookback)

    return signals


def _parse_date(date_str: str) -> date:
    """Parse an ISO date string to a date object."""
    return date.fromisoformat(date_str)
