
import streamlit as st
import pandas as pd
from datetime import datetime, timezone
from streamlit_autorefresh import st_autorefresh

from engine import (
    ASSETS, load_market_data, build_signal, get_portfolio,
    get_open_position, close_position_if_needed, maybe_open_position,
    get_trade_history, get_metrics, reset_paper_account
)

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="ASTRA AI | Crypto Intelligence",
    page_icon="🛰️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --------------------------------------------------
# DESIGN
# --------------------------------------------------

st.markdown("""
<style>
.stApp {
    background: #080a0e;
    color: #f3f3f3;
}

.block-container {
    max-width: 1450px;
    padding-top: 2rem;
    padding-bottom: 3rem;
}

header[data-testid="stHeader"] {
    background: transparent;
}

section[data-testid="stSidebar"] {
    background: #10141c;
}

h1, h2, h3 {
    color: #f5f5f5 !important;
}

p, label {
    color: #a9b0bc;
}

div[data-testid="stMetric"] {
    background: linear-gradient(145deg, #151a23, #0e1219);
    border: 1px solid #292f3b;
    padding: 17px;
    border-radius: 14px;
}

div[data-testid="stMetricLabel"] {
    color: #9ba4b3;
}

div[data-testid="stMetricValue"] {
    color: #f5f5f5;
}

.astra-header {
    background: linear-gradient(120deg, #171c26, #0b0e14);
    border: 1px solid #333b48;
    padding: 25px;
    border-radius: 18px;
    margin-bottom: 20px;
}

.astra-logo {
    color: #d8b66a;
    font-size: 13px;
    font-weight: 800;
    letter-spacing: 5px;
}

.astra-title {
    color: white;
    font-size: 38px;
    font-weight: 850;
    margin-top: 8px;
    letter-spacing: 1px;
}

.astra-subtitle {
    color: #8993a3;
    font-size: 13px;
    letter-spacing: 1px;
}

.price-card {
    background: linear-gradient(145deg, #171d27, #0d1118);
    border: 1px solid #303846;
    border-radius: 14px;
    padding: 17px;
    min-height: 112px;
}

.price-name {
    color: #aab3c1;
    font-size: 13px;
    font-weight: 700;
}

.price-value {
    color: #f6f6f6;
    font-size: 23px;
    font-weight: 800;
    margin-top: 12px;
}

.score-card {
    background: #121722;
    border: 1px solid #293342;
    border-radius: 12px;
    padding: 15px;
    margin-bottom: 10px;
}

.score-number {
    color: #d8b66a;
    font-size: 25px;
    font-weight: 800;
}

.gold {
    color: #d8b66a;
}

.muted {
    color: #8490a0;
    font-size: 12px;
}

.stButton > button {
    background: #d8b66a;
    color: #090b0f;
    border: none;
    border-radius: 9px;
    font-weight: 800;
}

.stButton > button:hover {
    background: #edcd83;
    color: #090b0f;
}

hr {
    border-color: #252d39;
}

div[data-testid="stDataFrame"] {
    border: 1px solid #293342;
    border-radius: 12px;
}

</style>
""", unsafe_allow_html=True)


# --------------------------------------------------
# HEADER
# --------------------------------------------------

st.markdown("""
<div class="astra-header">
    <div class="astra-logo">ASTRA INTELLIGENCE SYSTEM</div>
    <div class="astra-title">ASTRA AI</div>
    <div class="astra-subtitle">
        CRYPTO MARKET INTELLIGENCE &nbsp; | &nbsp;
        TECHNICAL SCANNING &nbsp; | &nbsp;
        PAPER EXECUTION
    </div>
</div>
""", unsafe_allow_html=True)

st.warning(
    "PAPER TRADING MODE — Simulation only. "
    "No real funds or exchange orders are connected."
)


# --------------------------------------------------
# SIDEBAR CONTROLS
# --------------------------------------------------

