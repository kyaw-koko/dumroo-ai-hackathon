"use client";

import { Fragment, useCallback, useEffect, useMemo, useState } from "react";
import { ArrowUpDown, CheckCircle2, ChevronDown, ChevronRight, Lock } from "lucide-react";
import { AiAnalystCard } from "@/components/AiAnalystCard";
import { AppShell } from "@/components/AppShell";
import { BacktestCharts } from "@/components/BacktestCharts";
import { EmptyBox, ErrorBanner, LoadingPanel } from "@/components/StatusViews";
import { getBacktest, type BacktestDataset, type BacktestResponse, type TradeEntry } from "@/lib/api";

type SortKey =
  | "entry_date"
  | "exit_date"
  | "quantity"
  | "entry_price"
  | "exit_price"
  | "fees"
  | "net_pnl"
  | "exit_reason";

function exitReasonClass(reason: string): string {
  if (reason === "TAKE_PROFIT") {
    return "bg-emerald-surface text-on-emerald-surface border-emerald/35";
  }
  if (reason.startsWith("STOP_LOSS")) {
    return "bg-red-surface text-on-red-surface border-red/35";
  }
  return "bg-slate-surface text-on-slate-surface border-border";
}

export default function BacktestResultsPage() {
  const [dataset, setDataset] = useState<BacktestDataset>("VALIDATION");
  const [data, setData] = useState<BacktestResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [sortKey, setSortKey] = useState<SortKey>("entry_date");
  const [sortAsc, setSortAsc] = useState(true);
  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>({});

  const loadBacktest = useCallback(async (ds: BacktestDataset, signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const payload = await getBacktest(ds, signal);
      setData(payload);
      setExpandedIds({});
    } catch (err) {
      if (err instanceof Error && err.name === "AbortError") return;
      setError(err instanceof Error ? err.message : "Failed to load backtest results.");
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadBacktest(dataset, controller.signal);
    return () => controller.abort();
  }, [dataset, loadBacktest]);

  function handleSort(key: SortKey) {
    if (sortKey === key) {
      setSortAsc((prev) => !prev);
    } else {
      setSortKey(key);
      setSortAsc(true);
    }
  }

  function toggleRow(tradeId: string) {
    setExpandedIds((prev) => ({ ...prev, [tradeId]: !prev[tradeId] }));
  }

  const filteredTrades = useMemo(() => {
    if (!data) return [];
    const q = searchQuery.trim().toLowerCase();
    const list = data.trade_ledger.filter((t) => {
      if (!q) return true;
      return (
        t.entry_date.toLowerCase().includes(q) ||
        t.exit_date.toLowerCase().includes(q) ||
        t.exit_reason.toLowerCase().includes(q)
      );
    });
    return [...list].sort((a: TradeEntry, b: TradeEntry) => {
      const av = a[sortKey];
      const bv = b[sortKey];
      if (typeof av === "number" && typeof bv === "number") {
        return sortAsc ? av - bv : bv - av;
      }
      return sortAsc
        ? String(av).localeCompare(String(bv))
        : String(bv).localeCompare(String(av));
    });
  }, [data, searchQuery, sortAsc, sortKey]);

  const kpis = data?.kpis;
  const maxAblReturn = data?.ablation_validation
    ? Math.max(...data.ablation_validation.map((a) => Math.abs(a.total_return_pct)), 0.04)
    : 0.04;

  return (
    <AppShell title="Backtest Results">
      {error ? <ErrorBanner message={error} onRetry={() => void loadBacktest(dataset)} /> : null}
      {loading && !data ? <LoadingPanel label="Loading backtest results..." /> : null}

      {data && kpis ? (
        <>
          <section aria-label="Dataset Split & Assumptions" className="flex flex-col gap-sm">
            <div className="bg-surface border border-border rounded px-lg py-md flex flex-wrap items-center justify-between gap-md">
              <div
                className="inline-flex flex-wrap p-xs rounded-sm bg-surface-subtle border border-border gap-xs"
                role="tablist"
                aria-label="Backtest Dataset Split"
              >
                <button
                  type="button"
                  role="tab"
                  aria-selected={dataset === "VALIDATION"}
                  onClick={() => setDataset("VALIDATION")}
                  className={
                    dataset === "VALIDATION"
                      ? "px-md py-xs rounded-xs bg-primary text-on-primary border border-primary font-semibold font-label text-label-md tabular-nums whitespace-nowrap transition-colors"
                      : "px-md py-xs rounded-xs text-slate hover:text-on-surface font-label text-label-md tabular-nums whitespace-nowrap transition-colors"
                  }
                >
                  Validation · Oct 2025 – May 2026
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={dataset === "UNSEEN_FINAL_TEST"}
                  onClick={() => setDataset("UNSEEN_FINAL_TEST")}
                  className={
                    dataset === "UNSEEN_FINAL_TEST"
                      ? "inline-flex items-center gap-xs px-md py-xs rounded-xs bg-primary text-on-primary border border-primary font-semibold font-label text-label-md tabular-nums whitespace-nowrap transition-colors"
                      : "inline-flex items-center gap-xs px-md py-xs rounded-xs text-slate hover:text-on-surface font-label text-label-md tabular-nums whitespace-nowrap transition-colors"
                  }
                >
                  <span>Unseen Final Test · May – Dec 2026</span>
                  <Lock
                    className={`w-3.5 h-3.5 ${
                      dataset === "UNSEEN_FINAL_TEST" ? "text-on-primary" : "text-slate"
                    }`}
                    aria-hidden="true"
                  />
                </button>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-sm">
              <span className="inline-flex items-center px-md py-xs rounded-sm bg-surface-subtle border border-border font-mono text-mono-sm text-on-surface tabular-nums whitespace-nowrap">
                Fees: {(data.cost_assumptions.commission_pct * 100).toFixed(2)}% commission +{" "}
                {(data.cost_assumptions.slippage_pct * 100).toFixed(2)}% slippage / side
              </span>

              {!data.is_frozen_unseen ? (
                <span className="inline-flex items-center px-md py-xs rounded-sm bg-surface-subtle border border-border font-mono text-mono-sm text-slate tabular-nums whitespace-nowrap">
                  Config #{data.config_hash.slice(0, 8)}
                </span>
              ) : null}
            </div>

            {data.is_frozen_unseen ? (
              <div className="px-lg py-sm rounded-sm bg-[#131B2E] border border-[#3B82F6]/60 flex flex-wrap items-center justify-between gap-md">
                <div className="flex items-center gap-sm">
                  <Lock className="w-4 h-4 text-[#60A5FA] shrink-0" aria-hidden="true" />
                  <span className="font-label text-label-md text-[#EAECEF] font-semibold">
                    Locked unseen test period — no parameter tuning was performed on this data.
                  </span>
                </div>
                <span className="font-mono text-mono-sm px-sm py-xs rounded-xs bg-[#0B0E11] text-[#93C5FD] border border-[#3B82F6]/40 break-all">
                  FROZEN HASH: {data.config_hash}
                </span>
              </div>
            ) : (
              <div className="px-lg py-sm rounded-sm bg-surface-subtle border border-border flex flex-wrap items-center justify-between gap-md">
                <div className="flex items-center gap-sm">
                  <CheckCircle2 className="w-4 h-4 text-slate shrink-0" aria-hidden="true" />
                  <span className="font-label text-label-md text-on-surface-subtle">
                    Validation Split active — deterministic walk-forward evaluation window prior to
                    unseen holdout.
                  </span>
                </div>
                <span className="font-mono text-mono-sm px-sm py-xs rounded-xs bg-surface text-slate border border-border">
                  VALIDATION_SPLIT
                </span>
              </div>
            )}
          </section>

          <section
            aria-label="Backtest KPI Summary"
            className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-md"
          >
            <article className="bg-surface border border-border rounded p-lg flex flex-col gap-xs">
              <span className="font-label text-label-sm text-ink-muted">Net Profit (After Costs)</span>
              <span
                className={`font-metric text-metric-md tabular-nums ${
                  kpis.net_profit >= 0 ? "text-on-emerald-surface" : "text-on-red-surface"
                }`}
              >
                {kpis.net_profit >= 0 ? "+" : "-"}$
                {Math.abs(kpis.net_profit).toLocaleString(undefined, {
                  minimumFractionDigits: 2,
                  maximumFractionDigits: 2,
                })}
              </span>
              <span className="font-label text-label-sm text-ink-muted tabular-nums">
                ${kpis.initial_capital.toLocaleString()} initial · ${kpis.total_fees_paid.toFixed(2)}{" "}
                fees
              </span>
            </article>

            <article className="bg-surface border border-border rounded p-lg flex flex-col gap-xs">
              <span className="font-label text-label-sm text-ink-muted">Total Return</span>
              <span className="font-metric text-metric-md text-on-surface tabular-nums">
                {kpis.total_return_pct >= 0 ? "+" : ""}
                {(kpis.total_return_pct * 100).toFixed(2)}%
              </span>
              <span className="font-label text-label-sm text-ink-muted tabular-nums">
                Buy &amp; Hold: {kpis.buy_and_hold_return_pct >= 0 ? "+" : ""}
                {(kpis.buy_and_hold_return_pct * 100).toFixed(2)}%
              </span>
            </article>

            <article className="bg-surface border border-border rounded p-lg flex flex-col gap-xs">
              <span className="font-label text-label-sm text-ink-muted">Win Rate</span>
              <span className="font-metric text-metric-md text-on-surface tabular-nums">
                {kpis.win_rate_display}
              </span>
              <span className="font-label text-label-sm text-ink-muted tabular-nums">
                {kpis.winning_trades}W / {kpis.losing_trades}L (closed only)
              </span>
            </article>

            <article className="bg-surface border border-border rounded p-lg flex flex-col gap-xs">
              <span className="font-label text-label-sm text-ink-muted">Max Drawdown</span>
              <span className="font-metric text-metric-md text-on-surface tabular-nums">
                {(kpis.max_drawdown_pct * 100).toFixed(2)}%
              </span>
              <span className="font-label text-label-sm text-on-emerald-surface tabular-nums">
                Limit: 10.0% (Safe)
              </span>
            </article>

            <article className="bg-surface border border-border rounded p-lg flex flex-col gap-xs">
              <span className="font-label text-label-sm text-ink-muted">Closed Trades</span>
              <span className="font-metric text-metric-md text-on-surface tabular-nums">
                {kpis.closed_trades_count}
              </span>
              <span className="font-label text-label-sm text-ink-muted tabular-nums">
                {kpis.has_open_position ? "+1 open at split end" : "Flat at split end"}
              </span>
            </article>

            <article className="bg-surface border border-border rounded p-lg flex flex-col gap-xs">
              <span className="font-label text-label-sm text-ink-muted">
                Monthly Target (&gt;={(kpis.monthly_target_pct * 100).toFixed(0)}%)
              </span>
              <span className="font-metric text-metric-md text-on-surface tabular-nums">
                {kpis.monthly_target_hit_count} / {kpis.total_months} mos
              </span>
              <span className="font-label text-label-sm text-ink-muted tabular-nums">
                {(kpis.monthly_target_achievement_pct * 100).toFixed(1)}% achievement
              </span>
            </article>
          </section>

          <BacktestCharts
            equityCurve={data.equity_curve}
            monthlyReturns={data.monthly_returns}
            monthlyTargetPct={kpis.monthly_target_pct}
            initialCapital={kpis.initial_capital}
          />

          {data.ablation_validation ? (
            <article className="bg-surface text-on-surface border border-border rounded p-xl flex flex-col gap-lg">
              <header className="flex items-center justify-between gap-md">
                <h2 className="font-title text-title-sm text-on-surface">
                  3-Model Mini Ablation (Validation Split Only)
                </h2>
                <span className="font-label text-label-sm text-ink-muted">
                  Factor Sensitivity Check
                </span>
              </header>

              <div className="grid grid-cols-1 lg:grid-cols-8 gap-xl items-center">
                <div className="lg:col-span-5 overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-border font-label text-label-sm text-ink-muted">
                        <th className="py-sm pr-md font-medium">Model Variant</th>
                        <th className="py-sm px-sm font-medium text-right">Net P&amp;L</th>
                        <th className="py-sm px-sm font-medium text-right">Return</th>
                        <th className="py-sm px-sm font-medium text-right">Delta</th>
                        <th className="py-sm px-sm font-medium text-right">Win Rate</th>
                        <th className="py-sm px-sm font-medium text-right">Max DD</th>
                        <th className="py-sm pl-sm font-medium text-right">Trades</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border font-body text-body-sm tabular-nums">
                      {data.ablation_validation.map((row, idx) => (
                        <tr
                          key={row.model_variant}
                          className={idx === 0 ? "bg-primary-surface" : undefined}
                        >
                          <td className="py-md pr-md font-semibold text-on-surface">
                            {row.model_variant}
                          </td>
                          <td className="py-md px-sm text-right font-semibold text-on-emerald-surface">
                            {row.net_profit >= 0 ? "+" : "-"}$
                            {Math.abs(row.net_profit).toFixed(2)}
                          </td>
                          <td className="py-md px-sm text-right font-semibold text-on-surface">
                            {(row.total_return_pct * 100).toFixed(2)}%
                          </td>
                          <td className="py-md px-sm text-right text-slate">
                            {row.delta_return_vs_full_pct >= 0 ? "+" : ""}
                            {(row.delta_return_vs_full_pct * 100).toFixed(2)}%
                          </td>
                          <td className="py-md px-sm text-right text-on-surface">
                            {row.win_rate_display}
                          </td>
                          <td className="py-md px-sm text-right text-slate">
                            {(row.max_drawdown_pct * 100).toFixed(2)}%
                          </td>
                          <td className="py-md pl-sm text-right text-slate">
                            {row.closed_trades_count}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="lg:col-span-3 p-lg rounded-sm bg-surface-subtle border border-border flex flex-col gap-md">
                  <span className="font-label text-label-sm text-ink-muted">
                    Return &amp; Win Rate Comparison
                  </span>
                  {data.ablation_validation.map((row, idx) => {
                    const widthPct = Math.min(
                      100,
                      Math.max(8, (Math.abs(row.total_return_pct) / maxAblReturn) * 100)
                    );
                    return (
                      <div key={row.model_variant} className="flex flex-col gap-xs">
                        <div className="flex items-center justify-between font-label text-label-sm tabular-nums">
                          <span className="text-on-surface font-medium">{row.model_variant}</span>
                          <span className="text-slate">
                            +{(row.total_return_pct * 100).toFixed(2)}% · {row.win_rate_display}
                          </span>
                        </div>
                        <div className="h-2 w-full rounded-xs bg-canvas border border-border overflow-hidden">
                          <div
                            className={`h-full ${idx === 0 ? "bg-primary" : "bg-slate"}`}
                            style={{ width: `${widthPct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </article>
          ) : (
            <article className="bg-[#131B2E] text-on-surface border border-[#3B82F6]/50 rounded p-xl flex items-center gap-md">
              <Lock className="w-5 h-5 text-[#60A5FA] shrink-0" aria-hidden="true" />
              <div className="flex flex-col gap-xs">
                <h2 className="font-title text-title-sm text-on-surface">
                  Ablation Restricted to Validation Split
                </h2>
                <p className="font-body text-body-sm text-slate">
                  Factor ablation comparisons are intentionally disabled on the Unseen Final Test to
                  prevent post-hoc model selection or test-set leakage.
                </p>
              </div>
            </article>
          )}

          <AiAnalystCard
            key={`backtest-${dataset}`}
            mode="backtest"
            dataset={dataset}
            buttonLabel="Critique This Backtest"
            placeholder="Optional: ask about drawdown, win rate, or ablation..."
          />

          <article className="bg-surface text-on-surface border border-border rounded p-xl flex flex-col gap-md">
            <header className="flex flex-wrap items-center justify-between gap-md">
              <div className="flex items-center gap-sm">
                <h2 className="font-title text-title-sm text-on-surface">Closed Trade Ledger</h2>
                <span className="font-label text-label-sm text-ink-muted tabular-nums">
                  ({kpis.closed_trades_count} closed
                  {kpis.has_open_position ? " · 1 open at split end" : ""})
                </span>
              </div>

              <div className="w-full sm:w-72">
                <input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Filter by date or exit reason..."
                  aria-label="Filter closed trade ledger by date or exit reason"
                  className="w-full px-md py-xs rounded-sm bg-surface-subtle text-on-surface border border-border placeholder:text-ink-muted font-body text-body-sm focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                />
              </div>
            </header>

            {filteredTrades.length === 0 ? (
              <EmptyBox message="No closed trades match your current filter." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-surface-subtle border-b border-border font-label text-label-sm text-ink-muted">
                      {(
                        [
                          ["entry_date", "Entry Date", false],
                          ["exit_date", "Exit Date", false],
                        ] as const
                      ).map(([k, label]) => (
                        <th key={k} className="py-sm pr-md font-medium">
                          <button
                            type="button"
                            onClick={() => handleSort(k)}
                            className="inline-flex items-center gap-xs hover:text-on-surface"
                          >
                            <span>{label}</span>
                            <ArrowUpDown className="w-3 h-3" aria-hidden="true" />
                          </button>
                        </th>
                      ))}
                      <th className="py-sm px-sm font-medium">Action</th>
                      {(
                        [
                          ["quantity", "Qty"],
                          ["entry_price", "Entry Price"],
                          ["exit_price", "Exit Price"],
                          ["fees", "Fees"],
                          ["net_pnl", "Net P&L"],
                        ] as const
                      ).map(([k, label]) => (
                        <th key={k} className="py-sm px-sm font-medium text-right">
                          <button
                            type="button"
                            onClick={() => handleSort(k)}
                            className="inline-flex items-center gap-xs hover:text-on-surface ml-auto"
                          >
                            <span>{label}</span>
                            <ArrowUpDown className="w-3 h-3" aria-hidden="true" />
                          </button>
                        </th>
                      ))}
                      <th className="py-sm px-sm font-medium">
                        <button
                          type="button"
                          onClick={() => handleSort("exit_reason")}
                          className="inline-flex items-center gap-xs hover:text-on-surface"
                        >
                          <span>Exit Reason</span>
                          <ArrowUpDown className="w-3 h-3" aria-hidden="true" />
                        </button>
                      </th>
                      <th className="py-sm pl-sm font-medium text-right">
                        <span className="sr-only">Details</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border font-body text-body-sm tabular-nums">
                    {filteredTrades.map((trade) => {
                      const isExpanded = Boolean(expandedIds[trade.trade_id]);
                      return (
                        <Fragment key={trade.trade_id}>
                          <tr className="hover:bg-[#222831] transition-colors">
                            <td className="py-md pr-md font-mono text-mono-sm text-on-surface">
                              {trade.entry_date}
                            </td>
                            <td className="py-md px-sm font-mono text-mono-sm text-on-surface">
                              {trade.exit_date}
                            </td>
                            <td className="py-md px-sm">
                              <span className="font-mono text-mono-sm text-slate">
                                {trade.action}
                              </span>
                            </td>
                            <td className="py-md px-sm text-right text-on-surface">
                              {trade.quantity}
                            </td>
                            <td className="py-md px-sm text-right text-on-surface">
                              ${trade.entry_price.toFixed(2)}
                            </td>
                            <td className="py-md px-sm text-right text-on-surface">
                              ${trade.exit_price.toFixed(2)}
                            </td>
                            <td className="py-md px-sm text-right text-ink-muted">
                              ${trade.fees.toFixed(2)}
                            </td>
                            <td
                              className={`py-md px-sm text-right font-semibold ${
                                trade.net_pnl >= 0
                                  ? "text-on-emerald-surface"
                                  : "text-on-red-surface"
                              }`}
                            >
                              {trade.net_pnl >= 0 ? "+" : "-"}$
                              {Math.abs(trade.net_pnl).toFixed(2)}
                            </td>
                            <td className="py-md px-sm">
                              <span
                                className={`inline-flex items-center px-sm py-xs rounded-xs border font-mono text-mono-sm ${exitReasonClass(
                                  trade.exit_reason
                                )}`}
                              >
                                {trade.exit_reason}
                              </span>
                            </td>
                            <td className="py-md pl-sm text-right">
                              <button
                                type="button"
                                onClick={() => toggleRow(trade.trade_id)}
                                aria-expanded={isExpanded}
                                aria-label={`Toggle details for ${trade.entry_date} trade`}
                                className="p-xs rounded-xs text-slate hover:text-on-surface hover:bg-surface-subtle"
                              >
                                {isExpanded ? (
                                  <ChevronDown className="w-4 h-4" aria-hidden="true" />
                                ) : (
                                  <ChevronRight className="w-4 h-4" aria-hidden="true" />
                                )}
                              </button>
                            </td>
                          </tr>
                          {isExpanded ? (
                            <tr className="bg-surface-subtle">
                              <td colSpan={10} className="px-lg py-md font-body text-body-sm text-slate">
                                Entry Score:{" "}
                                {trade.entry_score !== null ? trade.entry_score.toFixed(3) : "N/A"}{" "}
                                ({trade.entry_reason_codes.join(", ")}) · Exit Score:{" "}
                                {trade.exit_score !== null ? trade.exit_score.toFixed(3) : "N/A"} (
                                {trade.exit_reason_codes.join(", ")}) · Return:{" "}
                                {(trade.return_pct * 100).toFixed(2)}%
                              </td>
                            </tr>
                          ) : null}
                        </Fragment>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </article>
        </>
      ) : !loading && !error ? (
        <EmptyBox message="No backtest data available." />
      ) : null}
    </AppShell>
  );
}
