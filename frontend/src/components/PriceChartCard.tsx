"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { PriceBar } from "@/lib/api";

interface PriceChartCardProps {
  priceSeries: PriceBar[];
  selectedDate: string;
}

export function PriceChartCard({ priceSeries, selectedDate }: PriceChartCardProps) {
  return (
    <article className="bg-surface text-on-surface border border-border rounded p-xl flex flex-col gap-md">
      <header className="flex flex-wrap items-center justify-between gap-md">
        <h2 className="font-title text-title-sm text-on-surface">
          AAPL Daily Price &amp; Moving Averages ({priceSeries.length}d Window)
        </h2>
        <div className="flex items-center gap-lg">
          <div className="flex items-center gap-xs">
            <span className="w-3 h-0.5 bg-on-surface inline-block" aria-hidden="true" />
            <span className="font-label text-label-sm text-slate">Close</span>
          </div>
          <div className="flex items-center gap-xs">
            <span className="w-3 h-0.5 bg-primary inline-block" aria-hidden="true" />
            <span className="font-label text-label-sm text-slate">SMA20</span>
          </div>
          <div className="flex items-center gap-xs">
            <span className="w-3 h-0.5 bg-amber inline-block" aria-hidden="true" />
            <span className="font-label text-label-sm text-slate">SMA50</span>
          </div>
        </div>
      </header>

      <div className="w-full h-[240px] min-w-0">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={priceSeries} margin={{ top: 12, right: 12, left: 0, bottom: 0 }}>
            <CartesianGrid stroke="#E2E8F0" strokeDasharray="3 3" vertical={false} />
            <XAxis
              dataKey="date"
              tick={{ fill: "#64748B", fontSize: 11 }}
              tickLine={false}
              axisLine={{ stroke: "#E2E8F0" }}
              minTickGap={36}
            />
            <YAxis
              domain={["auto", "auto"]}
              tick={{ fill: "#64748B", fontSize: 11 }}
              tickLine={false}
              axisLine={false}
              width={52}
              tickFormatter={(v: number) => `$${v.toFixed(0)}`}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: "#FFFFFF",
                borderColor: "#E2E8F0",
                borderRadius: "6px",
                fontSize: "12px",
              }}
              formatter={(value: unknown, name: unknown) => {
                const n = Number(value);
                const label =
                  name === "close" ? "Close" : name === "sma_20" ? "SMA20" : "SMA50";
                return [Number.isFinite(n) ? `$${n.toFixed(2)}` : "N/A", label];
              }}
            />
            <ReferenceLine
              x={selectedDate}
              stroke="#059669"
              strokeDasharray="4 4"
              strokeWidth={1.5}
            />
            <Line
              type="monotone"
              dataKey="sma_50"
              stroke="#D97706"
              strokeWidth={1.75}
              dot={false}
              connectNulls={false}
              isAnimationActive={false}
            />
            <Line
              type="monotone"
              dataKey="sma_20"
              stroke="#2563EB"
              strokeWidth={1.75}
              dot={false}
              connectNulls={false}
              isAnimationActive={false}
            />
            <Line
              type="monotone"
              dataKey="close"
              stroke="#0F172A"
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </article>
  );
}
