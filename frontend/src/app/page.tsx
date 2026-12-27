"use client";

import { useCallback, useEffect, useState } from "react";
import { ChevronRight, Lock, Shield } from "lucide-react";
import { AiAnalystCard } from "@/components/AiAnalystCard";
import { AppShell } from "@/components/AppShell";
import { PriceChartCard } from "@/components/PriceChartCard";
import { EmptyBox, ErrorBanner, LoadingPanel } from "@/components/StatusViews";
import { getDashboard, type DashboardResponse, type SignalState } from "@/lib/api";
import { formatDayRange, formatShortDay } from "@/lib/dates";

const DEMO_JUMPS = [
  { date: "2026-12-24", label: "Latest (2026-12-24)" },
  { date: "2025-10-14", label: "Sample BUY (2025-10-14)" },
  { date: "2025-04-04", label: "Volatility Veto (2025-04-04)" },
];

function signalBadgeClass(signal: SignalState): string {
  if (signal === "BUY") return "bg-emerald-surface text-on-emerald-surface border-emerald/35";
  if (signal === "SELL") return "bg-red-surface text-on-red-surface border-red/35";
  return "bg-slate-surface text-on-slate-surface border-border";
}

function signalDotClass(signal: SignalState): string {
  if (signal === "BUY") return "bg-emerald";
  if (signal === "SELL") return "bg-red";
  return "bg-slate";
}

function fmtSigned(val: number | null, digits = 3): string {
  if (val === null || !Number.isFinite(val)) return "N/A";
  return `${val >= 0 ? "+" : ""}${val.toFixed(digits)}`;
}

function formatRawValue(key: string, raw: number | null): string {
  if (raw === null || !Number.isFinite(raw)) return "N/A";
  if (key === "trend") return `${raw >= 0 ? "+" : ""}${(raw * 100).toFixed(2)}%`;
  if (key === "momentum") return raw.toFixed(1);
  if (key === "volume") return `${raw.toFixed(2)}x`;
  return `${(raw * 100).toFixed(1)}%`;
}

