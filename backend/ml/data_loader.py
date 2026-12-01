"""
data_loader.py - High Performance Financial Telemetry Data Pipeline
Provides resilient data fetching for stock tickers using yfinance,
with automated data normalization, technical indicators, and offline fallback cache.
"""

import os
import math
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

# Fallback base market profiles for prominent benchmark assets
ASSET_PROFILES = {
    'AAPL': {
        'fullName': 'Apple Inc.',
        'exchange': 'NASDAQ',
        'currency': '$',
        'baseClose': 354.80,
        'baseVolume': 54200000,
        'annualVol': 0.22,
        'high52': 365.00,
        'low52': 215.00,
    },
    'MSFT': {
        'fullName': 'Microsoft Corporation',
        'exchange': 'NASDAQ',
        'currency': '$',
        'baseClose': 490.90,
        'baseVolume': 21400000,
        'annualVol': 0.20,
        'high52': 505.00,
        'low52': 385.00,
    },
    'NVDA': {
        'fullName': 'NVIDIA Corporation',
        'exchange': 'NASDAQ',
        'currency': '$',
        'baseClose': 151.70,
        'baseVolume': 89400000,
        'annualVol': 0.45,
        'high52': 155.00,
        'low52': 75.00,
    },
    'GOOGL': {
        'fullName': 'Alphabet Inc.',
        'exchange': 'NASDAQ',
        'currency': '$',
        'baseClose': 292.90,
        'baseVolume': 28600000,
        'annualVol': 0.24,
        'high52': 305.00,
        'low52': 150.00,
    },
    'AMZN': {
        'fullName': 'Amazon.com Inc.',
        'exchange': 'NASDAQ',
        'currency': '$',
        'baseClose': 257.40,
        'baseVolume': 42100000,
        'annualVol': 0.26,
        'high52': 265.00,
        'low52': 165.00,
    },
    'TSLA': {
        'fullName': 'Tesla Inc.',
        'exchange': 'NASDAQ',
        'currency': '$',
        'baseClose': 412.90,
        'baseVolume': 65800000,
        'annualVol': 0.48,
        'high52': 488.00,
        'low52': 138.80,
    },
    'META': {
        'fullName': 'Meta Platforms Inc.',
        'exchange': 'NASDAQ',
        'currency': '$',
        'baseClose': 633.70,
        'baseVolume': 16500000,
        'annualVol': 0.30,
        'high52': 640.00,
        'low52': 450.00,
    },
    'NFLX': {
        'fullName': 'Netflix Inc.',
        'exchange': 'NASDAQ',
        'currency': '$',
        'baseClose': 890.10,
        'baseVolume': 4200000,
        'annualVol': 0.28,
        'high52': 910.00,
        'low52': 460.00,
    },
    'AMD': {
        'fullName': 'Advanced Micro Devices',
        'exchange': 'NASDAQ',
        'currency': '$',
        'baseClose': 434.80,
        'baseVolume': 48000000,
        'annualVol': 0.40,
        'high52': 445.00,
        'low52': 120.00,
    },
    'SPY': {
        'fullName': 'SPDR S&P 500 ETF Trust',
        'exchange': 'NYSE Arca',
        'currency': '$',
        'baseClose': 734.30,
        'baseVolume': 58000000,
        'annualVol': 0.12,
        'high52': 740.00,
        'low52': 550.00,
    },
    'QQQ': {
        'fullName': 'Invesco QQQ Trust',
        'exchange': 'NASDAQ',
        'currency': '$',
        'baseClose': 660.30,
        'baseVolume': 38000000,
        'annualVol': 0.16,
        'high52': 670.00,
        'low52': 480.00,
    },
    'RELIANCE.NS': {
        'fullName': 'Reliance Industries Ltd.',
        'exchange': 'NSE',
        'currency': '₹',
        'baseClose': 1383.40,
        'baseVolume': 6850000,
        'annualVol': 0.18,
        'high52': 1608.00,
        'low52': 1100.00,
    },
    'TCS.NS': {
        'fullName': 'Tata Consultancy Services',
        'exchange': 'NSE',
        'currency': '₹',
        'baseClose': 2600.20,
        'baseVolume': 2340000,
        'annualVol': 0.16,
        'high52': 4585.00,
        'low52': 2400.00,
    },
    'HDFCBANK.NS': {
        'fullName': 'HDFC Bank Limited',
        'exchange': 'NSE',
        'currency': '₹',
        'baseClose': 874.30,
        'baseVolume': 18500000,
        'annualVol': 0.18,
        'high52': 1000.00,
        'low52': 700.00,
    },
    'INFY.NS': {
        'fullName': 'Infosys Limited',
        'exchange': 'NSE',
        'currency': '₹',
        'baseClose': 1184.40,
        'baseVolume': 7400000,
        'annualVol': 0.20,
        'high52': 1990.00,
        'low52': 1100.00,
    },
    'ICICIBANK.NS': {
        'fullName': 'ICICI Bank Limited',
        'exchange': 'NSE',
        'currency': '₹',
        'baseClose': 1685.10,
        'baseVolume': 12400000,
        'annualVol': 0.19,
        'high52': 1750.00,
        'low52': 1000.00,
    },
    'SBIN.NS': {
        'fullName': 'State Bank of India',
        'exchange': 'NSE',
        'currency': '₹',
        'baseClose': 1164.50,
        'baseVolume': 16200000,
        'annualVol': 0.22,
        'high52': 1250.00,
        'low52': 600.00,
    },
    'TMPV.NS': {
        'fullName': 'Tata Motors Passenger Vehicles',
        'exchange': 'NSE',
        'currency': '₹',
        'baseClose': 260.85,
        'baseVolume': 14200000,
        'annualVol': 0.28,
        'high52': 450.00,
        'low52': 240.00,
    },
    'ITC.NS': {
        'fullName': 'ITC Limited',
        'exchange': 'NSE',
        'currency': '₹',
        'baseClose': 310.50,
        'baseVolume': 11800000,
        'annualVol': 0.14,
        'high52': 528.00,
        'low52': 300.00,
    },
    'BHARTIARTL.NS': {
        'fullName': 'Bharti Airtel Limited',
        'exchange': 'NSE',
        'currency': '₹',
        'baseClose': 2146.30,
        'baseVolume': 6500000,
        'annualVol': 0.17,
        'high52': 2200.00,
        'low52': 1200.00,
    },
    'WIPRO.NS': {
        'fullName': 'Wipro Limited',
        'exchange': 'NSE',
        'currency': '₹',
        'baseClose': 193.50,
        'baseVolume': 8900000,
        'annualVol': 0.22,
        'high52': 300.00,
        'low52': 170.00,
    },
    'BAJFINANCE.NS': {
        'fullName': 'Bajaj Finance Limited',
        'exchange': 'NSE',
        'currency': '₹',
        'baseClose': 1097.40,
        'baseVolume': 1400000,
        'annualVol': 0.21,
        'high52': 1400.00,
        'low52': 900.00,
    },
    'BTC-USD': {
        'fullName': 'Bitcoin USD',
        'exchange': 'Crypto',
        'currency': '$',
        'baseClose': 58500.00,
        'baseVolume': 42000000000,
        'annualVol': 0.55,
        'high52': 108000.00,
        'low52': 50000.00,
    }
}


