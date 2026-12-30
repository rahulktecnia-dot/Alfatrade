"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { apiFetch, setAuthToken } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [password, setPassword] = useState("");
  const [totp, setTotp] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiFetch<{ access_token: string }>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ password, totp_code: totp }),
      });
      setAuthToken(res.access_token);
      router.push("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#0B0E14] p-4">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-sm space-y-4 rounded-xl border border-[#1F2937] bg-[#121723] p-6"
      >
        <div className="flex items-center gap-2">
          <span className="h-2.5 w-2.5 rounded-full bg-[#4F7CFF]" />
          <h1 className="text-base font-semibold text-white">AlphaDesk AI Login</h1>
        </div>
        <p className="text-xs text-gray-400">
          Single-owner access protected by password + TOTP.
        </p>

        <label className="block text-xs text-gray-300">
          Password
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="mt-1 w-full rounded-lg border border-[#1F2937] bg-[#0B0E14] px-3 py-2 text-xs text-white"
          />
        </label>

        <label className="block text-xs text-gray-300">
          TOTP Code
          <input
            type="text"
            inputMode="numeric"
            required
            minLength={6}
            maxLength={6}
            value={totp}
            onChange={(e) => setTotp(e.target.value)}
            placeholder="6-digit authenticator code"
            className="mt-1 w-full rounded-lg border border-[#1F2937] bg-[#0B0E14] px-3 py-2 font-mono text-xs text-white"
          />
        </label>

        {error && (
          <p className="rounded-md bg-[#EF4444]/15 px-3 py-2 text-xs text-[#EF4444]">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-lg bg-[#4F7CFF] py-2 text-xs font-semibold text-white hover:bg-[#3e68e6] disabled:opacity-50"
        >
          {loading ? "Signing in..." : "Sign In"}
        </button>
      </form>
    </main>
  );
}
