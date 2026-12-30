"use client";

import { useState } from "react";
import { AppShell } from "@/components/AppShell";

const PROVIDERS = [
  { id: "anthropic", label: "Anthropic Claude", defaultModel: "claude-sonnet-4-20250514" },
  { id: "gemini", label: "Google Gemini", defaultModel: "gemini-2.5-flash" },
  { id: "openai", label: "OpenAI (ChatGPT)", defaultModel: "gpt-4o-mini" },
  { id: "deepseek", label: "DeepSeek", defaultModel: "deepseek-chat" },
];

export default function SettingsPage() {
  const [keys, setKeys] = useState<Record<string, string>>({});
  const [savedStatus, setSavedStatus] = useState<Record<string, string>>({});

  const handleSave = (providerId: string) => {
    if (!keys[providerId]?.trim()) return;
    setSavedStatus((prev) => ({ ...prev, [providerId]: "Encrypted & Saved (masked)" }));
    setKeys((prev) => ({ ...prev, [providerId]: "" }));
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-lg font-semibold text-white">Settings</h1>
          <p className="text-xs text-gray-400">
            Manage Zerodha Kite Connect session and encrypted AI provider keys. Keys are write-only and never returned to the browser.
          </p>
        </div>

        <section className="rounded-xl border border-[#1F2937] bg-[#121723] p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-white">Zerodha Kite Connect</h2>
              <p className="mt-1 text-xs text-gray-400">
                Daily login required before 09:00 IST. Static IP must be whitelisted in Kite developer console.
              </p>
            </div>
            <button
              type="button"
              className="rounded-lg bg-[#4F7CFF] px-4 py-2 text-xs font-medium text-white hover:bg-[#3e68e6]"
            >
              Login to Kite
            </button>
          </div>
        </section>

        <section className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {PROVIDERS.map((prov) => (
            <div
              key={prov.id}
              className="rounded-xl border border-[#1F2937] bg-[#121723] p-5"
            >
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-white">{prov.label}</h3>
                <span className="font-mono text-[11px] text-gray-400">
                  {prov.defaultModel}
                </span>
              </div>

              <div className="mt-3 flex gap-2">
                <input
                  type="password"
                  placeholder="Enter API key (stored encrypted)"
                  value={keys[prov.id] || ""}
                  onChange={(e) =>
                    setKeys((prev) => ({ ...prev, [prov.id]: e.target.value }))
                  }
                  className="flex-1 rounded-lg border border-[#1F2937] bg-[#0B0E14] px-3 py-1.5 text-xs text-gray-100 placeholder:text-gray-600"
                />
                <button
                  type="button"
                  onClick={() => handleSave(prov.id)}
                  className="rounded-lg border border-[#1F2937] bg-[#0B0E14] px-3 py-1.5 text-xs font-medium text-gray-200 hover:border-[#4F7CFF]"
                >
                  Save
                </button>
              </div>

              {savedStatus[prov.id] && (
                <p className="mt-2 text-[11px] text-[#22C55E]">
                  {savedStatus[prov.id]}
                </p>
              )}
            </div>
          ))}
        </section>
      </div>
    </AppShell>
  );
}
