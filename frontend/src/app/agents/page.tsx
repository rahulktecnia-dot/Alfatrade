"use client";

import { useState } from "react";
import { AppShell } from "@/components/AppShell";

interface AgentCardItem {
  name: string;
  role: string;
  provider: string;
  model: string;
  enabled: boolean;
  status: string;
}

const INITIAL_AGENTS: AgentCardItem[] = [
  { name: "market_analyst", role: "Market Analyst", provider: "gemini", model: "gemini-2.5-flash", enabled: true, status: "Idle" },
  { name: "technical", role: "Technical / Chart", provider: "openai", model: "gpt-4o-mini", enabled: true, status: "Idle" },
  { name: "derivatives", role: "Options & Futures", provider: "deepseek", model: "deepseek-chat", enabled: true, status: "Idle" },
  { name: "strategy", role: "Strategy Lead", provider: "anthropic", model: "claude-sonnet-4-20250514", enabled: true, status: "Idle" },
  { name: "risk_advisor", role: "Risk Advisor", provider: "anthropic", model: "claude-sonnet-4-20250514", enabled: true, status: "Idle" },
  { name: "execution_advisor", role: "Execution Advisor", provider: "openai", model: "gpt-4o-mini", enabled: true, status: "Phase 3" },
  { name: "psychology", role: "Psychology & Discipline", provider: "gemini", model: "gemini-2.5-flash", enabled: true, status: "Phase 3" },
  { name: "journal", role: "Journal / Review", provider: "gemini", model: "gemini-2.5-flash", enabled: true, status: "Phase 3" },
];

export default function AgentsPage() {
  const [agents, setAgents] = useState<AgentCardItem[]>(INITIAL_AGENTS);

  const toggleAgent = (name: string) => {
    setAgents((prev) =>
      prev.map((a) => (a.name === name ? { ...a, enabled: !a.enabled } : a))
    );
  };

  const updateProvider = (name: string, provider: string) => {
    setAgents((prev) =>
      prev.map((a) => (a.name === name ? { ...a, provider } : a))
    );
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-lg font-semibold text-white">Agent Team</h1>
            <p className="text-xs text-gray-400">
              Configure provider/model per agent. Agents advise only; deterministic Rules Engine gates all orders.
            </p>
          </div>
          <button
            type="button"
            className="rounded-lg bg-[#4F7CFF] px-4 py-2 text-xs font-medium text-white hover:bg-[#3e68e6]"
          >
            Analyse Now (Phase 2)
          </button>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
          {agents.map((agent) => (
            <div
              key={agent.name}
              className="rounded-xl border border-[#1F2937] bg-[#121723] p-4"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-white">{agent.role}</h2>
                <button
                  type="button"
                  onClick={() => toggleAgent(agent.name)}
                  className={`rounded-md px-2 py-0.5 text-[11px] font-medium ${
                    agent.enabled
                      ? "bg-[#22C55E]/15 text-[#22C55E]"
                      : "bg-gray-700/40 text-gray-400"
                  }`}
                >
                  {agent.enabled ? "Enabled" : "Disabled"}
                </button>
              </div>
              <p className="mt-1 font-mono text-[11px] text-gray-500">{agent.name}</p>

              <div className="mt-4 space-y-2">
                <label className="block text-[11px] text-gray-400">
                  Provider
                  <select
                    value={agent.provider}
                    onChange={(e) => updateProvider(agent.name, e.target.value)}
                    className="mt-1 w-full rounded-lg border border-[#1F2937] bg-[#0B0E14] px-2.5 py-1.5 text-xs text-gray-200"
                  >
                    <option value="anthropic">Anthropic (Claude)</option>
                    <option value="gemini">Google Gemini</option>
                    <option value="openai">OpenAI (ChatGPT)</option>
                    <option value="deepseek">DeepSeek</option>
                  </select>
                </label>
                <div className="flex items-center justify-between text-[11px] text-gray-400">
                  <span>Model</span>
                  <span className="font-mono text-gray-300">{agent.model}</span>
                </div>
                <div className="flex items-center justify-between text-[11px] text-gray-400">
                  <span>Status</span>
                  <span className="font-mono text-gray-300">{agent.status}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
