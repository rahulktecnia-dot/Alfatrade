import { AppShell } from "@/components/AppShell";

export default function DashboardPage() {
  return (
    <AppShell>
      <div className="space-y-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {[
            { label: "Day P&L (Paper)", value: "₹0.00" },
            { label: "Win / Loss", value: "0 / 0" },
            { label: "Margin Used", value: "0.0%" },
            { label: "Open Positions", value: "0 / 3" },
            { label: "Discipline Score", value: "100 / 100" },
          ].map((kpi) => (
            <div
              key={kpi.label}
              className="rounded-xl border border-[#1F2937] bg-[#121723] p-4"
            >
              <p className="text-xs text-gray-400">{kpi.label}</p>
              <p className="mt-2 font-mono text-lg font-semibold text-white">
                {kpi.value}
              </p>
            </div>
          ))}
        </div>

        <div className="rounded-xl border border-[#1F2937] bg-[#121723] p-5">
          <h2 className="text-sm font-semibold text-white">
            Phase 1 · Kite Connection & Market Data Shell
          </h2>
          <p className="mt-1.5 text-xs text-gray-400">
            Live NIFTY 50 and BANKNIFTY ticks stream into the topbar via{" "}
            <code className="font-mono text-gray-300">/ws/live</code>. Connect
            your Kite session in Settings when credentials are configured.
          </p>
        </div>
      </div>
    </AppShell>
  );
}
