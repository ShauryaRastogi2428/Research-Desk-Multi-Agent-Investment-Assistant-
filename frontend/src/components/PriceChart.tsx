"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { PriceBar } from "@/types/research";

interface PriceChartProps {
  bars: PriceBar[];
  currency: string | null;
}

export function PriceChart({ bars, currency }: PriceChartProps) {
  if (!bars.length) {
    return (
      <div className="rd-inset flex h-64 items-center justify-center text-xs text-slate-400">
        No price history available for charting.
      </div>
    );
  }

  // Sample dot markers so the line stays crisp with clean glowing white nodes
  const step = Math.max(1, Math.floor(bars.length / 10));
  const data = bars.map((bar, idx) => ({
    date: bar.date.slice(0, 10),
    close: Number(bar.close.toFixed(2)),
    showDot: idx % step === 0 || idx === bars.length - 1,
  }));

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 14, right: 16, left: 0, bottom: 4 }}>
          <defs>
            <linearGradient id="priceFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#67e8f9" stopOpacity={0.28} />
              <stop offset="85%" stopColor="#38bdf8" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid
            strokeDasharray="3 3"
            vertical={false}
            stroke="rgba(148, 163, 184, 0.08)"
          />
          <XAxis
            dataKey="date"
            axisLine={false}
            tickLine={false}
            tick={{ fill: "#64748b", fontSize: 11 }}
            minTickGap={32}
          />
          <YAxis
            domain={["auto", "auto"]}
            axisLine={false}
            tickLine={false}
            tick={{ fill: "#64748b", fontSize: 11 }}
            width={58}
          />
          <Tooltip
            cursor={{ stroke: "rgba(103, 232, 249, 0.3)", strokeWidth: 1 }}
            contentStyle={{
              backgroundColor: "#14182b",
              borderColor: "rgba(56, 189, 248, 0.55)",
              borderRadius: "10px",
              boxShadow: "0 10px 25px -5px rgba(0, 0, 0, 0.7)",
              fontSize: "12px",
              color: "#f8fafc",
              padding: "8px 12px",
            }}
            formatter={(value) => [
              `${Number(value ?? 0).toLocaleString()} ${currency ?? ""}`.trim(),
              "Close",
            ]}
          />
          <Area
            type="monotone"
            dataKey="close"
            stroke="#7dd3fc"
            strokeWidth={2.5}
            fill="url(#priceFill)"
            dot={(props) => {
              const { cx, cy, payload, index } = props;
              if (!payload?.showDot || cx === undefined || cy === undefined) {
                return <g key={`empty-${index}`} />;
              }
              return (
                <circle
                  key={`dot-${index}`}
                  cx={cx}
                  cy={cy}
                  r={3.5}
                  fill="#ffffff"
                  stroke="#38bdf8"
                  strokeWidth={2}
                />
              );
            }}
            activeDot={{
              r: 5,
              fill: "#ffffff",
              stroke: "#67e8f9",
              strokeWidth: 2.5,
            }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
