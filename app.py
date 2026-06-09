import os
import io
import json
import time
import asyncio
import logging
import traceback
from typing import Dict, List, Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

import pandas as pd
import numpy as np
import yfinance as yf

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("trading_backtester")

# Configure yfinance cache to be local to prevent Windows AppData permission/path characters errors (Errno 22)
try:
    cache_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".cache")
    os.makedirs(cache_dir, exist_ok=True)
    yf.set_tz_cache_location(cache_dir)
    logger.info(f"yfinance timezone cache set to {cache_dir}")
except Exception as e:
    logger.warning(f"Failed to set yfinance timezone cache location: {e}")

app = FastAPI(title="Python Trading Backtester Backend")

# Enable CORS for development flexibility
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Safe exec function to run the strategy
def run_strategy_safely(script_code: str, df: pd.DataFrame, initial_capital: float):
    # Ensure dataframe is copied so strategy doesn't mess up original df unintentionally
    df_copy = df.copy()
    
    # Prepare a restricted global environment for exec
    allowed_globals = {
        "pd": pd,
        "np": np,
        "__builtins__": __builtins__,
        "print": logger.info,
    }
    
    local_vars = {}
    
    try:
        # Execute the python script code
        exec(script_code, allowed_globals, local_vars)
        
        # Verify the function is defined
        if "backtest_strategy" not in local_vars:
            raise ValueError("The script does not define a function named 'backtest_strategy'")
        
        strategy_func = local_vars["backtest_strategy"]
        
        # Execute the function
        trades, equity, signals = strategy_func(df_copy, initial_capital)
        
        # Validate return values
        if not isinstance(trades, list):
            raise TypeError("backtest_strategy must return a list of trades as the first value")
        if not isinstance(equity, (list, pd.Series, np.ndarray)):
            raise TypeError("backtest_strategy must return a list/series of portfolio equity values as the second value")
        if not isinstance(signals, (list, pd.Series, np.ndarray)):
            raise TypeError("backtest_strategy must return a list/series of signals as the third value")
            
        # Ensure lengths match the dataframe
        if len(equity) != len(df):
            raise ValueError(f"Length of equity curve ({len(equity)}) does not match DataFrame length ({len(df)})")
        if len(signals) != len(df):
            raise ValueError(f"Length of signals ({len(signals)}) does not match DataFrame length ({len(df)})")
            
        return list(trades), list(equity), list(signals)
        
    except Exception as e:
        error_msg = traceback.format_exc()
        logger.error(f"Error executing strategy script: {error_msg}")
        raise HTTPException(status_code=422, detail={
            "message": str(e),
            "traceback": error_msg
        })

