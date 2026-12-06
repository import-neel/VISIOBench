import React, { useState } from "react";
import { ArrowLeft, ArrowRight, Lock, Mail, User as UserIcon } from "lucide-react";
import { api } from "../api/client";
import type { AuthUser } from "../types";

interface LoginPageProps {
  onAuthenticated: (token: string, user: AuthUser) => void;
  onContinueAsGuest: () => void;
  onBackToCover: () => void;
}

export const LoginPage: React.FC<LoginPageProps> = ({
  onAuthenticated,
  onContinueAsGuest,
  onBackToCover,
}) => {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const resp =
        mode === "register"
          ? await api.register({ name, email, password })
          : await api.login({ email, password });
      onAuthenticated(resp.token, resp.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative min-h-screen w-full bg-[#050505] p-3 sm:p-5 flex flex-col justify-between overflow-hidden">
      <div className="relative flex-1 rounded-2xl border border-[#161616] bg-[#070707] flex flex-col items-center justify-between px-4 py-6 sm:py-8 overflow-hidden">
        {/* Top nav */}
        <div className="relative z-20 w-full max-w-6xl flex items-center justify-between text-[11px] uppercase tracking-[0.18em] text-[#656565]">
          <button
            onClick={onBackToCover}
            className="inline-flex items-center gap-1.5 hover:text-[#F5F5F5] transition-colors cursor-pointer font-mono-tech"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            VISIOBENCH // COVER
          </button>
          <span className="font-mono-tech">RESEARCHER ACCESS</span>
        </div>

        {/* Subtle giant watermark matching cover */}
        <div
          aria-hidden="true"
          className="pointer-events-none select-none absolute inset-0 flex items-center justify-center overflow-hidden z-0"
        >
          <span className="font-display font-bold uppercase tracking-[-0.045em] text-[14.2vw] leading-none text-white/[0.04] whitespace-nowrap">
            VISIOBENCH
          </span>
        </div>

        {/* Centered editorial auth card */}
        <div className="relative z-10 w-full max-w-[430px] my-6 animate-fade-in">
          <div
            className="rounded-[14px] border border-white/[0.11] p-6 sm:p-8 shadow-[0_32px_90px_rgba(0,0,0,0.85)] space-y-6"
            style={{
              background:
                "linear-gradient(125deg, #212121 0%, #141414 45%, #0F0F0F 100%)",
            }}
          >
            <div className="flex items-center justify-between">
              <span className="font-display text-lg font-bold tracking-tight text-[#F5F5F5]">
                VISIOBENCH<span className="text-[#A3E635]">.</span>
              </span>
              <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#656565]">
                {mode === "login" ? "SIGN IN" : "NEW ACCOUNT"}
              </span>
            </div>

            <div className="space-y-1">
              <h1 className="font-display text-2xl font-bold tracking-tight text-[#F5F5F5]">
                {mode === "login" ? "Access Benchmark" : "Create Researcher Account"}
              </h1>
              <p className="text-xs text-[#A0A0A0]">
                {mode === "login"
                  ? "Sign in to manage synthetic chart suites and live model evaluations."
                  : "Register locally to save your researcher session."}
              </p>
            </div>

            {/* Mode Switcher */}
            <div className="grid grid-cols-2 rounded-lg border border-[#242424] bg-[#0B0B0B] p-1">
              <button
                type="button"
                onClick={() => {
                  setMode("login");
                  setError(null);
                }}
                className={`rounded-md py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                  mode === "login"
                    ? "bg-[#1B1B1B] text-[#F5F5F5]"
                    : "text-[#656565] hover:text-[#A0A0A0]"
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode("register");
                  setError(null);
                }}
                className={`rounded-md py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                  mode === "register"
                    ? "bg-[#1B1B1B] text-[#F5F5F5]"
                    : "text-[#656565] hover:text-[#A0A0A0]"
                }`}
              >
                Create Account
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === "register" && (
                <div className="space-y-1.5">
                  <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
                    Full Name
                  </label>
                  <div className="relative">
                    <UserIcon className="w-3.5 h-3.5 text-[#656565] absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      required
                      minLength={2}
                      placeholder="Ada Lovelace"
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] pl-9 pr-3 py-2 text-xs text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
                    />
                  </div>
                </div>
              )}

              <div className="space-y-1.5">
                <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
                  Email Address
                </label>
                <div className="relative">
                  <Mail className="w-3.5 h-3.5 text-[#656565] absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="email"
                    required
                    placeholder="researcher@visiobench.ai"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] pl-9 pr-3 py-2 text-xs text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <label className="block font-mono-tech text-[10px] uppercase tracking-[0.15em] text-[#A0A0A0]">
                  Password
                </label>
                <div className="relative">
                  <Lock className="w-3.5 h-3.5 text-[#656565] absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="password"
                    required
                    minLength={mode === "register" ? 6 : 1}
                    placeholder={mode === "register" ? "Min 6 characters" : "Enter password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="w-full rounded-md border border-[#262626] bg-[#0B0B0B] pl-9 pr-3 py-2 text-xs text-[#F5F5F5] focus:border-[#A3E635] focus:outline-none"
                  />
                </div>
              </div>

              {error && (
                <div className="rounded-md border border-red-500/30 bg-red-500/10 p-2.5 text-xs text-red-300">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full inline-flex items-center justify-center gap-2 rounded-md bg-[#F5F5F5] px-4 py-2.5 text-xs font-semibold text-[#050505] hover:bg-[#A3E635] disabled:opacity-50 transition-colors cursor-pointer"
              >
                {loading
                  ? mode === "login"
                    ? "Signing in..."
                    : "Creating account..."
                  : mode === "login"
                  ? "Sign In to Workbench"
                  : "Create Account & Enter"}
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </form>

            <div className="relative flex items-center py-1">
              <div className="flex-grow border-t border-[#222222]" />
              <span className="mx-3 font-mono-tech text-[10px] uppercase tracking-widest text-[#656565]">
                OR
              </span>
              <div className="flex-grow border-t border-[#222222]" />
            </div>

            <button
              type="button"
              onClick={onContinueAsGuest}
              className="w-full rounded-md border border-[#2A2A2A] bg-[#0B0B0B] px-4 py-2 text-xs font-medium text-[#D4D4D4] hover:border-[#404040] hover:text-[#F5F5F5] transition-colors cursor-pointer"
            >
              Continue as Guest Researcher (Demo / Judge Access)
            </button>
          </div>
        </div>

        <div className="relative z-20 font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#656565]">
          PBKDF2-SHA256 · HMAC SESSION AUTH · LOCAL SQLITE STORE
        </div>
      </div>
    </div>
  );
};
