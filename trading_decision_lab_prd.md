# Product Requirements Document (PRD): Trading Decision Lab

**Version:** 1.0 (Scope Freeze — Hackathon MVP)  
**Event:** Dumroo 24-Hour Online Finance Hackathon  
**Problem Statement:** Build a 5-Factor Trading Decision System  
**Product Type:** Research & Historical Simulation Web Application (Not a live brokerage)

---

## 1. Product Overview & Objective

**Trading Decision Lab** is an explainable, deterministic 5-factor trading decision and historical backtesting platform built for `AAPL` (US Stocks). It enables strategy researchers, beginner simulated traders, and hackathon judges to:
1. Inspect why a `BUY`, `SELL`, `HOLD`, or `STAY OUT` signal was generated on any historical date.
2. Verify institutional-grade risk controls (including a separate Volatility Risk Veto).
3. Evaluate honest historical backtest performance with transaction costs, factor ablation, and a locked **Unseen Final Test**.
4. Review system methodology, limitations, and the **AI Usage Log**.

### Success Criteria
- **Working End-to-End MVP:** Clean Python/FastAPI backend + 3-screen React/Next.js frontend, backed by a verified `results.json` fallback.
- **Zero Data Leakage:** Strict chronological 3-way split and Day $t \rightarrow t+1$ Open execution.
- **15-Minute Finalist Call Ready:** Clean, modular, human-readable core logic that can be explained and modified live.

---

## 2. Target Users & Core User Flow

| User Persona | Primary Goal | Key Screens Used |
| :--- | :--- | :--- |
| **Strategy Researcher** | Inspect factor math, verify risk limits, and evaluate validation vs. unseen backtests. | All 3 Screens |
| **Beginner Simulated Trader** | Understand plain-language reasons behind every trading signal and risk warning. | Screen 1 (Dashboard) |
| **Hackathon Judge** | Verify rubric compliance, methodology, ablation proof, and AI Log within 60 seconds. | All 3 Screens |

### Primary User Flow
1. Land on **Decision Dashboard** (Default: `AAPL`, latest historical date, `Simulation Mode` badge).
2. Select historical date $\rightarrow$ Price chart, Decision Card, 5-Factor Breakdown, and Risk Preview update synchronously.
3. Inspect **Why?** via `-1` to `+1` diverging bars, separate Volatility Risk Veto badge, and expandable Decision Logic.
4. Navigate to **Backtest Results** $\rightarrow$ Compare Validation vs. Unseen Final Test, Equity Curve, Mini Ablation, and Trade Ledger.
5. Navigate to **Strategy & Methodology** $\rightarrow$ Verify Data Split timeline, factor formulas, risk/cost assumptions, limitations, and AI Log.

---

## 3. Functional Requirements (Plan A — Core MVP)

### FR-1: Data Ingestion & Preprocessing (`backend/data.py`)
- Fetch at least **2+ years** of daily `OHLCV` data for `AAPL` via `yfinance`.
- Persist raw snapshot to `data/aapl_daily.csv` and automatically fall back to local CSV if `yfinance` fails.
- Enforce a consistent adjusted-price convention across all calculations.
- Run automated data quality checks (missing values, duplicate timestamps, invalid OHLC rows).
- Perform a strict chronological 3-way split:
  - **Development** (parameter design & sanity checks)
  - **Validation** (strategy evaluation & 3-model ablation)
  - **Unseen Final Test** (locked final evaluation; strictly zero tuning)

### FR-2: 5-Factor Calculation Engine (`backend/factors.py`)
All calculations must be 100% deterministic Python with explicit indicator warm-up handling:
1. **Trend (Directional, $[-1, +1]$):** `EMA20` vs `EMA50`.
2. **Momentum (Directional, $[-1, +1]$):** `RSI14` normalized to $[-1, +1]$.
3. **Volume (Confirmation, $[-1, +1]$):** $\frac{\text{Volume}}{\text{20-day Avg Volume}}$ normalized to $[-1, +1]$.
4. **Bonus Factor — Breakout Conviction (Confirmation, $[-1, +1]$):** 20-day High breakout combined with intraday close conviction $\frac{\text{Close} - \text{Low}}{\text{High} - \text{Low}}$ to filter false breakouts.
5. **Volatility (Separate Risk Gate):** $\frac{\text{ATR14}}{\text{Close}}$. Must **never** be included in the directional weighted score; acts exclusively as a **Risk Veto** when exceeding the risk threshold.

### FR-3: Decision & Risk Engine (`backend/decision.py`)
- Validate that the 4 directional factor weights sum to $1.0$.
- Compute Weighted Decision Score in $[-1, +1]$ (strictly labeled as a score, never a probability of profit).
- Generate one of four states:
  - `BUY`: Entry threshold met AND Risk Veto passed AND no active position.
  - `SELL`: Exit condition triggered on an active long position.
  - `HOLD`: Active position maintained; exit condition not met.
  - `STAY OUT`: Entry not met OR Volatility Risk Veto triggered.
- Output structured reason codes and a deterministic plain-language explanation string.
- Compute simulated Risk Preview: Fixed % Stop-Loss, Fixed % Take-Profit, Fixed Risk Position Sizing, Max Exposure Cap, Overall Max Drawdown Limit, and Monthly Profit Target.

