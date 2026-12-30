"use client";

import { AppShell } from "@/components/AppShell";

export default function JournalPage() {
  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-lg font-semibold text-white">Trading Journal</h1>
          <p className="text-xs text-gray-400">
            Post-trade AI post-mortems, plan adherence scores, and behavioural notes.
          </p>
        </div>

        <div className="rounded-xl border border-[#1F2937] bg-[#121723] p-8 text-center">
          <p className="text-sm font-medium text-gray-300">No closed trades logged yet</p>
          <p className="mt-1 text-xs text-gray-500">
            Every closed paper or live trade automatically generates a structured post-mortem entry.
          </p>
        </div>
      </div>
    </AppShell>
  );
}
