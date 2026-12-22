import streamlit as st
import pandas as pd
from datetime import datetime, timezone
from streamlit_autorefresh import st_autorefresh
from engine import (
    ASSETS, load_market_data, build_signal, get_portfolio,
    get_open_position, close_position_if_needed, maybe_open_position,
    get_trade_history, get_metrics, reset_paper_account
)

st.set_page_config(page_title="ASTRA AI | Paper Trading", page_icon="🛰️", layout="wide")
st.markdown("""
<style>
.block-container {padding-top: 1.4rem; max-width: 1400px;}
[data-testid="stMetric"] {background: rgba(120,130,150,.08); padding: 14px; border-radius: 12px;}
.small-muted {color: #8b93a1; font-size: .85rem;}
</style>
""", unsafe_allow_html=True)

st.title("🛰️ ASTRA AI")
st.caption("Crypto market intelligence • Signal screening • Paper execution")
st.warning("SIMULATION ONLY — public market data is used. No exchange account, API key, or real order execution is connected.")

with st.sidebar:
    st.header("System controls")
    refresh = st.slider("Refresh interval (seconds)", 15, 120, 30, 5)
    threshold = st.slider("Minimum signal score", 50, 95, 70, 1)
    risk_pct = st.slider("Account risk per trade (%)", 0.25, 2.0, 1.0, 0.25)
    stop_pct = st.slider("Stop loss (%)", 1.0, 5.0, 2.0, 0.25)
    st.caption("One open position maximum. Long-only spot simulation.")
    if st.button("Reset simulated account", type="secondary"):
        reset_paper_account()
        st.success("Paper account reset to $25.")
        st.rerun()

st_autorefresh(interval=refresh * 1000, key="astra_refresh")

portfolio = get_portfolio()
position = get_open_position()
metrics = get_metrics()

m1, m2, m3, m4 = st.columns(4)
m1.metric("Paper equity", f"${portfolio['equity']:,.2f}", f"{portfolio['equity']-25:+.2f} vs start")
m2.metric("Available cash", f"${portfolio['cash']:,.2f}")
m3.metric("Closed trades", str(metrics["trades"]))
m4.metric("Win rate", f"{metrics['win_rate']:.1f}%" if metrics["trades"] else "—")

st.divider()
st.subheader("Market scanner")
st.caption(f"Last refresh: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')} • Binance public spot candles • 5-minute timeframe")

rows = []
prices = {}
signals = {}
errors = []
progress = st.progress(0)
for i, asset in enumerate(ASSETS):
    try:
        df = load_market_data(asset)
        price = float(df["close"].iloc[-1])
        prices[asset] = price
        sig = build_signal(df)
        signals[asset] = sig
        rows.append({
            "Asset": asset.replace("USDT", ""),
            "Price (USDT)": price,
            "24h volume (quote)": float(df["quote_volume"].tail(288).sum()),
            "RSI": sig["rsi"],
            "Trend": sig["trend"],
            "Signal": sig["signal"],
            "Score": sig["score"],
            "Reason": sig["reason"],
        })
    except Exception as e:
        errors.append(f"{asset}: {str(e)[:120]}")
    progress.progress((i + 1) / len(ASSETS))
progress.empty()

if rows:
    market = pd.DataFrame(rows)
    st.dataframe(
        market.style.format({
            "Price (USDT)": "{:,.5f}",
            "24h volume (quote)": "{:,.0f}",
            "RSI": "{:.1f}",
            "Score": "{:.0f}/100",
        }),
        use_container_width=True,
        hide_index=True
    )
else:
    st.error("No market data returned. Check your connection and retry.")

if errors:
    with st.expander(f"Data warnings ({len(errors)})"):
        for err in errors:
            st.write("• " + err)

# Manage existing position against latest price
position = get_open_position()
if position and position["symbol"] in prices:
    outcome = close_position_if_needed(position["symbol"], prices[position["symbol"]])
    if outcome:
        st.toast(f"{outcome['symbol']} position closed: {outcome['reason']}")

# Evaluate entries only if there is no open position
position = get_open_position()
if not position and signals:
    candidates = [(s, v) for s, v in signals.items() if v["signal"] == "BUY" and v["score"] >= threshold]
    candidates.sort(key=lambda x: x[1]["score"], reverse=True)
    if candidates:
        sym, sig = candidates[0]
        opened = maybe_open_position(sym, prices[sym], risk_pct / 100, stop_pct / 100, sig["score"])
        if opened:
            st.toast(f"Paper position opened: {sym} (score {sig['score']}/100)")
            position = get_open_position()

st.divider()
left, right = st.columns([1, 1])
with left:
    st.subheader("Active position")
    position = get_open_position()
    if position:
        current = prices.get(position["symbol"], position["entry_price"])
        pnl = (current - position["entry_price"]) * position["quantity"]
        st.metric(position["symbol"], f"${current:,.5f}", f"{pnl:+.2f} USDT unrealized")
        st.write({
            "Entry": round(position["entry_price"], 6),
            "Quantity": round(position["quantity"], 8),
            "Stop": round(position["stop_price"], 6),
            "Signal score": position["score"],
        })
    else:
        st.info("No open position. Astra is waiting for a qualifying signal.")

with right:
    st.subheader("Signal decision")
    if signals:
        best = max(signals.items(), key=lambda x: x[1]["score"])
        st.write(f"**Top-scoring asset:** {best[0]} — {best[1]['score']}/100")
        st.write(best[1]["reason"])
        st.caption("A score is a rule-based screening score, not a probability of profit.")

st.divider()
st.subheader("Paper trade history")
history = get_trade_history()
if history:
    hist = pd.DataFrame(history)
    st.dataframe(hist, use_container_width=True, hide_index=True)
else:
    st.info("No completed simulated trades yet.")

st.caption("ASTRA v0.1 • Educational prototype. Strategy is intentionally simple and unvalidated. Fees/slippage are approximated; no profitability is implied.")
