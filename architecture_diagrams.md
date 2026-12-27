# Trading Decision Lab — Architecture Diagrams

Mermaid diagrams designed for **Antigravity IDE** to keep Backend (`FastAPI` / `Pydantic`), Core Quant Engine (`Python`), and Frontend (`Next.js` / `TypeScript`) data flows and schemas strictly aligned.

---

## 1. User Sequence Diagram

Covers the end-to-end flow across all 3 screens, including the `yfinance` $\rightarrow$ `aapl_daily.csv` fallback and the FastAPI $\rightarrow$ `results.json` offline demo fallback.

```mermaid
sequenceDiagram
    autonumber
    actor User as User (Researcher / Judge)
    participant UI as Frontend (Next.js 3-Screen UI)
    participant API as FastAPI Backend
    participant Engine as Quant Engine (data/factors/decision/backtest)
    participant Store as Local Cache (aapl_daily.csv & results.json)

    %% Screen 1: Decision Dashboard
    rect rgb(240, 244, 248)
        Note over User,Store: Flow 1 — Decision Dashboard (Default: AAPL, Latest Historical Date)
        User->>UI: Open Trading Decision Lab
        UI->>API: GET /api/dashboard?ticker=AAPL&date=latest
        alt FastAPI Backend Online
            API->>Engine: Load OHLCV & compute 5 factors
            Engine->>Store: Read data/aapl_daily.csv (fallback if yfinance fails)
            Store-->>Engine: Clean 2+ yrs AAPL OHLCV (Dev/Val/Unseen splits)
            Engine-->>API: 4 Directional Scores (-1..+1), Volatility Veto, Decision & Risk Preview
            API-->>UI: 200 OK (Dashboard JSON payload)
        else Backend Offline / Demo Fallback
            UI->>Store: Fetch static results.json
            Store-->>UI: Verified pre-computed payload
        end
        UI-->>User: Render Decision Card, Price Chart (SMA20/50), 5-Factor Bars & Risk Veto
    end

    %% Date Selection Interaction
    User->>UI: Select another historical date
    UI->>API: GET /api/dashboard?ticker=AAPL&date=YYYY-MM-DD
    API-->>UI: Updated Decision, Factor Contributions & Reason Codes
    UI-->>User: Update Chart Marker, Score & Explanation synchronously

    %% Screen 2: Backtest Results
    rect rgb(240, 248, 245)
        Note over User,Store: Flow 2 — Backtest Results (Validation vs. Unseen Final Test)
        User->>UI: Navigate to "Backtest Results"
        UI->>API: GET /api/backtest?dataset=validation|unseen
        API->>Engine: Run/Load Day t Close -> Day t+1 Open Simulation
        Note right of Engine: Deduct Commission + Slippage.<br/>Conservative SL/TP assumption.<br/>3-Model Mini Ablation (Validation only).<br/>Unseen Test locked with config_hash.
        Engine-->>API: KPIs, Equity Curve, Ablation Table, Trade Ledger
        API-->>UI: 200 OK (Backtest Report JSON)
        UI-->>User: Render Validation vs. Unseen (Locked), Charts & Sortable Trade Ledger
    end

    %% Screen 3: Strategy & Methodology
    rect rgb(248, 245, 240)
        Note over User,Store: Flow 3 — Strategy, Data Quality & AI Log
        User->>UI: Navigate to "Strategy & Methodology"
        UI->>API: GET /api/strategy
        API-->>UI: Data Split Timeline, Factor Formulas, Risk/Cost Rules, Limitations & AI Log
        UI-->>User: Render Read-Only Config, Split Timeline & AI Log Table
    end
```

---

## 2. Entity-Relationship (ER) Diagram

Logical data model for the deterministic Python pipeline, Pydantic API schemas, and `results.json` export.

```mermaid
erDiagram
    MARKET_DATA_BAR {
        string ticker PK
        date trade_date PK
        float open
        float high
        float low
        float close
        int volume
        string split_label "DEVELOPMENT | VALIDATION | UNSEEN"
    }

    STRATEGY_CONFIG {
        string config_hash PK
        float weight_trend "Sum of 4 directional weights = 1.0"
        float weight_momentum
        float weight_volume
        float weight_bonus_breakout
        float volatility_veto_threshold "Separate Risk Gate"
        float entry_threshold
        float exit_threshold
        float stop_loss_pct
        float take_profit_pct
        float risk_per_trade_pct
        float max_exposure_pct
        float max_drawdown_limit_pct
        float monthly_profit_target_pct
        float commission_pct
        float slippage_pct
    }

    FACTOR_SNAPSHOT {
        string snapshot_id PK
        string ticker FK
        date trade_date FK
        float ema20
        float ema50
        float rsi14
        float volume_ratio
        float atr14_ratio "Volatility Risk Indicator"
        float trend_score "-1 to +1"
        float momentum_score "-1 to +1"
        float volume_score "-1 to +1"
        float breakout_conviction_score "-1 to +1 (Bonus)"
        boolean is_volatility_veto
    }

    DECISION_RECORD {
        string decision_id PK
        string snapshot_id FK
        string config_hash FK
        float weighted_score "-1 to +1 (Never probability)"
        string signal "BUY | SELL | HOLD | STAY_OUT"
        string position_status "FLAT | LONG"
        string reason_codes "JSON array"
        string explanation_text "Deterministic template"
    }

    BACKTEST_RUN {
        string run_id PK
        string config_hash FK
        string dataset_type "VALIDATION | UNSEEN_FINAL_TEST"
        date start_date
        date end_date
        float net_profit_after_costs
        float total_return_pct
        string win_rate "Float or 'N/A — No closed trades'"
        float max_drawdown_pct
        int closed_trades_count
        boolean monthly_target_achieved
        boolean is_locked "True for Unseen Final Test"
    }

    TRADE_LEDGER_ENTRY {
        string trade_id PK
        string run_id FK
        date entry_date
        date exit_date
        string action "LONG"
        int quantity
        float entry_price "Day t+1 Open + slippage"
        float exit_price
        float fees "Commission + slippage"
        float net_pnl
        string exit_reason "SIGNAL_SELL | STOP_LOSS | TAKE_PROFIT | DRAWDOWN_HALT"
    }

    ABLATION_RESULT {
        string ablation_id PK
        string run_id FK
        string model_variant "FULL | NO_BONUS | NO_MOMENTUM"
        float total_return_pct
        float max_drawdown_pct
        string win_rate
        int closed_trades_count
    }

    MARKET_DATA_BAR ||--|| FACTOR_SNAPSHOT : "computes"
    FACTOR_SNAPSHOT ||--o{ DECISION_RECORD : "evaluates"
    STRATEGY_CONFIG ||--o{ DECISION_RECORD : "governs"
    STRATEGY_CONFIG ||--o{ BACKTEST_RUN : "configures"
    BACKTEST_RUN ||--o{ TRADE_LEDGER_ENTRY : "records"
    BACKTEST_RUN ||--o{ ABLATION_RESULT : "compares (Validation only)"
```