"use client";

import { useCallback, useEffect, useState } from "react";
import { Lock, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyBox, ErrorBanner, LoadingPanel } from "@/components/StatusViews";
import { getStrategy, type StrategyResponse } from "@/lib/api";

export default function StrategyMethodologyPage() {
  const [data, setData] = useState<StrategyResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadStrategy = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const payload = await getStrategy();
      setData(payload);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load strategy metadata.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadStrategy();
  }, [loadStrategy]);

  const dq = data?.data_overview.data_quality;
  const splits = data?.data_overview.splits;
  const cfg = data?.config;

  return (
    <AppShell
      title="Strategy & Methodology"
      subtitleMono={dq ? `${dq.start_date} → ${dq.end_date}` : undefined}
    >
      {error ? <ErrorBanner message={error} onRetry={() => void loadStrategy()} /> : null}
      {loading && !data ? <LoadingPanel label="Loading strategy and methodology..." /> : null}

      {data && dq && splits && cfg ? (
        <>
          <article className="bg-surface text-on-surface border border-border rounded p-xl flex flex-col gap-lg">
            <header className="flex items-center justify-between gap-md">
              <h2 className="font-title text-title-sm text-on-surface">
                Data Overview &amp; Chronological Split Timeline
              </h2>
              <span className="font-label text-label-sm text-ink-muted">
                Strict Out-of-Time Partitioning
              </span>
            </header>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-md">
              <div className="p-md rounded-sm bg-canvas border border-border flex flex-col gap-xs">
                <span className="font-label text-label-sm text-ink-muted">Ticker &amp; Market</span>
                <span className="font-title text-title-sm text-on-surface">
                  {data.ticker} ({data.market})
                </span>
              </div>
              <div className="p-md rounded-sm bg-canvas border border-border flex flex-col gap-xs">
                <span className="font-label text-label-sm text-ink-muted">Price Convention</span>
                <span className="font-mono text-mono-sm text-on-surface">
                  {data.data_overview.price_convention}
                </span>
              </div>
              <div className="p-md rounded-sm bg-canvas border border-border flex flex-col gap-xs">
                <span className="font-label text-label-sm text-ink-muted">Range</span>
                <span className="font-title text-title-sm text-on-surface tabular-nums">
                  {dq.start_date} → {dq.end_date} ({dq.row_count} days)
                </span>
              </div>
              <div className="p-md rounded-sm bg-canvas border border-border flex flex-col gap-xs">
                <span className="font-label text-label-sm text-ink-muted">Quality Checks</span>
                <div>
                  <span className="inline-flex items-center px-sm py-xs rounded-xs bg-emerald-surface text-on-emerald-surface border border-emerald font-label text-label-sm tabular-nums">
                    {dq.missing_values_count} Missing · {dq.duplicate_dates_count} Duplicates ·{" "}
                    {dq.invalid_ohlc_rows_count} Invalid OHLC
                  </span>
                </div>
              </div>
            </div>

            <div className="flex flex-col gap-sm pt-xs">
              <div
                className="grid grid-cols-5 gap-xs h-3 w-full"
                role="img"
                aria-label="Chronological split bar: 60% Development, 20% Validation, 20% Unseen Final Test"
              >
                <div className="col-span-3 rounded-xs bg-slate" title="Development (60%)" />
                <div className="col-span-1 rounded-xs bg-primary" title="Validation (20%)" />
                <div
                  className="col-span-1 rounded-xs bg-on-primary-surface"
                  title="Unseen Final Test (20%)"
                />
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-3 gap-md pt-xs">
                <div className="flex items-center gap-sm">
                  <span className="w-2.5 h-2.5 rounded-xs bg-slate shrink-0" aria-hidden="true" />
                  <span className="font-label text-label-md text-on-surface tabular-nums">
                    Development{" "}
                    <span className="text-ink-muted">
                      ({(splits.development.ratio * 100).toFixed(0)}% · {splits.development.row_count}{" "}
                      rows · {splits.development.start_date} to {splits.development.end_date})
                    </span>
                  </span>
                </div>
                <div className="flex items-center gap-sm">
                  <span className="w-2.5 h-2.5 rounded-xs bg-primary shrink-0" aria-hidden="true" />
                  <span className="font-label text-label-md text-on-surface tabular-nums">
                    Validation{" "}
                    <span className="text-ink-muted">
                      ({(splits.validation.ratio * 100).toFixed(0)}% · {splits.validation.row_count}{" "}
                      rows · {splits.validation.start_date} to {splits.validation.end_date})
                    </span>
                  </span>
                </div>
                <div className="flex items-center gap-sm">
                  <span
                    className="w-2.5 h-2.5 rounded-xs bg-on-primary-surface shrink-0"
                    aria-hidden="true"
                  />
                  <span className="font-label text-label-md text-on-surface tabular-nums inline-flex items-center gap-xs">
                    <span>Unseen Final Test</span>
                    <Lock className="w-3.5 h-3.5 text-on-primary-surface" aria-hidden="true" />
                    <span className="text-ink-muted">
                      ({(splits.unseen_final_test.ratio * 100).toFixed(0)}% ·{" "}
                      {splits.unseen_final_test.row_count} rows ·{" "}
                      {splits.unseen_final_test.start_date} to {splits.unseen_final_test.end_date})
                    </span>
                  </span>
                </div>
              </div>
            </div>
          </article>

          <article className="bg-surface text-on-surface border border-border rounded p-xl flex flex-col gap-md">
            <header className="flex flex-wrap items-center justify-between gap-md">
              <h2 className="font-title text-title-sm text-on-surface">
                Factor Configuration (Read-Only)
              </h2>
              <span className="inline-flex items-center px-sm py-xs rounded-xs bg-primary-surface text-on-primary-surface border border-border font-label text-label-sm tabular-nums">
                Directional Weights Sum = 100%
              </span>
            </header>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-border font-label text-label-sm text-ink-muted">
                    <th className="py-sm pr-md font-medium">Factor</th>
                    <th className="py-sm px-sm font-medium">Role</th>
                    <th className="py-sm px-sm font-medium">Formula Summary</th>
                    <th className="py-sm px-sm font-medium">Rationale</th>
                    <th className="py-sm pl-sm font-medium text-right">Weight / Gate</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border font-body text-body-sm tabular-nums">
                  {data.factor_definitions.map((factor) => {
                    const isRiskGate = factor.weight === null;
                    return (
                      <tr key={factor.key} className={isRiskGate ? "bg-canvas" : undefined}>
                        <td className="py-md pr-md font-semibold text-on-surface">{factor.name}</td>
                        <td className="py-md px-sm">
                          <span
                            className={
                              isRiskGate
                                ? "inline-flex items-center px-sm py-xs rounded-xs bg-amber-surface text-on-amber-surface border border-amber font-label text-label-sm"
                                : "inline-flex items-center px-sm py-xs rounded-xs bg-slate-surface text-on-slate-surface border border-border font-label text-label-sm"
                            }
                          >
                            {isRiskGate ? "Risk Gate" : factor.role}
                          </span>
                        </td>
                        <td className="py-md px-sm font-mono text-mono-sm text-on-surface">
                          {factor.formula}
                        </td>
                        <td className="py-md px-sm text-slate">{factor.rationale}</td>
                        <td
                          className={`py-md pl-sm text-right font-mono text-mono-sm font-semibold ${
                            isRiskGate ? "text-on-amber-surface" : "text-on-surface"
                          }`}
                        >
                          {isRiskGate
                            ? `Veto >= ${(cfg.volatility_veto_threshold * 100).toFixed(2)}%`
                            : `${((factor.weight ?? 0) * 100).toFixed(0)}%`}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </article>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-xl items-stretch">
            <article className="bg-surface text-on-surface border border-border rounded p-xl flex flex-col justify-between gap-lg">
              <div className="flex flex-col gap-md">
                <header className="flex items-center justify-between gap-sm">
                  <h2 className="font-title text-title-sm text-on-surface">
                    Risk Controls, Costs &amp; Frozen Hash
                  </h2>
                  <span className="font-label text-label-sm text-ink-muted">
                    Immutable Parameters
                  </span>
                </header>

                <div className="grid grid-cols-2 gap-sm tabular-nums">
                  <div className="p-md rounded-sm bg-canvas border border-border flex items-center justify-between gap-sm">
                    <span className="font-label text-label-sm text-ink-muted">Stop-Loss</span>
                    <span className="font-mono text-mono-sm font-semibold text-on-red-surface">
                      {(cfg.stop_loss_pct * 100).toFixed(1)}%
                    </span>
                  </div>
                  <div className="p-md rounded-sm bg-canvas border border-border flex items-center justify-between gap-sm">
                    <span className="font-label text-label-sm text-ink-muted">Take-Profit</span>
                    <span className="font-mono text-mono-sm font-semibold text-on-emerald-surface">
                      {(cfg.take_profit_pct * 100).toFixed(1)}%
                    </span>
                  </div>
                  <div className="p-md rounded-sm bg-canvas border border-border flex items-center justify-between gap-sm">
                    <span className="font-label text-label-sm text-ink-muted">Risk / Trade</span>
                    <span className="font-mono text-mono-sm font-semibold text-on-surface">
                      {(cfg.risk_per_trade_pct * 100).toFixed(1)}%
                    </span>
                  </div>
                  <div className="p-md rounded-sm bg-canvas border border-border flex items-center justify-between gap-sm">
                    <span className="font-label text-label-sm text-ink-muted">Max Exposure</span>
                    <span className="font-mono text-mono-sm font-semibold text-on-surface">
                      {(cfg.max_exposure_pct * 100).toFixed(1)}%
                    </span>
                  </div>
                  <div className="p-md rounded-sm bg-canvas border border-border flex items-center justify-between gap-sm">
                    <span className="font-label text-label-sm text-ink-muted">Max Drawdown CB</span>
                    <span className="font-mono text-mono-sm font-semibold text-on-surface">
                      {(cfg.max_drawdown_limit_pct * 100).toFixed(1)}%
                    </span>
                  </div>
                  <div className="p-md rounded-sm bg-canvas border border-border flex items-center justify-between gap-sm">
                    <span className="font-label text-label-sm text-ink-muted">Monthly Target</span>
                    <span className="font-mono text-mono-sm font-semibold text-on-primary-surface">
                      {(cfg.monthly_profit_target_pct * 100).toFixed(1)}%
                    </span>
                  </div>
                  <div className="p-md rounded-sm bg-canvas border border-border flex items-center justify-between gap-sm">
                    <span className="font-label text-label-sm text-ink-muted">Commission</span>
                    <span className="font-mono text-mono-sm text-on-surface">
                      {(cfg.commission_pct * 100).toFixed(2)}% / side
                    </span>
                  </div>
                  <div className="p-md rounded-sm bg-canvas border border-border flex items-center justify-between gap-sm">
                    <span className="font-label text-label-sm text-ink-muted">Slippage</span>
                    <span className="font-mono text-mono-sm text-on-surface">
                      {(cfg.slippage_pct * 100).toFixed(2)}% / side
                    </span>
                  </div>
                </div>
              </div>

              <div className="p-md rounded-sm bg-surface-subtle border border-border flex flex-wrap items-center justify-between gap-md">
                <span className="font-label text-label-sm text-slate">
                  Frozen SHA-256 Config Hash
                </span>
                <code className="font-mono text-mono-sm text-on-surface tabular-nums break-all">
                  {cfg.config_hash}
                </code>
              </div>
            </article>

            <article className="bg-surface text-on-surface border border-border rounded p-xl flex flex-col justify-between gap-lg">
              <div className="flex flex-col gap-md">
                <header className="flex items-center justify-between gap-sm">
                  <h2 className="font-title text-title-sm text-on-surface">
                    Honest Limitations &amp; AI Isolation
                  </h2>
                  <span className="font-label text-label-sm text-ink-muted">Scope Boundaries</span>
                </header>

                <ul className="flex flex-col gap-sm pl-lg list-disc font-body text-body-sm text-slate">
                  {data.limitations.map((item) => (
                    <li key={item.title}>
                      <strong className="font-semibold text-on-surface">{item.title}:</strong>{" "}
                      {item.detail}
                    </li>
                  ))}
                </ul>
              </div>

              <div className="p-md rounded-sm bg-primary-surface border border-border flex items-start gap-sm">
                <ShieldCheck
                  className="w-4 h-4 text-on-primary-surface shrink-0 mt-0.5"
                  aria-hidden="true"
                />
                <p className="font-body text-body-sm text-on-primary-surface">
                  <strong className="font-semibold">AI Isolation Guarantee:</strong> The AI Research
                  Analyst is strictly read-only and never controls trading signals, risk gates, or
                  backtest math.
                </p>
              </div>
            </article>
          </div>

          <article className="bg-surface text-on-surface border border-border rounded p-xl flex flex-col gap-md">
            <header className="flex items-center justify-between gap-md">
              <h2 className="font-title text-title-sm text-on-surface">AI Development Log</h2>
              <span className="font-label text-label-sm text-ink-muted">
                Engineering Audit Trail
              </span>
            </header>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-border font-label text-label-sm text-ink-muted">
                    <th className="py-sm pr-md font-medium">Task / Feature</th>
                    <th className="py-sm px-md font-medium">How AI Was Used</th>
                    <th className="py-sm px-md font-medium">What AI Got Wrong</th>
                    <th className="py-sm pl-md font-medium">What We Changed / Rejected</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border font-body text-body-sm">
                  {data.ai_log.map((row) => (
                    <tr key={row.area}>
                      <td className="py-md pr-md font-semibold text-on-surface align-top">
                        {row.area}
                      </td>
                      <td className="py-md px-md text-slate align-top">{row.ai_used_for}</td>
                      <td className="py-md px-md text-on-red-surface align-top">
                        {row.issue_caught}
                      </td>
                      <td className="py-md pl-md text-on-surface align-top">{row.fix_applied}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </article>
        </>
      ) : !loading && !error ? (
        <EmptyBox message="No strategy metadata available." />
      ) : null}
    </AppShell>
  );
}
