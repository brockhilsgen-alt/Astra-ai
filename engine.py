import sqlite3
import requests
import pandas as pd
from pathlib import Path

DB = Path(__file__).with_name("astra_paper.db")
ASSETS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "AVAXUSDT", "XRPUSDT", "ADAUSDT", "DOTUSDT", "LINKUSDT"]
STARTING_CASH = 25.0
FEE_RATE = 0.001  # 0.10% per side assumption

# Coinbase Exchange public spot candle products (USD quote).
COINBASE_PRODUCTS = {symbol: f"{symbol[:-4]}-USD" for symbol in ASSETS}

def conn():
    c = sqlite3.connect(DB, timeout=15)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    with conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS account (
            id INTEGER PRIMARY KEY CHECK(id=1), cash REAL NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS positions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT, entry_price REAL,
            quantity REAL, stop_price REAL, score INTEGER, opened_at TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT, entry_price REAL,
            exit_price REAL, quantity REAL, pnl REAL, return_pct REAL,
            reason TEXT, score INTEGER, opened_at TEXT, closed_at TEXT)""")
        c.execute("INSERT OR IGNORE INTO account(id,cash) VALUES(1,?)", (STARTING_CASH,))

init_db()

def load_market_data(symbol):
    if symbol not in COINBASE_PRODUCTS:
        raise ValueError(f"Unsupported asset: {symbol}")
    product = COINBASE_PRODUCTS[symbol]
    url = f"https://api.exchange.coinbase.com/products/{product}/candles"
    response = requests.get(
        url,
        params={"granularity": 300},
        headers={"Accept": "application/json", "User-Agent": "ASTRA-AI-paper-trading/0.2"},
        timeout=15,
    )
    response.raise_for_status()
    raw = response.json()
    if not isinstance(raw, list) or len(raw) < 60:
        raise ValueError(f"Insufficient Coinbase candle data for {product}")
    # Coinbase candle rows: [time, low, high, open, close, volume], newest first.
    df = pd.DataFrame(raw, columns=["open_time", "low", "high", "open", "close", "volume"])
    df = df.sort_values("open_time").reset_index(drop=True)
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["quote_volume"] = df["volume"] * df["close"]
    return df.dropna(subset=["open", "high", "low", "close", "volume", "quote_volume"])

def build_signal(df):
    close = df["close"]
    volume = df["volume"]
    ema_fast = close.ewm(span=9, adjust=False).mean()
    ema_slow = close.ewm(span=21, adjust=False).mean()
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, 1e-12)
    rsi = 100 - (100 / (1 + rs))
    rsi_now = float(rsi.iloc[-1])
    trend_up = ema_fast.iloc[-1] > ema_slow.iloc[-1]
    vol_base = volume.rolling(20).mean().iloc[-1]
    vol_ratio = float(volume.iloc[-1] / vol_base) if vol_base and vol_base > 0 else 1.0
    momentum = float((close.iloc[-1] / close.iloc[-6] - 1) * 100)
    score = 0
    reasons = []
    if trend_up:
        score += 30
        reasons.append("short EMA above long EMA")
    if 45 <= rsi_now <= 68:
        score += 25
        reasons.append("RSI in constructive range")
    if vol_ratio >= 1.2:
        score += 20
        reasons.append("volume above recent average")
    if momentum > 0:
        score += 15
        reasons.append("positive short-term momentum")
    if close.iloc[-1] > close.iloc[-2]:
        score += 10
        reasons.append("latest candle advancing")
    if rsi_now > 75:
        score = max(0, score - 25)
        reasons.append("penalty: overbought RSI")
    signal = "BUY" if score >= 70 and trend_up and 45 <= rsi_now <= 72 else "WAIT"
    return {
        "rsi": rsi_now,
        "trend": "UP" if trend_up else "DOWN",
        "score": int(score),
        "signal": signal,
        "reason": "; ".join(reasons) if reasons else "No aligned bullish conditions",
    }

def get_portfolio():
    with conn() as c:
        cash = float(c.execute("SELECT cash FROM account WHERE id=1").fetchone()["cash"])
        p = c.execute("SELECT * FROM positions LIMIT 1").fetchone()
    equity = cash
    if p:
        equity += p["entry_price"] * p["quantity"]
    return {"cash": cash, "equity": equity}

def get_open_position():
    with conn() as c:
        row = c.execute("SELECT * FROM positions ORDER BY id DESC LIMIT 1").fetchone()
    return dict(row) if row else None

def maybe_open_position(symbol, price, risk_fraction, stop_fraction, score):
    with conn() as c:
        if c.execute("SELECT COUNT(*) n FROM positions").fetchone()["n"]:
            return False
        cash = float(c.execute("SELECT cash FROM account WHERE id=1").fetchone()["cash"])
        risk_dollars = cash * risk_fraction
        stop_distance = price * stop_fraction
        qty_by_risk = risk_dollars / stop_distance
        qty_by_cash = cash / (price * (1 + FEE_RATE))
        qty = min(qty_by_risk, qty_by_cash)
        if qty <= 0:
            return False
        cost = qty * price
        fee = cost * FEE_RATE
        c.execute("UPDATE account SET cash=? WHERE id=1", (cash - cost - fee,))
        c.execute("""INSERT INTO positions(symbol,entry_price,quantity,stop_price,score,opened_at)
                     VALUES(?,?,?,?,?,datetime('now'))""",
                  (symbol, price, qty, price * (1 - stop_fraction), int(score)))
        return True

def close_position_if_needed(symbol, price):
    with conn() as c:
        p = c.execute("SELECT * FROM positions WHERE symbol=? LIMIT 1", (symbol,)).fetchone()
        if not p or price > p["stop_price"]:
            return None
        gross = p["quantity"] * price
        fee = gross * FEE_RATE
        proceeds = gross - fee
        entry_cost = p["quantity"] * p["entry_price"]
        entry_fee = entry_cost * FEE_RATE
        pnl = proceeds - entry_cost - entry_fee
        ret = (pnl / (entry_cost + entry_fee)) * 100 if entry_cost else 0
        c.execute("UPDATE account SET cash=cash+? WHERE id=1", (proceeds,))
        c.execute("""INSERT INTO trades(symbol,entry_price,exit_price,quantity,pnl,return_pct,
                     reason,score,opened_at,closed_at) VALUES(?,?,?,?,?,?,?,?,?,datetime('now'))""",
                  (p["symbol"], p["entry_price"], price, p["quantity"], pnl, ret,
                   "Stop loss", p["score"], p["opened_at"]))
        c.execute("DELETE FROM positions WHERE id=?", (p["id"],))
        return {"symbol": symbol, "reason": "Stop loss"}

def get_trade_history():
    with conn() as c:
        rows = c.execute("""SELECT symbol,entry_price,exit_price,quantity,pnl,return_pct,
                            reason,score,opened_at,closed_at FROM trades ORDER BY id DESC LIMIT 100""").fetchall()
    return [dict(r) for r in rows]

def get_metrics():
    with conn() as c:
        rows = c.execute("SELECT pnl FROM trades").fetchall()
    vals = [float(r["pnl"]) for r in rows]
    wins = sum(1 for x in vals if x > 0)
    return {"trades": len(vals), "win_rate": (wins / len(vals) * 100) if vals else 0.0}

def reset_paper_account():
    with conn() as c:
        c.execute("DELETE FROM positions")
        c.execute("DELETE FROM trades")
        c.execute("UPDATE account SET cash=? WHERE id=1", (STARTING_CASH,))
