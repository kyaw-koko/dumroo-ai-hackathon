---
name: trading-decision-lab
description: Master engineering, quant methodology, UX, and scope-control skill file for the "Trading Decision Lab" 5-Factor Explainable Trading Decision System (Dumroo 24-Hour Finance Hackathon).
---

# Trading Decision Lab — Project Skill & Guardrails

## 1. Project Identity & Context
* **Project Name:** Trading Decision Lab
* **Problem Statement:** Build a 5-Factor Trading Decision System (Dumroo 24-Hour Online Hackathon)
* **Core Goal:** An explainable, deterministic 5-factor trading decision and historical backtesting web application for `AAPL` (US Stocks) that adheres to institutional quant standards while remaining a clean, verifiable MVP.
* **Role of This Tool:** Research & historical simulation platform ONLY. Not a live brokerage or real-money trading exchange.
* **Execution Context:** Solo developer, ~8 hours realistic coding budget (5 hours worst-case), strict Code Freeze deadline.
* **Final Round Readiness:** Finalists must explain their code and make a small live change during a **15-minute live call**. All core logic must remain clean, modular, and human-readable.

---

## 2. Official Requirements & Submission Pack

### Core Hackathon Requirements
1. **Product & Data:** 1 product, 1 market (`AAPL`, US Stocks), at least 2+ years of daily OHLCV data.
2. **Data Integrity:** Chronological 3-way split (**Development / Validation / Unseen Final Test**). Zero look-ahead bias.
3. **5-Factor Engine:** 5 distinct factors with clear economic rationale, including **at least 1 custom Bonus Factor** (tie-breaker).
4. **Decision System:** Outputs `BUY`, `SELL`, `HOLD`, or `STAY OUT` with human-readable explanations.
5. **Risk Management:** Position sizing, fixed stop-loss, fixed take-profit, max exposure, overall max drawdown limit, and monthly profit target.
6. **Honest Backtesting:** Includes trading costs (commission + slippage), equity curve, net return, win rate, max drawdown, trade ledger, and **ablation study** proving whether factors helped.
7. **Transparency & AI Log:** Document design limits, what was intentionally left out and why, and an **AI Log** (what AI was used for, what AI got wrong, what was changed/rejected).

### Submission Deliverables
* **GitHub Repository:** Public repo with clear `README.md` (setup & run instructions) and cached `data/aapl_daily.csv`.
* **Demo Video:** 2–3 minute shareable video walking through `Dashboard -> Factors & Risk Veto -> Backtest & Unseen Test -> Methodology & AI Log`.
* **Proposal (PDF/DOCX, < 5 MB):** 1-page summary covering architecture, custom bonus factor, backtest/unseen results, limitations, and AI Log.
* **Resume (PDF/DOCX, < 5 MB):** Personal resume.
* **Notes / Live Project (Optional):** Reviewer notes (NO passwords/API keys) and optional deployed URL.

---

## 3. Finalized Architecture & Math Spec (Plan A — Core MVP)

### Tech Stack
* **Backend:** Python, FastAPI, `pandas`, `numpy`, `yfinance`
* **Frontend:** React / Next.js, TypeScript, Tailwind CSS (Tremor / Shadcn UI aesthetic)
* **Fallback Artifact:** `results.json` exported directly from the verified Python pipeline so the frontend never breaks during demo.

### Module Structure (Backend)
1. `data.py` — Fetches 2+ years `AAPL` daily OHLCV via `yfinance`, saves/loads local CSV cache (`data/aapl_daily.csv`), validates missing/duplicate/invalid rows, enforces consistent adjusted-price convention, and performs chronological 3-way split.
2. `factors.py` — Deterministic factor calculation with indicator warm-up period:
   * **Factor 1 — Trend (Directional, `-1` to `+1`):** `EMA20` vs `EMA50`
   * **Factor 2 — Momentum (Directional, `-1` to `+1`):** `RSI14`
   * **Factor 3 — Volume (Confirmation, `-1` to `+1`):** `Volume / 20-day Average Volume`
   * **Factor 4 — Bonus: Breakout Conviction (Confirmation, `-1` to `+1`):** 20-day High breakout combined with intraday close conviction `(Close - Low) / (High - Low)` to filter false breakouts.
   * **Factor 5 — Volatility (SEPARATE RISK GATE):** `ATR14 / Close`. **NEVER** included in the directional weighted sum. Acts strictly as a **Risk Veto** when above threshold.
