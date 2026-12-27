"use client";

import { useState } from "react";
import { analyzeWithAI, type AiAnalyzeResponse, type BacktestDataset } from "@/lib/api";

interface AiAnalystCardProps {
  mode: "decision" | "backtest";
  date?: string;
  dataset?: BacktestDataset;
  buttonLabel: string;
  placeholder: string;
}

export function AiAnalystCard({
  mode,
  date,
  dataset,
  buttonLabel,
  placeholder,
}: AiAnalystCardProps) {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<AiAnalyzeResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  async function handleAnalyze() {
    setLoading(true);
    setErrorMsg(null);
    try {
      const response = await analyzeWithAI({
        ticker: "AAPL",
        mode,
        date: mode === "decision" ? date : undefined,
        dataset: mode === "backtest" ? dataset : undefined,
        question: question.trim() ? question.trim() : undefined,
      });
      setResult(response);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to reach AI analyst endpoint.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <article className="bg-surface text-on-surface border border-border rounded p-xl flex flex-col gap-md">
      <header className="flex items-center justify-between gap-md">
        <h2 className="font-title text-title-sm text-on-surface">
          AI Research Analyst (Read-Only)
        </h2>
        {result ? (
          <span
            className={
            result.source === "gemini_live"
                ? "font-label text-label-sm px-sm py-xs rounded-xs bg-primary-surface text-on-primary-surface border border-primary/40"
                : "font-label text-label-sm px-sm py-xs rounded-xs bg-slate-surface text-on-slate-surface border border-border"
            }
          >
            {result.source === "gemini_live" ? "Live Gemini" : "Deterministic Fallback"}
          </span>
        ) : (
          <span className="font-label text-label-sm px-sm py-xs rounded-xs bg-surface-subtle text-ink-muted border border-border">
            Ready
          </span>
        )}
      </header>

      <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-sm">
        <input
          type="text"
          maxLength={240}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !loading) {
              void handleAnalyze();
            }
          }}
          placeholder={placeholder}
          aria-label={placeholder}
          className="flex-1 px-md py-sm rounded-sm bg-surface-subtle text-on-surface border border-border placeholder:text-ink-muted font-body text-body-sm focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary"
        />
        <button
          type="button"
          disabled={loading}
          onClick={() => void handleAnalyze()}
          className="inline-flex items-center justify-center gap-sm px-lg py-sm rounded-sm bg-primary text-on-primary border border-primary hover:bg-[#F7931A] hover:border-[#F7931A] disabled:opacity-60 font-label text-label-md font-semibold shrink-0 transition-colors"
        >
          <span>{loading ? "Analyzing..." : buttonLabel}</span>
        </button>
      </div>

      {errorMsg ? (
        <p className="font-body text-body-sm text-on-red-surface bg-red-surface border border-red rounded-sm px-md py-sm">
          {errorMsg}
        </p>
      ) : null}

      {result ? (
        <div className="flex flex-col gap-sm">
          <p className="font-body text-body-sm text-on-surface font-medium tabular-nums">
            {result.summary}
          </p>
          <ul className="flex flex-col gap-xs pl-lg list-disc text-body-sm text-slate tabular-nums">
            {result.bullets.map((bullet, idx) => (
              <li key={idx}>{bullet}</li>
            ))}
          </ul>
        </div>
      ) : (
        <p className="font-body text-body-sm text-ink-muted">
          Click <strong className="font-medium text-on-surface">{buttonLabel}</strong> to generate
          grounded commentary strictly from the verified engine output above.
        </p>
      )}

      <footer className="pt-sm border-t border-border">
        <span className="font-label text-label-sm text-ink-muted">
          {result
            ? result.disclaimer
            : "Read-only commentary grounded in deterministic engine outputs. Does not control signals or risk gates."}
        </span>
      </footer>
    </article>
  );
}