export default function DecisionDashboardPage() {
  const [selectedDate, setSelectedDate] = useState<string | undefined>(undefined);
  const [data, setData] = useState<DashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = useCallback(async (date?: string, signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const payload = await getDashboard(date, signal);
      setData(payload);
    } catch (err) {
      if (err instanceof Error && err.name === "AbortError") return;
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadDashboard(selectedDate, controller.signal);
    return () => controller.abort();
  }, [loadDashboard, selectedDate]);

  const snap = data?.decision_snapshot;
  const activeDate = data?.selected_date ?? selectedDate ?? "";

  const directionalRows = snap
    ? [
        {
          key: "trend",
          label: "Trend (EMA20/50)",
          item: snap.factor_breakdown.trend,
        },
        {
          key: "momentum",
          label: "Momentum (RSI14)",
          item: snap.factor_breakdown.momentum,
        },
        {
          key: "volume",
          label: "Volume Confirmation",
          item: snap.factor_breakdown.volume,
        },
        {
          key: "breakout_conviction",
          label: "Breakout Conviction",
          item: snap.factor_breakdown.breakout_conviction,
        },
      ]
    : [];

  const volGate = snap?.factor_breakdown.volatility_risk_gate;
  const volPct = volGate?.volatility_pct ?? 0;
  const volThreshold = volGate?.threshold ?? 0.035;
  const volBarWidthPct = Math.min(100, (volPct / 0.05) * 100);
  const volMarkerPct = Math.min(100, (volThreshold / 0.05) * 100);

  return (
    <AppShell title="Decision Dashboard">
      {error ? (
        <ErrorBanner message={error} onRetry={() => void loadDashboard(selectedDate)} />
      ) : null}

      {loading && !data ? <LoadingPanel label="Loading decision dashboard..." /> : null}

      {data && snap ? (
        <>
          <section
            aria-label="Simulation Controls"
            className="bg-surface border border-border rounded px-lg py-md flex flex-wrap items-center justify-between gap-lg"
          >
            <div className="flex flex-wrap items-center gap-lg">
              <div className="flex items-center gap-sm">
                <span className="font-label text-label-md text-ink-muted">Ticker</span>
                <div className="px-md py-xs rounded-sm bg-surface-subtle border border-border font-label text-label-md text-on-surface">
                  AAPL (Apple Inc.)
                </div>
              </div>

              <div className="flex items-center gap-sm">
                <label
                  htmlFor="historical-date-select"
                  className="font-label text-label-md text-ink-muted"
                >
                  Historical Date
                </label>
                <select
                  id="historical-date-select"
                  value={activeDate}
                  onChange={(e) => setSelectedDate(e.target.value)}
                  className="px-md py-xs rounded-sm bg-surface-subtle border border-border font-label text-label-md text-on-surface tabular-nums focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                >
                  {data.available_dates
                    .slice()
                    .reverse()
                    .map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                </select>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-sm" role="group" aria-label="Quick-jump dates">
              {DEMO_JUMPS.map((jump) => {
                const isSelected = activeDate === jump.date;
                return (
                  <button
                    key={jump.date}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => setSelectedDate(jump.date)}
                    className={
                      isSelected
                        ? "px-md py-xs rounded-sm border border-primary bg-primary text-on-primary font-semibold font-label text-label-sm tabular-nums transition-colors"
                        : "px-md py-xs rounded-sm border border-border bg-surface-subtle text-slate hover:bg-[#222831] hover:text-on-surface font-label text-label-sm tabular-nums transition-colors"
                    }
                  >
                    {jump.label}
                  </button>
                );
              })}
            </div>
          </section>

          <div className="grid grid-cols-1 lg:grid-cols-8 gap-xl items-start">
            <div className="lg:col-span-5 flex flex-col gap-lg min-w-0">
              <article className="bg-surface text-on-surface border border-border rounded p-xl flex flex-col gap-lg">
                <div className="flex flex-wrap items-center justify-between gap-md">
                  <div className="flex flex-wrap items-center gap-md">
                    <span
                      role="status"
                      className={`inline-flex items-center gap-sm px-lg py-sm rounded-sm border ${signalBadgeClass(
                        snap.decision
                      )}`}
                    >
                      <span
                        className={`w-2 h-2 rounded-full ${signalDotClass(snap.decision)}`}
                        aria-hidden="true"
                      />
                      <span className="font-headline text-headline-lg font-bold tracking-tight">
                        {snap.decision}
                      </span>
                    </span>

                    <div className="flex flex-wrap items-center gap-sm">
                      <span
                        className={
                          snap.position_status === "LONG"
                            ? "inline-flex items-center px-sm py-xs rounded-xs bg-emerald-surface text-on-emerald-surface border border-emerald/35 font-label text-label-sm font-semibold whitespace-nowrap"
                            : "inline-flex items-center px-sm py-xs rounded-xs bg-slate-surface text-on-slate-surface border border-border font-label text-label-sm font-semibold whitespace-nowrap"
                        }
                      >
                        Position: {snap.position_status}
                      </span>

                      <span className="font-mono text-mono-sm font-semibold text-on-surface tabular-nums whitespace-nowrap">
                        Close: ${snap.risk_preview.price.toFixed(2)}
                      </span>

                      {data.split_label === "UNSEEN_FINAL_TEST" || data.split_label === "UNSEEN" ? (
                        <span className="inline-flex items-center gap-xs px-sm py-xs rounded-xs bg-[#131B2E] text-[#93C5FD] border border-[#3B82F6]/50 font-label text-label-sm font-semibold whitespace-nowrap">
                          <Lock className="w-3 h-3 text-[#60A5FA]" aria-hidden="true" />
                          <span>Unseen Test</span>
                        </span>
                      ) : (
                        <span className="inline-flex items-center px-sm py-xs rounded-xs bg-surface-subtle text-slate border border-border font-label text-label-sm whitespace-nowrap">
                          {data.split_label === "VALIDATION" ? "Validation" : "Dev"}
                        </span>
                      )}
                    </div>
                  </div>

                  {snap.risk_veto.active ? (
                    <span className="inline-flex items-center gap-xs px-md py-xs rounded-xs bg-amber-surface text-on-amber-surface border border-amber/40 font-label text-label-sm font-semibold">
                      RISK VETO ACTIVE
                    </span>
                  ) : null}
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-lg pt-md border-t border-border">
                  <div className="flex flex-col gap-xs">
                    <span className="font-label text-label-md text-ink-muted">
                      Weighted Decision Score
                    </span>
                    <span className="font-metric text-metric-xl text-on-surface tabular-nums">
                      {fmtSigned(snap.weighted_score)}
                    </span>
                    <span className="font-label text-label-sm text-ink-muted">
                      Weighted Factor Score — not a probability of profit
                    </span>
                  </div>
                  <div className="flex flex-col gap-xs">
                    <span className="font-label text-label-md text-ink-muted">Entry Threshold</span>
                    <span className="font-metric text-metric-md text-on-emerald-surface tabular-nums">
                      &gt;= {fmtSigned(snap.entry_threshold, 2)}
                    </span>
                    <span className="font-label text-label-sm text-ink-muted">Long entry gate</span>
                  </div>
                  <div className="flex flex-col gap-xs">
                    <span className="font-label text-label-md text-ink-muted">Exit Threshold</span>
                    <span className="font-metric text-metric-md text-slate tabular-nums">
                      &lt;= {fmtSigned(snap.exit_threshold, 2)}
                    </span>
                    <span className="font-label text-label-sm text-ink-muted">
                      Position exit trigger
                    </span>
                  </div>
                </div>

                <div className="p-md rounded-sm bg-surface-subtle border border-border">
                  <p className="font-body text-body-sm text-on-surface tabular-nums">
                    {snap.explanation}
                  </p>
                </div>
              </article>

              <section
                aria-label="Recent 10-Day Decisions"
                className="bg-surface border border-border rounded p-lg flex flex-col gap-md"
              >
                <div className="flex items-center justify-between gap-md">
                  <h2 className="font-title text-title-sm text-on-surface">
                    Recent {data.recent_decisions.length}-Day Decisions
                  </h2>
                  {data.recent_decisions.length > 0 ? (
                    <span className="font-label text-label-sm text-ink-muted tabular-nums whitespace-nowrap">
                      {formatDayRange(
                        data.recent_decisions[0].date,
                        data.recent_decisions[data.recent_decisions.length - 1].date
                      )}
                    </span>
                  ) : null}
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-5 gap-sm">
                  {data.recent_decisions.map((item) => {
                    const isCurrent = item.date === activeDate;
                    const firstYear = data.recent_decisions[0]?.date.slice(0, 4);
                    const showYear = Boolean(firstYear && item.date.slice(0, 4) !== firstYear);
                    return (
                      <button
                        key={item.date}
                        type="button"
                        title={item.date}
                        aria-pressed={isCurrent}
                        onClick={() => setSelectedDate(item.date)}
                        className={
                          isCurrent
                            ? "flex flex-col items-start gap-xs p-sm rounded-sm border border-primary bg-primary-surface text-left transition-colors"
                            : "flex flex-col items-start gap-xs p-sm rounded-sm border border-border bg-surface-subtle hover:bg-[#222831] text-left transition-colors"
                        }
                      >
                        <div className="w-full flex items-center justify-between gap-xs">
                          <span
                            className={`font-label text-label-sm tabular-nums whitespace-nowrap ${
                              isCurrent ? "text-on-primary-surface font-semibold" : "text-ink-muted"
                            }`}
                          >
                            {formatShortDay(item.date, showYear)}
                          </span>
                          <span
                            className={`font-mono text-mono-sm tabular-nums ${
                              item.weighted_score >= snap.entry_threshold
                                ? "text-on-emerald-surface"
                                : "text-slate"
                            }`}
                          >
                            {fmtSigned(item.weighted_score)}
                          </span>
                        </div>
                        <span
                          className={`px-sm py-xs rounded-xs font-label text-label-sm whitespace-nowrap ${
                            item.decision === "BUY"
                              ? "bg-emerald-surface text-on-emerald-surface"
                              : item.decision === "SELL"
                                ? "bg-red-surface text-on-red-surface"
                                : "bg-slate-surface text-on-slate-surface"
                          }`}
                        >
                          {item.decision}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </section>

              <PriceChartCard priceSeries={data.price_series} selectedDate={activeDate} />

              <details className="group bg-surface border border-border rounded">
                <summary className="flex items-center justify-between gap-md px-lg py-md cursor-pointer list-none hover:bg-[#222831] rounded">
                  <div className="flex items-center gap-sm">
                    <ChevronRight
                      className="w-4 h-4 text-slate transition-transform group-open:rotate-90"
                      aria-hidden="true"
                    />
                    <span className="font-title text-title-sm text-on-surface">
                      Decision Logic &amp; Reason Codes
                    </span>
                  </div>
                  <span className="font-mono text-mono-sm px-sm py-xs rounded-xs bg-surface-subtle text-on-surface border border-border">
                    {snap.reason_codes[0]}
                  </span>
                </summary>
                <div className="px-lg pb-lg pt-md border-t border-border flex flex-col gap-sm">
                  <div className="flex items-center justify-between font-body text-body-sm gap-md">
                    <span className="font-mono text-mono-sm text-on-surface">
                      {snap.reason_codes.join(", ")}
                    </span>
                    <span className="text-slate tabular-nums">
                      Score {fmtSigned(snap.weighted_score)} vs Entry{" "}
                      {fmtSigned(snap.entry_threshold, 2)} / Exit {fmtSigned(snap.exit_threshold, 2)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between font-body text-body-sm gap-md">
                    <span className="font-mono text-mono-sm text-on-surface">VOLATILITY_GATE</span>
                    <span className="text-slate tabular-nums">
                      ATR14/Close {(volPct * 100).toFixed(2)}% vs {(volThreshold * 100).toFixed(2)}%
                      veto limit ({snap.risk_veto.active ? "BLOCKED" : "CLEAR"})
                    </span>
                  </div>
                  <div className="flex items-center justify-between font-body text-body-sm gap-md">
                    <span className="font-mono text-mono-sm text-on-surface">EXECUTION_TIMING</span>
                    <span className="text-slate tabular-nums">
                      Day t Close signal executes at Day t+1 Open
                    </span>
                  </div>
                </div>
              </details>

              <AiAnalystCard
                key={`decision-${activeDate}`}
                mode="decision"
                date={activeDate}
                buttonLabel="Explain This Decision"
                placeholder="Optional: ask about this signal, risk veto, or sizing..."
              />
            </div>

            <div className="lg:col-span-3 flex flex-col gap-lg min-w-0">
              <article className="bg-surface text-on-surface border border-border rounded p-xl flex flex-col gap-lg">
                <header className="flex flex-col gap-xs">
                  <h2 className="font-title text-title-sm text-on-surface">Five-Factor Breakdown</h2>
                  <p className="font-label text-label-md text-ink-muted">
                    4 Directional Factors — Sum of Weights = 100%
                  </p>
                </header>

                <div className="flex flex-col gap-lg">
                  <div className="flex items-center justify-between font-mono text-mono-sm text-ink-muted tabular-nums pb-xs border-b border-border">
                    <span>-1.0</span>
                    <span>0.0</span>
                    <span>+1.0</span>
                  </div>

                  {directionalRows.map(({ key, label, item }) => {
                    const score = item.score ?? 0;
                    const contrib = item.contribution ?? 0;
                    const pctHalf = Math.min(50, Math.abs(score) * 50);
                    return (
                      <div key={key} className="flex flex-col gap-xs">
                        <div className="flex items-center justify-between gap-sm">
                          <span className="font-label text-label-md text-on-surface font-semibold">
                            {label}
                          </span>
                          <span className="font-mono text-mono-sm text-ink-muted tabular-nums">
                            Wt {(item.weight * 100).toFixed(0)}%
                          </span>
                        </div>
                        <div className="relative h-2.5 w-full rounded-xs bg-surface-subtle border border-border overflow-hidden">
                          <div
                            className="absolute left-1/2 top-0 bottom-0 w-px bg-slate z-10"
                            aria-hidden="true"
                          />
                          {score > 0 ? (
                            <div
                              className="absolute left-1/2 top-0 bottom-0 bg-emerald"
                              style={{ width: `${pctHalf}%` }}
                              aria-hidden="true"
                            />
                          ) : score < 0 ? (
                            <div
                              className="absolute right-1/2 top-0 bottom-0 bg-red"
                              style={{ width: `${pctHalf}%` }}
                              aria-hidden="true"
                            />
                          ) : null}
                        </div>
                        <div className="flex items-center justify-between font-label text-label-sm text-ink-muted tabular-nums">
                          <span>Raw: {formatRawValue(key, item.raw)}</span>
                          <span>
                            Score <strong className="text-on-surface">{fmtSigned(score)}</strong> ·
                            Contrib{" "}
                            <strong
                              className={
                                contrib > 0
                                  ? "text-on-emerald-surface"
                                  : contrib < 0
                                    ? "text-on-red-surface"
                                    : "text-slate"
                              }
                            >
                              {fmtSigned(contrib)}
                            </strong>
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>

                <div
                  className={
                    volGate?.veto_triggered
                      ? "rounded border border-amber/50 bg-amber-surface overflow-hidden"
                      : "rounded border border-border bg-surface-subtle overflow-hidden"
                  }
                >
                  <div className="px-md py-sm bg-surface-subtle border-b border-border flex items-center gap-xs">
                    <Shield className="w-4 h-4 text-amber shrink-0" aria-hidden="true" />
                    <span className="font-label text-label-sm text-on-surface-subtle font-semibold">
                      Volatility Risk Gate (Separate — Not a Directional Score)
                    </span>
                  </div>
                  <div className="p-md flex flex-col gap-md">
                    <div className="flex items-center justify-between gap-sm">
                      <div className="flex flex-col">
                        <span className="font-label text-label-sm text-ink-muted">
                          ATR14 / Close
                        </span>
                        <span className="font-metric text-metric-md text-on-surface tabular-nums">
                          {(volPct * 100).toFixed(2)}%
                        </span>
                      </div>
                      <div className="flex flex-col text-right">
                        <span className="font-label text-label-sm text-ink-muted">
                          Veto Threshold
                        </span>
                        <span className="font-metric text-metric-md text-on-amber-surface tabular-nums">
                          {(volThreshold * 100).toFixed(2)}%
                        </span>
                      </div>
                    </div>

                    <div className="flex flex-col gap-xs">
                      <div className="relative h-2.5 w-full rounded-xs bg-canvas border border-border overflow-hidden">
                        <div
                          className={`h-full ${volGate?.veto_triggered ? "bg-amber" : "bg-emerald"}`}
                          style={{ width: `${volBarWidthPct}%` }}
                          aria-hidden="true"
                        />
                        <div
                          className="absolute top-0 bottom-0 w-0.5 bg-amber z-10"
                          style={{ left: `${volMarkerPct}%` }}
                          aria-hidden="true"
                        />
                      </div>
                      <div className="flex items-center justify-between font-mono text-mono-sm text-ink-muted tabular-nums">
                        <span>0.00%</span>
                        <span className="text-on-amber-surface">
                          {(volThreshold * 100).toFixed(2)}% Veto
                        </span>
                        <span>5.00%</span>
                      </div>
                    </div>

                    <div>
                      {volGate?.veto_triggered ? (
                        <span
                          role="status"
                          className="inline-flex items-center gap-xs px-md py-xs rounded-xs bg-amber-surface text-on-amber-surface border border-amber/40 font-label text-label-sm font-semibold tabular-nums"
                        >
                          RISK VETO ACTIVE (&gt;= {(volThreshold * 100).toFixed(2)}% Limit)
                        </span>
                      ) : (
                        <span
                          role="status"
                          className="inline-flex items-center gap-xs px-md py-xs rounded-xs bg-emerald-surface text-on-emerald-surface border border-emerald/35 font-label text-label-sm tabular-nums"
                        >
                          CLEAR (Below {(volThreshold * 100).toFixed(2)}% Veto)
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              </article>

              <article className="bg-surface text-on-surface border border-border rounded p-xl flex flex-col gap-md">
                <header className="flex items-center justify-between gap-sm">
                  <h2 className="font-title text-title-sm text-on-surface">Risk Preview</h2>
                  <span className="font-label text-label-sm text-ink-muted">Simulated Sizing</span>
                </header>

                <div className="grid grid-cols-2 gap-md pt-xs">
                  <div className="p-md rounded-sm bg-surface-subtle border border-border flex flex-col gap-xs">
                    <span className="font-label text-label-sm text-ink-muted">Simulated Size</span>
                    <span className="font-title text-title-sm text-on-surface tabular-nums">
                      {snap.risk_preview.position_size_shares} shares ($
                      {snap.risk_preview.position_value.toLocaleString(undefined, {
                        minimumFractionDigits: 2,
                        maximumFractionDigits: 2,
                      })}
                      )
                    </span>
                  </div>
                  <div className="p-md rounded-sm bg-surface-subtle border border-border flex flex-col gap-xs">
                    <span className="font-label text-label-sm text-ink-muted">Stop-Loss</span>
                    <span className="font-title text-title-sm text-on-red-surface tabular-nums">
                      ${snap.risk_preview.stop_loss_price.toFixed(2)} (-
                      {(snap.risk_preview.stop_loss_pct * 100).toFixed(1)}%)
                    </span>
                  </div>
                  <div className="p-md rounded-sm bg-surface-subtle border border-border flex flex-col gap-xs">
                    <span className="font-label text-label-sm text-ink-muted">Take-Profit</span>
                    <span className="font-title text-title-sm text-on-emerald-surface tabular-nums">
                      ${snap.risk_preview.take_profit_price.toFixed(2)} (+
                      {(snap.risk_preview.take_profit_pct * 100).toFixed(1)}%)
                    </span>
                  </div>
                  <div className="p-md rounded-sm bg-surface-subtle border border-border flex flex-col gap-xs">
                    <span className="font-label text-label-sm text-ink-muted">Max Risk/Trade</span>
                    <span className="font-title text-title-sm text-on-surface tabular-nums">
                      ${snap.risk_preview.max_risk_dollars.toFixed(2)} (
                      {((snap.risk_preview.max_risk_dollars / snap.risk_preview.equity) * 100).toFixed(
                        2
                      )}
                      %)
                    </span>
                  </div>
                  <div className="p-md rounded-sm bg-surface-subtle border border-border flex flex-col gap-xs">
                    <span className="font-label text-label-sm text-ink-muted">
                      Portfolio Exposure
                    </span>
                    <span className="font-title text-title-sm text-on-surface tabular-nums">
                      {(snap.risk_preview.exposure_pct * 100).toFixed(2)}% (Max{" "}
                      {(snap.risk_preview.max_exposure_pct * 100).toFixed(0)}%)
                    </span>
                  </div>
                  <div className="p-md rounded-sm bg-surface-subtle border border-border flex flex-col gap-xs">
                    <span className="font-label text-label-sm text-ink-muted">
                      Drawdown Circuit Breaker
                    </span>
                    <span className="font-title text-title-sm text-on-surface tabular-nums">
                      {(snap.risk_preview.max_drawdown_limit_pct * 100).toFixed(1)}% Limit
                    </span>
                  </div>
                </div>
              </article>
            </div>
          </div>
        </>
      ) : !loading && !error ? (
        <EmptyBox message="No dashboard data available." />
      ) : null}
    </AppShell>
  );
}