with st.sidebar:
    st.markdown("## ASTRA CONTROL CENTER")

    refresh = st.slider(
        "Refresh interval",
        15, 120, 30, 5
    )

    threshold = st.slider(
        "Minimum signal score",
        50, 95, 70
    )

    risk_pct = st.slider(
        "Account risk per trade (%)",
        0.25, 2.0, 1.0, 0.25
    )

    stop_pct = st.slider(
        "Stop loss (%)",
        1.0, 5.0, 2.0, 0.25
    )

    st.caption("One open position maximum. Long-only spot simulation.")

    st.divider()

    if st.button("RESET PAPER ACCOUNT", use_container_width=True):
        reset_paper_account()
        st.success("Account reset to $25.")
        st.rerun()

    st.caption("ASTRA AI • Version 1.0")


st_autorefresh(
    interval=refresh * 1000,
    key="astra_refresh"
)


# --------------------------------------------------
# ACCOUNT DATA
# --------------------------------------------------

portfolio = get_portfolio()
position = get_open_position()
metrics = get_metrics()

st.markdown("### PORTFOLIO OVERVIEW")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Paper Equity",
    f"${portfolio['equity']:,.2f}",
    f"{portfolio['equity'] - 25:+.2f} vs start"
)

c2.metric(
    "Available Cash",
    f"${portfolio['cash']:,.2f}"
)

c3.metric(
    "Closed Trades",
    metrics["trades"]
)

c4.metric(
    "Win Rate",
    f"{metrics['win_rate']:.1f}%"
    if metrics["trades"] else "—"
)


# --------------------------------------------------
# MARKET SCANNER
# --------------------------------------------------

st.divider()

st.markdown("### MARKET INTELLIGENCE")

st.caption(
    "COINBASE PUBLIC SPOT DATA • 5-MINUTE CANDLES • "
    + datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
)

rows = []
market_frames = {}
prices = {}
signals = {}
errors = []

progress = st.progress(0)

for i, asset in enumerate(ASSETS):
    try:
        df = load_market_data(asset)
        market_frames[asset] = df.copy()

        price = float(df["close"].iloc[-1])
        sig = build_signal(df)

        prices[asset] = price
        signals[asset] = sig

        rows.append({
            "Asset": asset.replace("USDT", ""),
            "Price (USD)": price,
            "Trend": sig["trend"],
            "RSI": sig["rsi"],
            "Signal": sig["signal"],
            "Score": sig["score"],
            "Analysis": sig["reason"]
        })

    except Exception as e:
        errors.append(f"{asset}: {str(e)[:120]}")

    progress.progress((i + 1) / len(ASSETS))

progress.empty()


# --------------------------------------------------
# PRICE CARDS
# --------------------------------------------------

st.markdown("#### LIVE ASSET PRICES")

if prices:
    price_columns = st.columns(4)

    for i, (asset, price) in enumerate(list(prices.items())[:4]):
        with price_columns[i]:
            st.markdown(f"""
            <div class="price-card">
                <div class="price-name">
                    {asset.replace("USDT", "")} / USD
                </div>
                <div class="price-value">
                    ${price:,.4f}
                </div>
                <div class="muted">Coinbase spot price</div>
            </div>
            """, unsafe_allow_html=True)

    if len(prices) > 4:
        price_columns = st.columns(4)

        for i, (asset, price) in enumerate(list(prices.items())[4:]):
            with price_columns[i]:
                st.markdown(f"""
                <div class="price-card">
                    <div class="price-name">
                        {asset.replace("USDT", "")} / USD
                    </div>
                    <div class="price-value">
                        ${price:,.4f}
                    </div>
                    <div class="muted">Coinbase spot price</div>
                </div>
                """, unsafe_allow_html=True)


# --------------------------------------------------
# SIGNAL TABLE
# --------------------------------------------------

st.markdown("#### ASTRA SCANNER RESULTS")

if rows:
    market = pd.DataFrame(rows)

    st.dataframe(
        market.style.format({
            "Price (USD)": "${:,.5f}",
            "RSI": "{:.1f}",
            "Score": "{:.0f}/100"
        }),
        use_container_width=True,
        hide_index=True
    )
else:
    st.error("Market data unavailable. Check connection and retry.")

