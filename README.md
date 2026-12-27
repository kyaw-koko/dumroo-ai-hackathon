# Trading Decision Lab

**An explainable, deterministic 5-factor trading decision and historical backtesting system for `AAPL` (US Equities), paired with a strictly read-only AI research analyst.**

> **Research & Simulation Only:** This project is a historical simulation and decision-research tool. It does not place live trades, connect to a brokerage, or provide financial advice.

---

## Architecture: Deterministic Core + Read-Only AI

All market ingestion, factor math, risk gating, and historical simulation run in **100% deterministic Python** with zero runtime LLM dependencies.

1. **Data Ingestion (`backend/src/data.py`):**
   - Fetches 3 years of split- and dividend-adjusted (`auto_adjust=True`) `AAPL` daily OHLCV bars via `yfinance` and caches a clean snapshot to `data/aapl_daily.csv` for offline resilience.
   - Runs automated checks for missing values, duplicate dates, invalid OHLC bars, and strict chronological ordering.
   - Partitions data chronologically with zero date overlap into **Development (~60%)**, **Validation (~20%)**, and **Unseen Final Test (~20%)**.

2. **Causal 5-Factor Engine (`backend/src/factors.py`):**
   - **4 Directional / Confirmation Factors** (each bounded strictly in `[-1.0, +1.0]`, sum of weights = `100%`):
     - **Trend (`35%`):** `(EMA20 - EMA50) / EMA50` scaled to `[-1, +1]`
     - **Momentum (`25%`):** Wilder `RSI14` centered at `50` and scaled to `[-1, +1]`
     - **Volume (`15%`):** Direction-signed `Volume / 20d Avg Volume`
     - **Breakout Conviction (`25%`, Bonus):** `0.6 * prior_20d_channel_pos + 0.4 * intraday_close_loc` (rewards genuine closes near intraday highs; filters weak intraday fade spikes)
   - **Separate 5th Factor — Volatility Risk Gate (Never Weighted):**
     - `ATR14 / Close >= 3.50%` triggers `VOLATILITY_RISK_VETO` (`STAY OUT`). High volatility measures risk, not bearish direction, so it never enters the directional weighted score.

3. **Decision & Risk Engine (`backend/src/decision.py`):**
   - Outputs `BUY`, `SELL`, `HOLD`, or `STAY OUT` from the weighted score (`entry >= +0.25`, `exit <= -0.10`), Volatility Risk Gate, and `10.0%` Max Drawdown circuit breaker.
   - Produces structured `reason_codes`, grounded plain-language explanations (never labeled as a "probability of profit"), and simulated position sizing (`1.0%` risk/trade, `50.0%` max exposure, `-4.0%` stop-loss, `+8.0%` take-profit).

4. **Honest Backtester & Frozen Snapshot (`backend/src/backtest.py` -> `data/results.json`):**
   - **Zero Look-Ahead Bias:** Signals computed at Day `t` Close execute at Day `t+1` Open.
   - **Transaction Costs:** `0.10%` commission + `0.05%` slippage per side on every entry and exit (matched apples-to-apples on Buy-and-Hold).
   - **Conservative SL/TP Tie-Breaker:** If a single daily bar hits both Stop-Loss and Take-Profit, the engine assumes Stop-Loss triggered first (`STOP_LOSS_CONSERVATIVE`).
   - **Config Freezing:** SHA-256 `config_hash` is recorded before running the Unseen Final Test once.

5. **Read-Only API & Grounded AI Analyst (`backend/src/api.py`, `backend/src/ai_analyst.py`):**
   - Serves read-only endpoints (`/api/health`, `/api/dashboard`, `/api/backtest`, `/api/strategy`) from the frozen `data/results.json` snapshot with strict `AAPL` / `YYYY-MM-DD` / dataset allowlists and explicit CORS.
   - Optional `POST /api/ai/analyze` summarizes a verified decision snapshot or compact backtest summary via Gemini REST (`httpx`, key via `x-goog-api-key` header) and falls back automatically to deterministic rule-based commentary if `GEMINI_API_KEY` is absent or unavailable.

