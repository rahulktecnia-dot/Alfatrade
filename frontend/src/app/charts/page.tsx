"use client";

import { AppShell } from "@/components/AppShell";

export default function ChartsPage() {
  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-lg font-semibold text-white">Charts & AI Annotations</h1>
            <p className="text-xs text-gray-400">
              Multi-timeframe candlestick view with EMA, VWAP, Supertrend, and AI entry/SL/target levels.
            </p>
          </div>
          <div className="flex gap-2 font-mono text-xs">
            {["5m", "15m", "1h", "1d"].map((tf) => (
              <span
                key={tf}
                className="rounded-md border border-[#1F2937] bg-[#121723] px-2.5 py-1 text-gray-300"
              >
                {tf}
              </span>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
          <div className="flex h-80 items-center justify-center rounded-xl border border-[#1F2937] bg-[#121723] lg:col-span-3">
            <p className="text-xs text-gray-500">
              TradingView Lightweight Charts canvas — connect Kite historical candles to render live bars.
            </p>
          </div>
          <div className="rounded-xl border border-[#1F2937] bg-[#121723] p-4">
            <h2 className="text-sm font-semibold text-white">AI Chart Read</h2>
            <p className="mt-2 text-xs text-gray-400">
              Support, resistance, invalidation levels, and ATR context from the Technical Agent appear here after analysis.
            </p>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