3. `decision.py` — Validates that the 4 directional weights sum to `1.0`. Computes weighted score, checks Volatility Risk Veto, outputs `BUY / SELL / HOLD / STAY OUT`, reason codes, and deterministic plain-language explanation.
4. `backtest.py` — Historical simulation engine:
   * **Execution Timing:** Signal computed at Day $t$ Close $\rightarrow$ executed at Day $t+1$ Open (prevents look-ahead bias).
   * **Costs:** Consistent commission + slippage applied on every entry and exit.
   * **Same-Candle SL/TP Ambiguity:** Conservative assumption — if both SL and TP are hit within the same daily candle, assume **Stop-Loss triggered first** (document this explicitly).
   * **Risk Controls:** Fixed % Stop-Loss, Fixed % Take-Profit, Fixed Risk Position Sizing, Max Exposure Cap, Overall Max Drawdown Limit (halts trading), Monthly Profit Target tracking.
   * **Edge Cases:** If `closed_trades == 0`, return `win_rate: "N/A — No closed trades"`.
   * **Mini Ablation (Validation Only):** Run 3 models — `Full Model`, `Without Bonus Factor`, `Without Momentum Factor`.
   * **Unseen Final Test:** Freeze config (save config hash), run ONCE on the unseen split, and export full payload to `results.json`.

### Frontend Structure (3 Clean Screens)
* **App Shell:** Persistent deep navy/charcoal left sidebar (3 nav items + "Historical Simulation" footer), top bar (`AAPL`, selected date, `Simulation Mode` & `Simulated Data` badges).
* **Screen 1 — Decision Dashboard:** Two-column layout. Left: Prominent Decision Card (`BUY/SELL/HOLD/STAY OUT`, weighted score, threshold, 2-line explanation), Price Chart (`SMA20/50` + date marker), expandable Decision Logic. Right: 5-Factor Breakdown (4 horizontal diverging bars `-1` to `+1` + separate Volatility Risk Veto badge) and Risk Preview panel.
* **Screen 2 — Backtest Results:** Clear visual distinction between `Validation` and `Unseen Final Test` (locked). KPI Cards (Net Profit, Total Return, Win Rate, Max Drawdown, Closed Trades, Monthly Target), Equity Curve (vs Buy-and-Hold), 3-Model Ablation comparison, and sortable Trade Ledger.
* **Screen 3 — Strategy & Methodology:** Data overview & quality status, chronological Dev/Val/Test timeline, read-only Factor formulas & weights, Risk/Cost assumptions, Limitations ("What we left out & why"), and structured **AI Log** table.

### Visual Direction (Anti-Slop Quant UI)
* **References:** Tremor + Shadcn UI dashboards + Linear sidebar + Koyfin hierarchy.
* **Colors:** Deep navy/charcoal shell, light neutral canvas, crisp white cards, 1px subtle borders. Cobalt blue accent, Emerald green (`BUY`/positive), Muted red (`SELL`/negative), Amber (Risk Veto/warnings), Slate gray (`HOLD`/`STAY OUT`).
* **Typography:** Clean sans-serif with `tabular-nums` on all numbers, scores, prices, and tables.

---

## 4. Master Execution Checklists

### Plan A — Must-Do Core MVP (Lock Scope Until 100% Done)
- [ ] **Phase 1: Data & Factors**
  - [ ] Initialize repo (`backend/`, `frontend/`, `data/`, `README.md`).
  - [ ] Build `data.py`: download `AAPL` (2+ yrs), commit `data/aapl_daily.csv`, implement CSV fallback & 3-way split.
  - [ ] Build `factors.py`: Trend, Momentum, Volume, Bonus (Breakout Conviction), Volatility (Risk Gate) with warm-up handling.
- [ ] **Phase 2: Decision, Risk & Backtest**
  - [ ] Build `decision.py`: weight sum = `1.0` check, Volatility veto, 4 signals + template explanation + reason codes.
  - [ ] Build `backtest.py`: Day $t \rightarrow t+1$ Open execution, commission + slippage, conservative SL/TP, Max Drawdown halt, Monthly Target, `N/A` win rate guard.
  - [ ] Run 3-Model Mini Ablation on Validation split.
  - [ ] Freeze config hash, run Unseen Final Test ONCE, export `results.json`.
  - [ ] Verify all numbers manually and confirm you can explain every function in a 15-min call.