### FR-4: Backtesting, Mini Ablation & Export (`backend/backtest.py`)
- **Execution Rule:** Signal computed at Day $t$ Close $\rightarrow$ executed at Day $t+1$ Open (eliminates look-ahead bias).
- **Transaction Costs:** Apply consistent commission and slippage on every entry and exit.
- **Same-Candle Ambiguity:** Conservative assumption — if both SL and TP are hit in the same daily candle, assume **Stop-Loss triggered first**.
- **Drawdown Halt:** Stop opening new positions if Overall Max Drawdown Limit is breached.
- **Edge-Case Handling:** If closed trades $= 0$, return `win_rate = "N/A — No closed trades"`.
- **3-Model Mini Ablation (Validation Split Only):** Compare `Full Model`, `Without Bonus Factor`, and `Without Momentum Factor`.
- **Frozen Unseen Final Test:** Record configuration hash, run once on the Unseen split, and export the complete verified payload to `results.json`.

### FR-5: 3-Screen Frontend Application (`frontend/`)
- **App Shell:** Persistent deep navy/charcoal sidebar (3 screens + "Historical Simulation" footer) and top header (`AAPL`, selected date, `Simulation Mode` & `Simulated Data` badges).
- **Screen 1 — Decision Dashboard:**
  - Two-column layout: Wider left column (Decision Card, Price Chart with `SMA20`/`SMA50` + selected date marker, expandable Decision Logic); Narrower right column (5-Factor Breakdown with 4 diverging bars + separate Volatility Risk Veto badge, Risk Preview).
- **Screen 2 — Backtest Results:**
  - Visually distinct header/tint separating `Validation` from `Unseen Final Test` (locked).
  - KPI Cards: Net Profit (after costs), Total Return, Win Rate, Max Drawdown, Closed Trades, Monthly Target Achievement.
  - Charts/Tables: Equity Curve vs. Buy-and-Hold, 3-Model Ablation comparison, searchable/sortable Trade Ledger.
- **Screen 3 — Strategy & Methodology:**
  - Data overview & quality status, chronological Dev/Val/Test timeline, read-only Factor formulas & weights, Risk & Cost assumptions, Limitations ("What we left out & why"), and structured **AI Log** table.
- **States:** Explicit Loading, Empty, Error, and Insufficient-Data states.

---

## 4. Non-Functional Requirements & Guardrails

1. **Zero Look-Ahead Bias:** No Day $t$ future prices in Day $t$ signal generation; no tuning on Unseen Final Test.
2. **Deterministic Only:** No LLM API calls in trading calculations or signal explanations.
3. **Visual Direction (Anti-Slop):** Minimal, data-first institutional quant UI (Tremor / Shadcn / Linear aesthetic). Tabular numerals (`tabular-nums`), accessible contrast, text labels alongside colors. No neon crypto themes, heavy gradients, or decorative animations.
4. **No Brokerage UI:** Strictly zero real-money trading, deposit, withdrawal, or broker execution buttons.
5. **Offline / Demo Resilience:** Frontend seamlessly falls back to `results.json` if the FastAPI server is unavailable.

---

## 5. Out of Scope & Stretch Goals (Plan B)

### Intentionally Out of Scope (Documented in Limitations)
- Live broker execution / Order Management System.
- Tick-by-tick / intraday market data.
- Multi-asset portfolio correlation optimization.

### Plan B — Stretch Goals (Only After Plan A Is 100% Committed)
1. Live deployment on Vercel / Render.
2. Full 5-factor ablation on Validation split.
3. Recent Decisions transition strip (last 5–10 days) on Screen 1.
4. Interactive weight sliders on Screen 3 with `sum == 1.0` validation and `Unsaved Changes` banner.
5. Additional cached tickers (`MSFT`, `NVDA`).
6. Dedicated Drawdown chart, Monthly P&L bar chart, technical tooltips, and expandable Trade Ledger rows.

---

## 6. Phase-by-Phase Acceptance Criteria (Checkpoints)

| Phase | Deliverable | Pass Criteria (Must Pass Before Next Phase) |
| :--- | :--- | :--- |
| **Phase 1** | `data.py` + `aapl_daily.csv` | 2+ yrs AAPL rows, 0 missing/duplicates, non-overlapping Dev/Val/Unseen dates, CSV fallback verified. |
| **Phase 2** | `factors.py` | 4 directional factors strictly within $[-1, +1]$, Volatility separate, warm-up NaNs handled cleanly. |
| **Phase 3** | `decision.py` | Weights sum to $1.0$, Volatility Veto forces `STAY OUT`, explanations match numbers & reason codes. |
| **Phase 4** | `backtest.py` + `results.json` | Day $t \rightarrow t+1$ Open execution, costs deducted, `N/A` win rate guard, 3-model ablation + frozen Unseen test exported. |
| **Phase 5** | 3-Screen Frontend | Renders real API / `results.json` data cleanly, Validation vs. Unseen clearly separated, zero broken states. |

---

## 7. Submission Deliverables

- **Public GitHub Repository** (code + `data/aapl_daily.csv` + `README.md` setup instructions)
- **Demo Video** (2–3 minutes, shareable link)
- **1-Page Proposal PDF** (< 5 MB, includes Design, Limitations, Backtest/Unseen summary, and AI Log)
- **Resume PDF** (< 5 MB)

## Security Hygiene (MVP Guardrails)
- **Secrets & Repo Safety:** Keep `.env`, API keys, proxy credentials, and local absolute paths out of Git via `.gitignore` before pushing to the public repo.
- **Input Allowlist (FastAPI/Pydantic):** Restrict `ticker` strictly to `["AAPL"]` (never construct file paths directly from user input) and validate `date` as strict `YYYY-MM-DD`.
- **Safe Execution Only:** Use pure Python math and JSON/CSV only—never use `eval()`, `exec()`, or `pickle` for factor formulas or configs.
- **Clean CORS:** Allow only explicit frontend origins (`http://localhost:3000` and the deployed URL); never combine `allow_origins=["*"]` with `allow_credentials=True`.
- **Safe Error Responses:** Return clean HTTP `400` / `422` / `500` JSON messages without exposing raw Python stack traces to the frontend.