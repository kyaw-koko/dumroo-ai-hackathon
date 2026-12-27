import { AlertCircle, RefreshCw } from "lucide-react";

export function LoadingPanel({ label = "Loading simulation data..." }: { label?: string }) {
  return (
    <div className="flex flex-col gap-lg" aria-busy="true" aria-label={label}>
      <div className="h-14 rounded bg-surface border border-border animate-pulse" />
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-lg">
        <div className="lg:col-span-2 h-64 rounded bg-surface border border-border animate-pulse" />
        <div className="h-64 rounded bg-surface border border-border animate-pulse" />
      </div>
    </div>
  );
}

export function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry: () => void;
}) {
  return (
    <div
      role="alert"
      className="bg-red-surface border border-red rounded p-lg flex flex-wrap items-center justify-between gap-md"
    >
      <div className="flex items-start gap-md">
        <AlertCircle className="w-5 h-5 text-red shrink-0 mt-0.5" aria-hidden="true" />
        <div className="flex flex-col gap-xs">
          <span className="font-title text-title-sm text-on-red-surface">
            Unable to load FastAPI data: {message}
          </span>
          <span className="font-mono text-mono-sm text-on-red-surface">
            Start backend server: py -m uvicorn backend.src.api:app --port 8000
          </span>
        </div>
      </div>

      <button
        type="button"
        onClick={onRetry}
        className="inline-flex items-center gap-xs px-md py-sm rounded-sm bg-surface-subtle text-on-surface border border-border hover:bg-[#222831] font-label text-label-md"
      >
        <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
        <span>Retry</span>
      </button>
    </div>
  );
}

export function EmptyBox({ message }: { message: string }) {
  return (
    <div className="bg-canvas border border-border rounded p-xl text-center font-body text-body-sm text-ink-muted">
      {message}
    </div>
  );
}