# Pre-calculate common indicators on the dataframe
def precalculate_indicators(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
        
    close = df['Close']
    high = df['High']
    low = df['Low']
    
    # SMA
    df['SMA_20'] = close.rolling(window=20).mean()
    df['SMA_50'] = close.rolling(window=50).mean()
    df['SMA_200'] = close.rolling(window=200).mean()
    
    # EMA
    df['EMA_9'] = close.ewm(span=9, adjust=False).mean()
    df['EMA_21'] = close.ewm(span=21, adjust=False).mean()
    df['EMA_50'] = close.ewm(span=50, adjust=False).mean()
    df['EMA_200'] = close.ewm(span=200, adjust=False).mean()
    
    # RSI (14)
    delta = close.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss.replace(0, np.nan)
    df['RSI_14'] = 100 - (100 / (1 + rs))
    df['RSI_14'] = df['RSI_14'].fillna(50)  # Neutral fill
    
    # MACD (12, 26, 9)
    ema_12 = close.ewm(span=12, adjust=False).mean()
    ema_26 = close.ewm(span=26, adjust=False).mean()
    df['MACD'] = ema_12 - ema_26
    df['MACD_signal'] = df['MACD'].ewm(span=9, adjust=False).mean()
    df['MACD_hist'] = df['MACD'] - df['MACD_signal']
    
    # Bollinger Bands (20, 2)
    df['BB_middle'] = df['SMA_20']
    bb_std = close.rolling(window=20).std()
    df['BB_upper'] = df['BB_middle'] + (bb_std * 2)
    df['BB_lower'] = df['BB_middle'] - (bb_std * 2)
    
    # ATR (14)
    tr1 = high - low
    tr2 = (high - close.shift()).abs()
    tr3 = (low - close.shift()).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    df['ATR_14'] = tr.rolling(window=14).mean().fillna(0)
    
    # Fill any NaNs
    df = df.ffill().bfill().fillna(0)
    
    return df

@app.post("/api/backtest")
async def backtest(data: Dict[str, Any]):
    symbol = data.get("symbol", "^NSEI").strip()
    timeframe = data.get("timeframe", "1d").strip()
    start_date = data.get("start_date", "").strip()
    end_date = data.get("end_date", "").strip()
    initial_capital = float(data.get("initial_capital", 100000))
    python_code = data.get("python_code", "").strip()
    
    if not python_code:
        raise HTTPException(status_code=400, detail="Python code script is required for backtesting.")
        
    # Date validation to prevent Windows OSError (negative timestamp)
    if start_date:
        try:
            start_parts = start_date.split('-')
            if len(start_parts) >= 1:
                start_year = int(start_parts[0])
                if start_year < 1970:
                    raise HTTPException(
                        status_code=400,
                        detail="Start date must be 1970-01-02 or later. Windows systems do not support backtesting dates prior to the 1970 epoch."
                    )
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid start date format. Please use YYYY-MM-DD.")
            
    if end_date:
        try:
            end_parts = end_date.split('-')
            if len(end_parts) >= 1:
                end_year = int(end_parts[0])
                if end_year < 1970:
                    raise HTTPException(
                        status_code=400,
                        detail="End date must be 1970-01-02 or later. Windows systems do not support backtesting dates prior to the 1970 epoch."
                    )
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid end date format. Please use YYYY-MM-DD.")

    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=400, detail="Start date cannot be after End date.")
        
    logger.info(f"Backtesting {symbol} on {timeframe} from {start_date} to {end_date} with capital {initial_capital}")
    
    try:
        # Fetch data via yfinance (run in background thread)
        ticker = yf.Ticker(symbol)
        
        if start_date and end_date:
            df = await asyncio.to_thread(ticker.history, start=start_date, end=end_date, interval=timeframe)
        else:
            if timeframe == "1m":
                period = "5d"
            elif timeframe in ["5m", "15m", "30m", "60m", "1h"]:
                period = "1mo"
            else:
                period = "1y"
            df = await asyncio.to_thread(ticker.history, period=period, interval=timeframe)
            
        if df.empty:
            raise HTTPException(status_code=400, detail=f"No historical price data found for symbol '{symbol}' with interval '{timeframe}'. Please verify the symbol and check if the date range matches Yahoo Finance limits (e.g. 1m data is restricted to the last 7 days).")
            
        # Add pre-calculated technical indicators
        df = precalculate_indicators(df)
        
        # Execute the python strategy script (run in background thread)
        trades, equity, signals = await asyncio.to_thread(run_strategy_safely, python_code, df, initial_capital)
        
        # Calculate performance metrics
        final_capital = equity[-1] if equity else initial_capital
        net_profit = final_capital - initial_capital
        net_profit_pct = (net_profit / initial_capital) * 100 if initial_capital > 0 else 0.0
        
        total_trades = len(trades)
        winning_trades = sum(1 for t in trades if t.get('pnl', 0) > 0)
        losing_trades = sum(1 for t in trades if t.get('pnl', 0) <= 0)
        win_rate = (winning_trades / total_trades) * 100 if total_trades > 0 else 0.0
        
        # Max drawdown
        equity_series = pd.Series(equity)
        peaks = equity_series.cummax()
        drawdowns = (equity_series - peaks) / peaks
        max_dd_pct = drawdowns.min() * 100 if not drawdowns.empty else 0.0
        
        # Profit factor
        gross_profits = sum(t.get('pnl', 0) for t in trades if t.get('pnl', 0) > 0)
        gross_losses = sum(abs(t.get('pnl', 0)) for t in trades if t.get('pnl', 0) < 0)
        profit_factor = gross_profits / gross_losses if gross_losses > 0 else (gross_profits if gross_profits > 0 else 1.0)
        
        # Sharpe ratio
        returns = equity_series.pct_change().dropna()
        if len(returns) > 1 and returns.std() > 0:
            sharpe = float((returns.mean() / returns.std()) * (252 ** 0.5))
        else:
            sharpe = 0.0
            
        # Convert index (timestamps) to friendly format
        timestamps = []
        for index_val in df.index:
            if isinstance(index_val, pd.Timestamp):
                if timeframe in ["1d", "1wk", "1mo"]:
                    timestamps.append(index_val.strftime("%Y-%m-%d"))
                else:
                    timestamps.append(index_val.strftime("%Y-%m-%d %H:%M"))
            else:
                timestamps.append(str(index_val))
                
        # Format prices and signals
        prices = df['Close'].round(2).tolist()
        
        results = {
            "metrics": {
                "initial_capital": round(initial_capital, 2),
                "final_capital": round(final_capital, 2),
                "net_profit": round(net_profit, 2),
                "net_profit_pct": round(net_profit_pct, 2),
                "total_trades": total_trades,
                "winning_trades": winning_trades,
                "losing_trades": losing_trades,
                "win_rate": round(win_rate, 2),
                "max_drawdown_pct": round(max_dd_pct, 2),
                "profit_factor": round(profit_factor, 2),
                "sharpe_ratio": round(sharpe, 2)
            },
            "chart_data": {
                "timestamps": timestamps,
                "prices": prices,
                "signals": signals,
                "equity": [round(val, 2) for val in equity]
            },
            "trades": trades
        }
        
        return JSONResponse(content=results)
        
    except HTTPException as he:
        raise he
    except OSError as oe:
        logger.error(f"System I/O or date mapping error (Errno 22/etc): {oe}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"System date/cache error: {str(oe)}. This is a known Windows issue with date formats or timezone caching. Please try with a more recent date range or clear your local cache."
        )
    except Exception as e:
        logger.error(f"Error running backtest: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Backtest failed: {str(e)}")

# Mount static folder
os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def get_index():
    with open(os.path.join("static", "index.html"), "r", encoding="utf-8") as f:
        html_content = f.read()
    return HTMLResponse(content=html_content)

if __name__ == "__main__":
    logger.info("Starting Python Trading Backtester backend on http://localhost:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")
