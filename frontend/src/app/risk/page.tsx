"use client";

import { AppShell } from "@/components/AppShell";

const SAMPLE_RULES = [
  { id: "R1", label: "Max Risk Per Trade", value: "1.0%" },
  { id: "R2", label: "Daily Max Loss (Locks Day)", value: "2.0%" },
  { id: "R3", label: "Weekly Max Loss (Locks Week)", value: "5.0%" },
  { id: "R4", label: "Max Open Positions", value: "3" },
  { id: "R5", label: "Max Trades Per Day", value: "4" },
  { id: "R7", label: "Minimum Risk : Reward", value: "1.5" },
  { id: "P1", label: "Cooldown After Loss", value: "30 min" },
  { id: "P2", label: "Max Consecutive Losses", value: "2" },
];

export default function RiskPage() {
  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-lg font-semibold text-white">Risk & Discipline</h1>
            <p className="text-xs text-gray-400">
              Deterministic rules enforced in code. Tightening applies immediately; loosening takes effect after 24 hours.
            </p>
          </div>
          <div className="rounded-lg border border-[#F59E0B]/30 bg-[#F59E0B]/10 px-3 py-1.5 text-xs text-[#F59E0B]">
            24h Loosening Delay Active
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
          {SAMPLE_RULES.map((rule) => (
            <div
              key={rule.id}
              className="rounded-xl border border-[#1F2937] bg-[#121723] p-4"
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs text-[#4F7CFF]">{rule.id}</span>
                <span className="font-mono text-sm font-semibold text-white">
                  {rule.value}
                </span>
              </div>
              <p className="mt-2 text-xs text-gray-400">{rule.label}</p>
            </div>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
