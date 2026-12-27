export type SignalState = "BUY" | "SELL" | "HOLD" | "STAY OUT";
export type BacktestDataset = "VALIDATION" | "UNSEEN_FINAL_TEST";

export interface HealthResponse {
  status: string;
  ticker: string;
  config_hash: string;
  data_range: {
    start_date: string;
    end_date: string;
    total_rows: number;
  };
  available_dates_count: number;
}

export interface DirectionalFactorItem {
  raw: number | null;
  score: number | null;
  weight: number;
  contribution: number | null;
}

export interface DecisionSnapshot {
  date: string;
  split_label: string;
  decision: SignalState;
  weighted_score: number;
  entry_threshold: number;
  exit_threshold: number;
  position_status: "FLAT" | "LONG";
  risk_veto: {
    active: boolean;
    reasons: string[];
    volatility_pct: number | null;
    volatility_threshold: number;
  };
  factor_breakdown: {
    trend: DirectionalFactorItem;
    momentum: DirectionalFactorItem;
    volume: DirectionalFactorItem;
    breakout_conviction: DirectionalFactorItem;
    volatility_risk_gate: {
      atr_14: number | null;
      volatility_pct: number | null;
      threshold: number;
      veto_triggered: boolean;
    };
  };
  risk_preview: {
    price: number;
    equity: number;
    stop_loss_price: number;
    take_profit_price: number;
    risk_based_shares: number;
    exposure_capped_shares: number;
    position_size_shares: number;
    position_value: number;
    max_risk_dollars: number;
    exposure_pct: number;
    stop_loss_pct: number;
    take_profit_pct: number;
    risk_per_trade_pct: number;
    max_exposure_pct: number;
    max_drawdown_limit_pct: number;
    monthly_profit_target_pct: number;
  };
  reason_codes: string[];
  explanation: string;
}

export interface RecentDecisionItem {
  date: string;
  decision: SignalState;
  weighted_score: number;
  risk_veto_active: boolean;
}

export interface PriceBar {
  date: string;
  close: number;
  sma_20: number | null;
  sma_50: number | null;
  split: string;
}

export interface DashboardResponse {
  selected_date: string;
  split_label: string;
  ticker: string;
  simulation_mode: boolean;
  data_source_label: string;
  decision_snapshot: DecisionSnapshot;
  recent_decisions: RecentDecisionItem[];
  price_series: PriceBar[];
  available_dates: string[];
}

export interface BacktestKpis {
  start_date: string;
  end_date: string;
  trading_days: number;
  initial_capital: number;
  final_equity: number;
  net_profit: number;
  total_return_pct: number;
  buy_and_hold_final_equity: number;
  buy_and_hold_return_pct: number;
  excess_return_pct: number;
  closed_trades_count: number;
  winning_trades: number;
  losing_trades: number;
  win_rate: number | null;
  win_rate_display: string;
  max_drawdown_pct: number;
  total_fees_paid: number;
  has_open_position: boolean;
  open_position: {
    entry_date: string;
    quantity: number;
    entry_price: number;
    mark_price: number;
    unrealized_pnl: number;
  } | null;
  monthly_target_pct: number;
  monthly_target_hit_count: number;
  total_months: number;
  monthly_target_achievement_pct: number;
}

export interface EquityPoint {
  date: string;
  equity: number;
  buy_and_hold_equity: number;
  drawdown_pct: number;
  position_shares: number;
}

export interface MonthlyReturn {
  month: string;
  start_equity: number;
  end_equity: number;
  return_pct: number;
  target_pct: number;
  target_met: boolean;
}

export interface TradeEntry {
  trade_id: string;
  entry_date: string;
  exit_date: string;
  action: string;
  quantity: number;
  entry_price: number;
  exit_price: number;
  fees: number;
  net_pnl: number;
  return_pct: number;
  exit_reason: string;
  entry_score: number | null;
  exit_score: number | null;
  entry_reason_codes: string[];
  exit_reason_codes: string[];
}

