import React, { useEffect, useState } from "react";
import { ArrowRight, Lock, Mail, User as UserIcon, X } from "lucide-react";
import { api } from "../api/client";
import type { AuthUser } from "../types";

interface AuthModalProps {
  open: boolean;
  initialMode?: "login" | "register";
  onClose: () => void;
  onAuthenticated: (token: string, user: AuthUser) => Promise<void> | void;
  onContinueAsGuest: () => Promise<void> | void;
}

export const AuthModal: React.FC<AuthModalProps> = ({
  open,
  initialMode = "login",
  onClose,
  onAuthenticated,
  onContinueAsGuest,
}) => {
  const [mode, setMode] = useState<"login" | "register">(initialMode);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setMode(initialMode);
      setError(null);
    }
  }, [open, initialMode]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const resp =
        mode === "register"
          ? await api.register({ name, email, password })
          : await api.login({ email, password });
      await onAuthenticated(resp.token, resp.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-md p-4 animate-fade-in"
      role="dialog"
      aria-modal="true"
      aria-labelledby="auth-modal-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className="relative w-full max-w-[430px] rounded-[14px] border border-white/[0.14] p-6 sm:p-7 shadow-[0_32px_90px_rgba(0,0,0,0.9)] space-y-5"
        style={{
          background:
            "linear-gradient(125deg, #212121 0%, #141414 45%, #0E0E0E 100%)",
        }}
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <span className="font-display text-lg font-bold tracking-tight text-[#F5F5F5]">
              VISIOBENCH<span className="text-[#A3E635]">.</span>
            </span>
            <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#656565]">
              {mode === "login" ? "SIGN IN REQUIRED" : "CREATE ACCOUNT"}
            </span>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close authentication modal"
            className="rounded-md border border-[#262626] bg-[#0B0B0B] p-1.5 text-[#A0A0A0] hover:text-[#F5F5F5] hover:border-[#3A3A3A] transition-colors cursor-pointer"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="space-y-1">
          <h2 id="auth-modal-title" className="font-display text-2xl font-bold tracking-tight text-[#F5F5F5]">
            {mode === "login" ? "Sign in to enter" : "Create your researcher account"}
          </h2>
          <p className="text-xs text-[#A0A0A0]">
            {mode === "login"
              ? "Sign in or create a new account to enter the benchmark workbench."
              : "New accounts start with a clean, isolated record workspace."}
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
              ? "Sign In & Enter Workbench"
              : "Create Account & Enter"}
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </form>

        <div className="relative flex items-center py-0.5">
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
  );
};