def get_asset_profile(ticker: str) -> dict:
    """Returns profile metadata (currency, company name, exchange) for any ticker."""
    t_clean = ticker.strip().upper()
    if t_clean in ASSET_PROFILES:
        return ASSET_PROFILES[t_clean]

    is_in = t_clean.endswith('.NS') or t_clean.endswith('.BO')
    clean_display = t_clean.replace('.NS', '').replace('.BO', '')

    # Attempt live metadata discovery via yfinance
    try:
        import yfinance as yf
        t = yf.Ticker(t_clean)
        fi = getattr(t, "fast_info", None)
        inf = getattr(t, "info", None) or {}

        name = inf.get("longName") or inf.get("shortName") or (fi.get("symbol") if hasattr(fi, "get") else clean_display)
        raw_curr = (getattr(fi, "currency", None) or inf.get("currency") or ("INR" if is_in else "USD")).upper()
        curr_map = {"USD": "$", "US$": "$", "INR": "₹", "EUR": "€", "GBP": "£", "JPY": "¥", "CAD": "C$", "AUD": "A$"}
        currency = curr_map.get(raw_curr, raw_curr)

        last_p = getattr(fi, "last_price", None) or inf.get("regularMarketPrice") or inf.get("currentPrice")
        exchange = getattr(fi, "exchange", None) or inf.get("exchange") or ("NSE" if is_in else "Global Market")
        w52_h = getattr(fi, "year_high", None) or inf.get("fiftyTwoWeekHigh")
        w52_l = getattr(fi, "year_low", None) or inf.get("fiftyTwoWeekLow")

        if last_p is not None and float(last_p) > 0:
            last_p = float(last_p)
            w52_h = float(w52_h) if w52_h else last_p * 1.25
            w52_l = float(w52_l) if w52_l else last_p * 0.75
            profile = {
                'fullName': name or clean_display,
                'exchange': exchange,
                'currency': currency,
                'baseClose': round(last_p, 2),
                'baseVolume': int(getattr(fi, "last_volume", 15000000) or 15000000),
                'annualVol': 0.25,
                'high52': round(w52_h, 2),
                'low52': round(w52_l, 2),
            }
            ASSET_PROFILES[t_clean] = profile
            return profile
    except Exception:
        pass

    # Generic calibrated profile for any custom ticker
    return {
        'fullName': clean_display,
        'exchange': 'NSE' if is_in else 'Global Market',
        'currency': '₹' if is_in else '$',
        'baseClose': 150.0,
        'baseVolume': 15000000,
        'annualVol': 0.25,
        'high52': 180.0,
        'low52': 110.0,
    }