if errors:
    with st.expander(f"DATA WARNINGS ({len(errors)})"):
        for error in errors:
            st.write(error)


# --------------------------------------------------
# PAPER TRADE MANAGEMENT
# --------------------------------------------------

position = get_open_position()

if position and position["symbol"] in prices:
    outcome = close_position_if_needed(
        position["symbol"],
        prices[position["symbol"]]
    )

    if outcome:
        st.toast(
            f"{outcome['symbol']} closed: {outcome['reason']}"
        )

position = get_open_position()

if not position and signals:
    candidates = [
        (symbol, signal)
        for symbol, signal in signals.items()
        if signal["signal"] == "BUY"
        and signal["score"] >= threshold
    ]

    candidates.sort(
        key=lambda x: x[1]["score"],
        reverse=True
    )

    if candidates:
        symbol, signal = candidates[0]

        opened = maybe_open_position(
            symbol,
            prices[symbol],
            risk_pct / 100,
            stop_pct / 100,
            signal["score"]
        )

        if opened:
            st.toast(f"Paper trade opened: {symbol}")
            position = get_open_position()


# --------------------------------------------------
# SIGNAL INTELLIGENCE
# --------------------------------------------------

st.divider()

left, right = st.columns([1, 1])

with left:
    st.markdown("### ASTRA DECISION")

    if signals:
        best_symbol, best_signal = max(
            signals.items(),
            key=lambda x: x[1]["score"]
        )

        st.markdown(f"""
        <div class="score-card">
            <div class="muted">TOP SCORING ASSET</div>
            <h2>{best_symbol.replace("USDT", "")}</h2>
            <div class="score-number">
                {best_signal["score"]}/100
            </div>
            <div class="muted">
                Signal strength score
            </div>
        </div>
        """, unsafe_allow_html=True)

        if best_signal["signal"] == "BUY":
            st.success("BUY SIGNAL DETECTED")
        else:
            st.info("WAIT — NO QUALIFYING BUY SIGNAL")

        st.write(best_signal["reason"])

        st.caption(
            "Scores are rule-based indicators, not probabilities "
            "of profit or guarantees of future performance."
        )
    else:
        st.info("Waiting for market data.")


# --------------------------------------------------
# ACTIVE POSITION
# --------------------------------------------------

with right:
    st.markdown("### ACTIVE POSITION")

    position = get_open_position()

    if position:
        current = prices.get(
            position["symbol"],
            position["entry_price"]
        )

        pnl = (
            current - position["entry_price"]
        ) * position["quantity"]

        st.metric(
            position["symbol"],
            f"${current:,.5f}",
            f"{pnl:+.4f} USD unrealized"
        )

        st.write("**Entry price:**", f"${position['entry_price']:,.5f}")
        st.write("**Stop loss:**", f"${position['stop_price']:,.5f}")
        st.write("**Quantity:**", f"{position['quantity']:.8f}")
        st.write("**Entry score:**", position["score"])

    else:
        st.info(
            "No active position. ASTRA is monitoring the market "
            "for qualifying signals."
        )


# --------------------------------------------------
# TRADE HISTORY
# --------------------------------------------------

st.divider()

st.markdown("### PAPER TRADE HISTORY")

history = get_trade_history()

if history:
    hist = pd.DataFrame(history)

    st.dataframe(
        hist.style.format({
            "entry_price": "${:,.5f}",
            "exit_price": "${:,.5f}",
            "pnl": "${:+,.4f}",
            "return_pct": "{:+.2f}%"
        }),
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("No completed trades yet.")


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.markdown("""
<div style="text-align:center; padding:20px;">
    <div style="color:#d8b66a; letter-spacing:4px; font-weight:800;">
        ASTRA AI
    </div>
    <div style="color:#778191; font-size:11px; margin-top:8px;">
        MARKET INTELLIGENCE SYSTEM • EDUCATIONAL PROTOTYPE
    </div>
    <div style="color:#626d7b; font-size:10px; margin-top:5px;">
        Simulation only. No profitability is guaranteed.
    </div>
</div>
""", unsafe_allow_html=True)
