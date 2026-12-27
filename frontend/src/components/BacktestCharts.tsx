"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { EquityPoint, MonthlyReturn } from "@/lib/api";

interface BacktestChartsProps {
  equityCurve: EquityPoint[];
  monthlyReturns: MonthlyReturn[];
  monthlyTargetPct: number;
  initialCapital: number;
}

export function BacktestCharts({
  equityCurve,
  monthlyReturns,
  monthlyTargetPct,
  initialCapital,
}: BacktestChartsProps) {
  const targetPctDisplay = +(monthlyTargetPct * 100).toFixed(2);
  const monthlyData = monthlyReturns.map((m) => ({
    month: m.month,
    returnPct: +(m.return_pct * 100).toFixed(2),
  }));

  return (
    <section aria-label="Performance Charts" className="grid grid-cols-1 lg:grid-cols-2 gap-xl">
      <article className="bg-surface text-on-surface border border-border rounded p-xl flex flex-col gap-md">
        <header className="flex flex-wrap items-center justify-between gap-sm">
          <h2 className="font-title text-title-sm text-on-surface">
            Equity Curve — Strategy vs. Buy &amp; Hold (${initialCapital.toLocaleString()} Initial)
          </h2>
          <div className="flex items-center gap-md">
            <div className="flex items-center gap-xs">
              <span className="w-3 h-0.5 bg-primary inline-block" aria-hidden="true" />
              <span className="font-label text-label-sm text-slate">Strategy</span>
            </div>
            <div className="flex items-center gap-xs">
              <span
                className="w-3 border-t-2 border-dashed border-ink-muted inline-block"
                aria-hidden="true"
              />
              <span className="font-label text-label-sm text-slate">Buy &amp; Hold</span>
            </div>
          </div>
        </header>

        <div className="w-full h-[220px] min-w-0">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={equityCurve} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid stroke="#232931" strokeDasharray="3 3" vertical={false} />
              <XAxis
                dataKey="date"
                tick={{ fill: "#848E9C", fontSize: 11 }}
                tickLine={false}
                axisLine={{ stroke: "#2B3139" }}
                minTickGap={32}
              />
              <YAxis
                domain={["auto", "auto"]}
                tick={{ fill: "#848E9C", fontSize: 11 }}
                tickLine={false}
                axisLine={false}
                width={58}
                tickFormatter={(v: number) => `$${(v / 1000).toFixed(1)}k`}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#1E2329",
                  borderColor: "#2B3139",
                  borderRadius: "6px",
                  fontSize: "12px",
                  color: "#EAECEF",
                }}
                itemStyle={{ color: "#EAECEF" }}
                labelStyle={{ color: "#848E9C" }}
                formatter={(value: unknown, name: unknown) => {
                  const n = Number(value);
                  const label = name === "equity" ? "Strategy" : "Buy & Hold";
                  return [
                    Number.isFinite(n)
                      ? `$${n.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
                      : "N/A",
                    label,
                  ];
                }}
              />
              <Line
                type="monotone"
                dataKey="buy_and_hold_equity"
                stroke="#848E9C"
                strokeWidth={1.75}
                strokeDasharray="5 4"
                dot={false}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="equity"
                stroke="#F0B90B"
                strokeWidth={2}
                dot={false}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </article>

      <article className="bg-surface text-on-surface border border-border rounded p-xl flex flex-col gap-md">
        <header className="flex flex-wrap items-center justify-between gap-sm">
          <h2 className="font-title text-title-sm text-on-surface">
            Monthly Returns vs. +{targetPctDisplay.toFixed(1)}% Target
          </h2>
          <div className="flex items-center gap-xs">
            <span
              className="w-3 border-t-2 border-dashed border-primary inline-block"
              aria-hidden="true"
            />
            <span className="font-label text-label-sm text-slate">
              +{targetPctDisplay.toFixed(1)}% Target
            </span>
          </div>
        </header>

        <div className="w-full h-[220px] min-w-0">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={monthlyData} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid stroke="#232931" strokeDasharray="3 3" vertical={false} />
              <XAxis
                dataKey="month"
                tick={{ fill: "#848E9C", fontSize: 11 }}
                tickLine={false}
                axisLine={{ stroke: "#2B3139" }}
              />
              <YAxis
                tick={{ fill: "#848E9C", fontSize: 11 }}
                tickLine={false}
                axisLine={false}
                width={48}
                tickFormatter={(v: number) => `${v > 0 ? "+" : ""}${v.toFixed(1)}%`}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#1E2329",
                  borderColor: "#2B3139",
                  borderRadius: "6px",
                  fontSize: "12px",
                  color: "#EAECEF",
                }}
                itemStyle={{ color: "#EAECEF" }}
                labelStyle={{ color: "#848E9C" }}
                formatter={(value: unknown) => {
                  const n = Number(value);
                  return [
                    Number.isFinite(n) ? `${n >= 0 ? "+" : ""}${n.toFixed(2)}%` : "N/A",
                    "Monthly Return",
                  ];
                }}
              />
              <ReferenceLine y={0} stroke="#2B3139" strokeWidth={1} />
              <ReferenceLine
                y={targetPctDisplay}
                stroke="#F0B90B"
                strokeDasharray="4 4"
                strokeWidth={1.5}
              />
              <Bar dataKey="returnPct" radius={[2, 2, 0, 0]} isAnimationActive={false}>
                {monthlyData.map((entry) => (
                  <Cell
                    key={entry.month}
                    fill={entry.returnPct >= 0 ? "#0ECB81" : "#F6465D"}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </article>
    </section>
  );
}