export interface AblationItem {
  model_variant: string;
  weights: Record<string, number>;
  config_hash: string;
  net_profit: number;
  total_return_pct: number;
  delta_return_vs_full_pct: number;
  win_rate: number | null;
  win_rate_display: string;
  max_drawdown_pct: number;
  closed_trades_count: number;
}

export interface BacktestResponse {
  ticker: string;
  dataset: BacktestDataset;
  is_frozen_unseen: boolean;
  config_hash: string;
  kpis: BacktestKpis;
  cost_assumptions: {
    commission_pct: number;
    slippage_pct: number;
  };
  equity_curve: EquityPoint[];
  monthly_returns: MonthlyReturn[];
  trade_ledger: TradeEntry[];
  ablation_validation: AblationItem[] | null;
}

export interface StrategyResponse {
  ticker: string;
  market: string;
  data_overview: {
    ticker: string;
    price_convention: string;
    total_rows: number;
    data_quality: {
      row_count: number;
      start_date: string;
      end_date: string;
      missing_values_count: number;
      duplicate_dates_count: number;
      invalid_ohlc_rows_count: number;
      is_chronological: boolean;
    };
    splits: Record<
      "development" | "validation" | "unseen_final_test",
      {
        split_label: string;
        row_count: number;
        start_date: string;
        end_date: string;
        ratio: number;
      }
    >;
  };
  config: {
    config_hash: string;
    weights: Record<string, number>;
    entry_threshold: number;
    exit_threshold: number;
    volatility_veto_threshold: number;
    stop_loss_pct: number;
    take_profit_pct: number;
    risk_per_trade_pct: number;
    max_exposure_pct: number;
    max_drawdown_limit_pct: number;
    monthly_profit_target_pct: number;
    commission_pct: number;
    slippage_pct: number;
  };
  factor_definitions: Array<{
    key: string;
    name: string;
    role: string;
    weight: number | null;
    formula: string;
    rationale: string;
  }>;
  limitations: Array<{ title: string; detail: string }>;
  ai_log: Array<{
    area: string;
    ai_used_for: string;
    issue_caught: string;
    fix_applied: string;
  }>;
}

export interface AiAnalyzeRequest {
  ticker: "AAPL";
  mode: "decision" | "backtest";
  date?: string;
  dataset?: BacktestDataset;
  question?: string;
}

export interface AiAnalyzeResponse {
  ticker: string;
  mode: "decision" | "backtest";
  date?: string;
  dataset?: BacktestDataset;
  source: "gemini_live" | "deterministic_fallback";
  model: string | null;
  disclaimer: string;
  summary: string;
  bullets: string[];
}

const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body?.detail) detail = body.detail;
    } catch {
      // Ignore parse failure on non-JSON errors.
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export function getHealth(): Promise<HealthResponse> {
  return fetchJson<HealthResponse>("/api/health");
}

export function getDashboard(date?: string, signal?: AbortSignal): Promise<DashboardResponse> {
  const qs = date ? `?ticker=AAPL&date=${encodeURIComponent(date)}` : "?ticker=AAPL";
  return fetchJson<DashboardResponse>(`/api/dashboard${qs}`, { signal });
}

export function getBacktest(
  dataset: BacktestDataset,
  signal?: AbortSignal
): Promise<BacktestResponse> {
  return fetchJson<BacktestResponse>(
    `/api/backtest?ticker=AAPL&dataset=${encodeURIComponent(dataset)}`,
    { signal }
  );
}

export function getStrategy(): Promise<StrategyResponse> {
  return fetchJson<StrategyResponse>("/api/strategy?ticker=AAPL");
}

export function analyzeWithAI(payload: AiAnalyzeRequest): Promise<AiAnalyzeResponse> {
  return fetchJson<AiAnalyzeResponse>("/api/ai/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}