- [ ] **Phase 3: 3-Screen Frontend**
  - [ ] Build App Shell (Sidebar + Top Header + `Simulation Mode` badge).
  - [ ] Build Screen 1 (Decision Dashboard) connected to FastAPI / `results.json` fallback.
  - [ ] Build Screen 2 (Backtest Results + Validation vs Unseen + Mini Ablation + Trade Ledger).
  - [ ] Build Screen 3 (Strategy, Split Timeline, Limitations, AI Log).
  - [ ] Verify Loading, Empty, and Error states.
- [ ] **Phase 4: Submission Pack**
  - [ ] Push clean public GitHub repo with working setup instructions.
  - [ ] Record 2–3 min Demo Video & verify shareable link.
  - [ ] Export 1-page Proposal PDF (< 5 MB) + Resume PDF (< 5 MB).
  - [ ] Submit before Code Freeze.

### Plan B — Stretch Trade-Offs (ONLY After Plan A Is 100% Committed)
*Rule: Attempt in order. If any item causes a bug or takes >30 mins, `git checkout` immediately.*
1. [ ] **Live Deployment:** Deploy Frontend to Vercel (using `results.json` or Render API) for the `Live project` field.
2. [ ] **Full 5-Factor Ablation:** Expand Validation ablation from 3 models to all 5 directional/risk variations.
3. [ ] **Recent Decisions Strip:** Add last 5–10 trading days signal transition strip (`STAY OUT -> BUY -> HOLD`) to Screen 1.
4. [ ] **Interactive Config Editing:** Enable weight sliders on Screen 3 with `sum == 1.0` validation, `Unsaved Changes` banner, and live Validation re-run (keep Unseen Test locked behind confirmation modal).
5. [ ] **Additional Tickers:** Add cached CSVs for `MSFT` / `NVDA` and enable ticker dropdown.
6. [ ] **Extra Charts & Polish:** Dedicated Drawdown chart, Monthly P&L bar chart with target line, technical tooltips, and expandable Trade Ledger rows.

---

## 5. CRITICAL WARNINGS & DO-NOTS (Strict Guardrails)

> **WARNING 1 — ZERO DATA LEAKAGE / LOOK-AHEAD BIAS**
> NEVER use Day $t$ High/Low/Close to execute a trade on Day $t$. Always compute signals on Day $t$ Close and execute on Day $t+1$ Open. NEVER tune parameters after viewing Unseen Final Test results.

> **WARNING 2 — VOLATILITY IS NOT A BEARISH SIGNAL**
> NEVER include Volatility (`ATR14 / Close`) in the `-1` to `+1` directional weighted score. High volatility means high risk, not "short/sell". It must remain a separate Risk Indicator / Veto Gate.

> **WARNING 3 — NO LLM IN TRADING LOGIC**
> NEVER call an LLM API to compute trading signals, scores, or backtest explanations. All math and explanations must be 100% deterministic Python to prevent hallucinations, API latency, and demo failures.

> **WARNING 4 — NO PROBABILITY MISREPRESENTATION OR BROKER UI**
> NEVER label a weighted decision score as a "probability of profit" or "confidence %". NEVER include real-money trading, deposit, withdrawal, or live broker execution buttons.

> **WARNING 5 — ANTI-SLOP UI DISCIPLINE**
> NEVER use neon crypto themes, heavy gradients, neo-brutalist thick borders, decorative illustrations, or distracting animations. Keep it minimal, high-contrast, and tabular-data-first.

> **WARNING 6 — NO BLIND AI CODE ACCEPTANCE**
> Do not let AI generate overly complex abstractions or unverified formulas. Every core file (`data.py`, `factors.py`, `decision.py`, `backtest.py`) must be simple enough for the developer to explain line-by-line and modify live during the 15-minute finalist call.

> **WARNING 7 — SCOPE CREEP & WORST-CASE FALLBACK**
> NEVER touch Plan B (multi-stock, live sliders, extra charts) until Plan A is 100% working and committed. Always keep `data/aapl_daily.csv` and `results.json` committed so the app works even if `yfinance` or the live backend fails during demo.