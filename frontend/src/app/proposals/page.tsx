"use client";

import { AppShell } from "@/components/AppShell";

export default function ProposalsPage() {
  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-lg font-semibold text-white">Trade Proposals</h1>
            <p className="text-xs text-gray-400">
              Only proposals with a deterministic Rules Engine PASS can be approved or executed.
            </p>
          </div>
          <span className="rounded-md bg-[#4F7CFF]/15 px-3 py-1 font-mono text-xs text-[#4F7CFF]">
            PAPER MODE
          </span>
        </div>

        <div className="rounded-xl border border-[#1F2937] bg-[#121723] p-8 text-center">
          <p className="text-sm font-medium text-gray-300">No pending proposals</p>
          <p className="mt-1 text-xs text-gray-500">
            Trigger an analysis run from Agent Team or wait for the scheduled scan window (09:25–11:30 / 13:30–15:00 IST).
          </p>
        </div>
      </div>
    </AppShell>
  );
}
