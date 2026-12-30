"use client";

import { useState } from "react";
import { AppShell } from "@/components/AppShell";

const TABS = ["Open", "Orders", "History", "GTT"] as const;

export default function PositionsPage() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Open");

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-lg font-semibold text-white">Positions & Orders</h1>
            <p className="text-xs text-gray-400">
              Live paper/broker positions, order lifecycle, and historical fills.
            </p>
          </div>
          <button
            type="button"
            className="rounded-lg border border-[#EF4444]/40 bg-[#EF4444]/15 px-3 py-1.5 text-xs font-medium text-[#EF4444] hover:bg-[#EF4444]/25"
          >
            Exit All Positions
          </button>
        </div>

        <div className="flex gap-2 border-b border-[#1F2937] pb-2">
          {TABS.map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                tab === t
                  ? "bg-[#4F7CFF]/15 text-[#4F7CFF]"
                  : "text-gray-400 hover:text-gray-200"
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        <div className="rounded-xl border border-[#1F2937] bg-[#121723] p-8 text-center">
          <p className="text-sm font-medium text-gray-300">No {tab.toLowerCase()} records</p>
          <p className="mt-1 text-xs text-gray-500">
            Paper trades will appear here once proposals pass the Rules Engine and execute.
          </p>
        </div>
      </div>
    </AppShell>
  );
}