---

## Verified Results Summary (`AAPL`, Frozen `results.json`)

- **Dataset:** `2023-12-26` to `2026-12-24` (`753` trading days; `0` missing, `0` duplicate, `0` invalid OHLC rows)
- **Chronological Splits:** Development `451` rows (`2023-12-26` -> `2025-10-13`, first `50` bars warm-up) | Validation `151` rows (`2025-10-14` -> `2026-05-20`) | Unseen Final Test `151` rows (`2026-05-21` -> `2026-12-24`)
- **Frozen `config_hash`:** `26685ca2cca87994b27dfd9a466af97127dfb77a5aafea4c1e5abecf5a5fc72f`

### Validation & Unseen Performance (`$10,000` Initial Capital)

| Split | Date Range | Net Profit | Total Return | Buy & Hold | Win Rate (Closed) | Max Drawdown | Monthly `>=3%` Target |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Validation** | `2025-10-14` -> `2026-05-20` | `+$315.98` | `+3.16%` | `+22.35%` | `60.0%` (5 closed, 1 open) | `3.40%` | `0/8` months |
| **Unseen Final Test (Frozen)** | `2026-05-21` -> `2026-12-24` | `-$376.95` | `-3.77%` | `+14.73%` | `25.0%` (8 closed, 0 open) | `4.43%` | `0/8` months |

### 3-Model Validation Ablation (`VALIDATION` Split Only)

| Model Variant | Net Profit | Total Return | Delta vs. Full | Win Rate | Max Drawdown | Closed Trades |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Full 5-Factor Model** | `+$315.98` | `+3.16%` | `0.00%` | `60.0%` | `3.40%` | 5 |
| **Without Bonus (Breakout Conviction)** | `+$345.36` | `+3.45%` | `+0.29%` | `50.0%` | `3.12%` | 4 |
| **Without Momentum (RSI14)** | `+$351.71` | `+3.52%` | `+0.36%` | `50.0%` | `3.05%` | 4 |

**Honest Unseen Takeaway:** Zero parameter tuning was performed after inspecting the Unseen Final Test. Although the strategy trailed `AAPL` during strong trend phases and lost `-3.77%` on the Unseen split (`25.0%` win rate across 8 trades), the `1.0%` per-trade risk sizing, `-4.0%` stop-losses, and Volatility Risk Gate capped Max Drawdown at `4.43%`—well below the `10.0%` circuit-breaker limit.

---

## Local Quickstart

### 1. Backend (FastAPI)
```powershell
pip install -r backend/requirements.txt
py -m uvicorn backend.src.api:app --port 8000
```
*(Optional live AI commentary: copy `.env.example` to `.env` and set `GEMINI_API_KEY`. Without a key, `/api/ai/analyze` works seamlessly via deterministic fallback.)*

### 2. Frontend (Next.js App Router)
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000` in your browser (`/` Decision Dashboard, `/backtest` Backtest Results, `/strategy` Strategy & Methodology).

### 3. Run Automated Tests
```powershell
py -m pytest backend/tests/ -v
```
Expected result: `26 passed`.

---

## Honest Limitations & Security Hygiene

- **Limitations:** Single-stock `AAPL` concentration; daily OHLCV resolution (no intraday tick or auction modeling); simplified flat `0.10%` commission + `0.05%` slippage and conservative same-candle SL/TP assumption; conservative `1%` risk sizing (~25% typical equity exposure) that lags strong secular uptrends; and ~151 trading days (~7 months) per evaluation split.
- **Security Hygiene:** Explicit origin CORS (`localhost:3000` / `127.0.0.1:3000` with `allow_credentials=False`), strict input allowlists (`AAPL`, `YYYY-MM-DD`, `VALIDATION`/`UNSEEN_FINAL_TEST`), global `500` error masking, `x-goog-api-key` header auth (never URL query strings), and `.env` excluded in `.gitignore`.