def generate_synthetic_historical_data(ticker: str, periods: int = 250) -> pd.DataFrame:
    """
    Generates a deterministic, realistic geometric Brownian motion price series
    when live financial network access is restricted or offline.
    """
    profile = get_asset_profile(ticker)
    base_close = profile['baseClose']
    annual_vol = profile['annualVol']
    daily_vol = annual_vol / math.sqrt(252)
    daily_drift = 0.10 / 252  # 10% annualized expected drift

    # Seed deterministically by ticker string for stability across consecutive calls
    seed = sum(ord(c) for c in ticker.upper())
    np.random.seed(seed)

    end_date = datetime.now()
    dates = pd.bdate_range(end=end_date, periods=periods)

    # Random returns
    returns = np.random.normal(loc=daily_drift, scale=daily_vol, size=periods)
    # Anchor the final price around baseClose
    cum_returns = np.cumsum(returns)
    prices = base_close * np.exp(cum_returns - cum_returns[-1])

    # Construct OHLCV
    highs = prices * (1 + np.abs(np.random.normal(0, 0.008, size=periods)))
    lows = prices * (1 - np.abs(np.random.normal(0, 0.008, size=periods)))
    opens = (highs + lows) / 2 + np.random.normal(0, prices * 0.003, size=periods)
    volumes = np.random.normal(loc=profile['baseVolume'], scale=profile['baseVolume'] * 0.2, size=periods)
    volumes = np.maximum(volumes, 10000).astype(int)

    df = pd.DataFrame({
        'Open': opens,
        'High': highs,
        'Low': lows,
        'Close': prices,
        'Volume': volumes
    }, index=dates)

    # Clean ordering
    df['High'] = df[['Open', 'High', 'Close']].max(axis=1)
    df['Low'] = df[['Open', 'Low', 'Close']].min(axis=1)
    return df


def fetch_stock_data(ticker: str = "AAPL", period: str = "1y", interval: str = "1d") -> pd.DataFrame:
    """
    Fetches real-world historical market prices via yfinance.
    Falls back smoothly to high-fidelity calibrated historical simulation if yfinance is unreachable.
    """
    ticker_clean = ticker.strip().upper()
    df = None
    source = "synthetic"

    try:
        import yfinance as yf
        t = yf.Ticker(ticker_clean)
        df_download = t.history(period=period, interval=interval)
        if df_download is not None and not df_download.empty and len(df_download) >= 30:
            df = df_download.copy()
            # Handle multi-level columns if present
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            source = "live"
            try:
                latest_close = float(df['Close'].iloc[-1])
                curr = get_asset_profile(ticker_clean)
                curr['baseClose'] = round(latest_close, 2)
                if 'High' in df.columns:
                    curr['high52'] = round(float(df['High'].max()), 2)
                if 'Low' in df.columns:
                    curr['low52'] = round(float(df['Low'].min()), 2)
                ASSET_PROFILES[ticker_clean] = curr
            except Exception:
                pass
    except Exception:
        # Network unreachable or yahoo rate limit
        df = None
        source = "synthetic"

    if df is None or df.empty or len(df) < 30:
        df = generate_synthetic_historical_data(ticker_clean, periods=252)
        source = "synthetic"

    # Format dataframe
    cols = ['Open', 'High', 'Low', 'Close', 'Volume']
    for c in cols:
        if c not in df.columns and c.lower() in df.columns:
            df[c] = df[c.lower()]

    df = df[cols].dropna()
    df = df.sort_index()
    df.attrs["data_source"] = source
    return df


def get_stock_summary(ticker: str = "AAPL") -> dict:
    """
    Extracts summary metrics required by the Overview terminal interface:
    current_close, day_low, day_high, 52_week_low, 52_week_high, volume, currency.
    """
    df = fetch_stock_data(ticker, period="1y")
    profile = get_asset_profile(ticker)

    latest = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else latest

    current_close = float(latest['Close'])
    prev_close = float(prev['Close'])
    day_open = float(latest['Open'])
    day_high = float(latest['High'])
    day_low = float(latest['Low'])
    volume = int(latest['Volume'])

    # 52 week metrics over available window
    w52_high = float(df['High'].max())
    w52_low = float(df['Low'].min())

    change = current_close - prev_close
    change_pct = (change / prev_close * 100) if prev_close > 0 else 0.0

    return {
        'ticker': ticker.upper(),
        'company_name': profile['fullName'],
        'exchange': profile['exchange'],
        'currency': profile['currency'],
        'current_close': round(current_close, 2),
        'previous_close': round(prev_close, 2),
        'day_open': round(day_open, 2),
        'day_high': round(day_high, 2),
        'day_low': round(day_low, 2),
        'volume': volume,
        '52_week_high': round(w52_high, 2),
        '52_week_low': round(w52_low, 2),
        'change': round(change, 2),
        'change_percent': round(change_pct, 2),
        'is_positive': change >= 0,
        'data_source': df.attrs.get('data_source', 'unknown')
    }
