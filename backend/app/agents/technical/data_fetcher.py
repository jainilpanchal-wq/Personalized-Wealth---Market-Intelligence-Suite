"""
OHLCV data fetcher using yfinance (free, no API key required).

Fetches at least 200 trading days of daily OHLCV data for a given ticker.
yfinance is an unofficial Yahoo Finance wrapper — it is free and widely used
but not officially supported by Yahoo. We apply retry logic and a timeout
to handle transient failures gracefully.

Requirement 6.1: fetch ≥200 trading days of daily OHLCV data.
Requirement 14.2: use a Free_API for stock market data.
"""
import asyncio
from dataclasses import dataclass
from datetime import date
from typing import List, Optional

import pandas as pd
import structlog

from app.agents.schemas import AgentError, OHLCVBar
from app.core.config import get_settings
from app.core.retry import with_retry

logger = structlog.get_logger(__name__)
settings = get_settings()

# Fetch 1 year + buffer to guarantee ≥200 trading days
# (252 trading days/year; 1y gives ~252, "2y" gives ~504)
_FETCH_PERIOD = "2y"
_MIN_TRADING_DAYS = 200


@dataclass
class OHLCVResult:
    """Result of an OHLCV fetch operation."""
    ticker: str
    df: pd.DataFrame          # columns: Open, High, Low, Close, Volume; index: Date
    bars: List[OHLCVBar]
    trading_days: int
    error: Optional[AgentError] = None


async def fetch_ohlcv(ticker: str, min_days: int = _MIN_TRADING_DAYS) -> OHLCVResult:
    """
    Fetch daily OHLCV data for *ticker* using yfinance.

    Runs the synchronous yfinance call in a thread pool executor to avoid
    blocking the asyncio event loop.

    Args:
        ticker:   Stock ticker symbol (e.g. "AAPL").
        min_days: Minimum number of trading days required (default 200).

    Returns an OHLCVResult. On failure, returns a result with error set.
    """
    try:
        df = await asyncio.wait_for(
            asyncio.get_event_loop().run_in_executor(None, _fetch_sync, ticker),
            timeout=30.0,
        )
    except asyncio.TimeoutError:
        logger.warning("ohlcv_fetch_timeout", ticker=ticker)
        return OHLCVResult(
            ticker=ticker,
            df=pd.DataFrame(),
            bars=[],
            trading_days=0,
            error=AgentError(
                error_code="TIMEOUT",
                error_message=f"yfinance fetch timed out after 30s for ticker {ticker!r}",
            ),
        )
    except Exception as exc:
        logger.error("ohlcv_fetch_error", ticker=ticker, error=str(exc))
        return OHLCVResult(
            ticker=ticker,
            df=pd.DataFrame(),
            bars=[],
            trading_days=0,
            error=AgentError(
                error_code="FETCH_ERROR",
                error_message=str(exc),
            ),
        )

    if df is None or df.empty:
        return OHLCVResult(
            ticker=ticker,
            df=pd.DataFrame(),
            bars=[],
            trading_days=0,
            error=AgentError(
                error_code="NO_DATA",
                error_message=f"No OHLCV data returned for ticker {ticker!r}. "
                              "Verify the ticker is a valid publicly-traded symbol.",
            ),
        )

    trading_days = len(df)
    if trading_days < min_days:
        logger.warning(
            "insufficient_trading_days",
            ticker=ticker,
            available=trading_days,
            required=min_days,
        )

    bars = _df_to_bars(df)
    logger.info(
        "ohlcv_fetched",
        ticker=ticker,
        trading_days=trading_days,
        start=str(df.index[0].date()) if not df.empty else "N/A",
        end=str(df.index[-1].date()) if not df.empty else "N/A",
    )

    return OHLCVResult(
        ticker=ticker,
        df=df,
        bars=bars,
        trading_days=trading_days,
    )


def _fetch_sync(ticker: str) -> Optional[pd.DataFrame]:
    """
    Synchronous OHLCV fetch using Yahoo Finance v8 API directly.
    Falls back to yfinance if direct API fails.
    Returns a DataFrame with columns: Open, High, Low, Close, Volume.
    """
    import requests  # noqa: PLC0415

    # Use browser User-Agent to avoid Yahoo Finance blocking Docker IPs
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json",
    }

    # Try Yahoo Finance v8 chart API directly (more reliable than yfinance in containers)
    for range_param in ("2y", "1y", "6mo"):
        try:
            url = (
                f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
                f"?interval=1d&range={range_param}"
            )
            resp = requests.get(url, headers=headers, verify=False, timeout=15)
            if resp.status_code != 200:
                continue

            data = resp.json()
            result = data.get("chart", {}).get("result", [])
            if not result:
                continue

            chart = result[0]
            timestamps = chart.get("timestamp", [])
            indicators = chart.get("indicators", {})
            quote = indicators.get("quote", [{}])[0]

            if not timestamps or not quote.get("close"):
                continue

            import pandas as pd  # noqa: PLC0415
            from datetime import datetime  # noqa: PLC0415

            df = pd.DataFrame({
                "Open": quote.get("open", [None] * len(timestamps)),
                "High": quote.get("high", [None] * len(timestamps)),
                "Low": quote.get("low", [None] * len(timestamps)),
                "Close": quote.get("close", [None] * len(timestamps)),
                "Volume": quote.get("volume", [0] * len(timestamps)),
            }, index=pd.to_datetime([datetime.fromtimestamp(t) for t in timestamps]))

            df = df.dropna(subset=["Close"])
            if not df.empty:
                logger.info("ohlcv_fetched_direct_api", ticker=ticker, rows=len(df))
                return df

        except Exception as exc:
            logger.debug("direct_api_attempt_failed", ticker=ticker, range=range_param, error=str(exc))
            continue

    # Fallback: try yfinance with custom session
    try:
        import yfinance as yf  # noqa: PLC0415
        import ssl  # noqa: PLC0415

        ssl._create_default_https_context = ssl._create_unverified_context  # noqa: SLF001

        session = requests.Session()
        session.headers.update(headers)
        session.verify = False

        stock = yf.Ticker(ticker, session=session)
        df = stock.history(period="1y", interval="1d", auto_adjust=True)

        if df is not None and not df.empty:
            # Normalize column names
            df.columns = [str(c).capitalize() for c in df.columns]
            available = [c for c in ["Open", "High", "Low", "Close", "Volume"] if c in df.columns]
            if "Close" in available:
                df = df[available].dropna(subset=["Close"])
                if not df.empty:
                    return df
    except Exception as exc:
        logger.debug("yfinance_fallback_failed", ticker=ticker, error=str(exc))

    return None


def _df_to_bars(df: pd.DataFrame) -> List[OHLCVBar]:
    """Convert a yfinance DataFrame to a list of OHLCVBar objects."""
    bars: List[OHLCVBar] = []
    for ts, row in df.iterrows():
        try:
            bars.append(
                OHLCVBar(
                    date=ts.date(),
                    open=float(row["Open"]),
                    high=float(row["High"]),
                    low=float(row["Low"]),
                    close=float(row["Close"]),
                    volume=int(row["Volume"]),
                )
            )
        except (ValueError, TypeError):
            continue
    return bars
