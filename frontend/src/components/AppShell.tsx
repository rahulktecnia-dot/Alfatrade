"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { formatISTTime } from "@/lib/formatters";
import { useLiveFeed } from "@/lib/ws";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard" },
  { href: "/agents", label: "Agent Team" },
  { href: "/proposals", label: "Proposals" },
  { href: "/positions", label: "Positions" },
  { href: "/charts", label: "Charts" },
  { href: "/risk", label: "Risk & Discipline" },
  { href: "/journal", label: "Journal" },
  { href: "/settings", label: "Settings" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { ticks, wsConnected, systemState } = useLiveFeed();
  const [istTime, setIstTime] = useState<string>("--:--:--");
  const [killModalOpen, setKillModalOpen] = useState(false);
  const [killStatus, setKillStatus] = useState<string | null>(null);

  const handleConfirmKill = async () => {
    try {
      await apiFetch("/api/system/kill", {
        method: "POST",
        body: JSON.stringify({ reason: "Manual Kill Switch from UI", flatten_positions: false }),
      });
      setKillStatus("System KILLED & pending orders cancelled.");
    } catch {
      setKillStatus("Kill Switch request failed (login required or API offline).");
    } finally {
      setKillModalOpen(false);
    }
  };

  useEffect(() => {
    setIstTime(formatISTTime());
    const id = setInterval(() => setIstTime(formatISTTime()), 1000);
    return () => clearInterval(id);
  }, []);

  const nifty = ticks["NSE:NIFTY 50"];
  const banknifty = ticks["NSE:NIFTY BANK"];

  return (
    <div className="flex min-h-screen bg-[#0B0E14] text-gray-100">
      {/* Left Sidebar */}
      <aside className="hidden w-56 shrink-0 flex-col border-r border-[#1F2937] bg-[#121723] md:flex">
        <div className="flex items-center gap-2.5 border-b border-[#1F2937] px-5 py-4">
          <span className="h-2.5 w-2.5 rounded-full bg-[#4F7CFF]" />
          <span className="text-base font-semibold tracking-tight text-white">
            AlphaDesk AI
          </span>
        </div>
        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`block rounded-lg px-3 py-2 text-sm transition-colors ${
                  active
                    ? "bg-[#4F7CFF]/15 font-medium text-[#4F7CFF]"
                    : "text-gray-400 hover:bg-[#1F2937]/60 hover:text-gray-100"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
        <div className="border-t border-[#1F2937] p-4 text-[11px] text-gray-500">
          AI suggestions are not investment advice. Trade at your own risk.
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col">
        {/* Topbar */}
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-[#1F2937] bg-[#121723] px-5 py-3">
          <div className="flex flex-wrap items-center gap-4">
            <span className="font-mono text-xs text-gray-400">IST {istTime}</span>

            {/* Live Index Tickers */}
            <div className="flex items-center gap-3 font-mono text-xs">
              <div className="rounded-md border border-[#1F2937] bg-[#0B0E14] px-2.5 py-1">
                <span className="text-gray-400">NIFTY 50 </span>
                <span className="text-white">
                  {nifty ? nifty.last_price.toFixed(2) : "—"}
                </span>
                {nifty && (
                  <span
                    className={`ml-1.5 ${
                      nifty.change_pct >= 0 ? "text-[#22C55E]" : "text-[#EF4444]"
                    }`}
                  >
                    {nifty.change_pct >= 0 ? "▲ +" : "▼ "}
                    {nifty.change_pct.toFixed(2)}%
                  </span>
                )}
              </div>

              <div className="rounded-md border border-[#1F2937] bg-[#0B0E14] px-2.5 py-1">
                <span className="text-gray-400">BANKNIFTY </span>
                <span className="text-white">
                  {banknifty ? banknifty.last_price.toFixed(2) : "—"}
                </span>
                {banknifty && (
                  <span
                    className={`ml-1.5 ${
                      banknifty.change_pct >= 0 ? "text-[#22C55E]" : "text-[#EF4444]"
                    }`}
                  >
                    {banknifty.change_pct >= 0 ? "▲ +" : "▼ "}
                    {banknifty.change_pct.toFixed(2)}%
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {/* 3-way Mode Indicator */}
            <div className="flex rounded-lg border border-[#1F2937] bg-[#0B0E14] p-0.5 text-xs">
              <span className="rounded-md bg-[#4F7CFF]/20 px-2.5 py-1 font-medium text-[#4F7CFF]">
                Paper
              </span>
              <span className="px-2.5 py-1 text-gray-500">Approval</span>
              <span className="px-2.5 py-1 text-gray-600" title="Disabled until Zerodha confirmation">
                Auto
              </span>
            </div>

            {/* WS / Kite Status Chip */}
            <span className="flex items-center gap-1.5 rounded-md border border-[#1F2937] bg-[#0B0E14] px-2.5 py-1 text-xs text-gray-300">
              <span
                className={`h-2 w-2 rounded-full ${
                  wsConnected ? "bg-[#22C55E]" : "bg-[#F59E0B]"
                }`}
              />
              {wsConnected ? "Feed Live" : "Feed Offline"}
            </span>

            {/* Kill Switch */}
            <button
              type="button"
              onClick={() => setKillModalOpen(true)}
              className="rounded-lg bg-[#EF4444]/20 px-3 py-1.5 text-xs font-semibold text-[#EF4444] ring-1 ring-[#EF4444]/40 hover:bg-[#EF4444]/30"
              title="Emergency Kill Switch"
            >
              KILL SWITCH
            </button>
          </div>
        </header>

        {killStatus && (
          <div className="border-b border-[#EF4444]/40 bg-[#EF4444]/15 px-5 py-2 text-xs text-[#EF4444]">
            {killStatus}
          </div>
        )}

        {/* System Lock / Token Expiry Banner */}
        {systemState.status !== "OK" && (
          <div className="border-b border-[#EF4444]/40 bg-[#EF4444]/15 px-5 py-2.5 text-xs font-medium text-[#EF4444]">
            System {systemState.status}:{" "}
            {systemState.reason || "Kite session expired — login again"}
          </div>
        )}

        <main className="flex-1 p-6">{children}</main>
      </div>

      {killModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-sm rounded-xl border border-[#EF4444]/40 bg-[#121723] p-5">
            <h3 className="text-sm font-semibold text-[#EF4444]">Confirm Emergency Kill Switch</h3>
            <p className="mt-2 text-xs text-gray-300">
              This will immediately stop all agents, expire pending proposals, cancel open orders, and lock trading until unlocked with your TOTP PIN.
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setKillModalOpen(false)}
                className="rounded-lg border border-[#1F2937] px-3 py-1.5 text-xs text-gray-300"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirmKill}
                className="rounded-lg bg-[#EF4444] px-3 py-1.5 text-xs font-semibold text-white"
              >
                Confirm Kill
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
