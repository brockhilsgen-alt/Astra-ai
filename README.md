# ASTRA AI — Crypto Paper Trading Dashboard (v0.1)

A beginner-friendly, paper-only crypto scanner for BTC, ETH, SOL, AVAX, XRP, ADA, DOT and LINK.

## Safety
- Paper trading only. There is no order execution or exchange API-key support.
- Uses public Binance spot candle data.
- One long spot-simulation position maximum.
- Configurable 70/100 default signal threshold.
- Default stop loss is 2%; default risk budget is 1% of available cash.
- Includes an assumed 0.10% fee on entry and exit.
- The score is a rule-based screening score, not a probability or guarantee.
- The strategy is experimental and has not been validated. Do not use its results to infer future returns.

## Run locally
1. Install Python 3.10+.
2. In this folder, run:
   ```bash
   pip install -r requirements.txt
   streamlit run app.py
   ```
3. Open the local URL printed by Streamlit.

## Free cloud deployment (Streamlit Community Cloud)
1. Create a GitHub repository named `astra-ai`.
2. Upload `app.py`, `engine.py`, and `requirements.txt`.
3. Go to https://share.streamlit.io/ and sign in with GitHub.
4. Choose the repository, branch `main`, and main file `app.py`.
5. Deploy.

## Important limitations in v0.1
- Refreshes while the dashboard is open; it is not a 24/7 background service.
- SQLite storage is suitable for local testing. Free hosted app filesystems can reset, so trade history may not be durable after restarts/redeploys.
- It uses recent 5-minute candles and a simple EMA/RSI/volume/momentum score.
- It does not read full depth-40 order books, predict prices, or use a trained AI model.
- The first version only closes positions at the stop; take-profit, max holding time, and robust exchange outage handling are future improvements.
- Do not add exchange credentials to this project. Real execution requires a separate security review and explicit authorization.
