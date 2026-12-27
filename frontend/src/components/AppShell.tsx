"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { BarChart3, BookOpen, CandlestickChart, LineChart } from "lucide-react";
import { getHealth } from "@/lib/api";

interface AppShellProps {
  title: string;
  subtitleMono?: string;
  children: React.ReactNode;
}

const NAV_ITEMS = [
  { href: "/", label: "Decision Dashboard", Icon: BarChart3 },
  { href: "/backtest", label: "Backtest Results", Icon: LineChart },
  { href: "/strategy", label: "Strategy & Methodology", Icon: BookOpen },
];

export function AppShell({ title, subtitleMono, children }: AppShellProps) {
  const pathname = usePathname();
  const [apiStatus, setApiStatus] = useState<"checking" | "online" | "offline">("checking");

  useEffect(() => {
    let active = true;
    getHealth()
      .then((res) => {
        if (active) setApiStatus(res.status === "ok" ? "online" : "offline");
      })
      .catch(() => {
        if (active) setApiStatus("offline");
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-canvas">
      <aside className="w-full md:w-60 shrink-0 bg-sidebar border-b md:border-b-0 md:border-r border-sidebar-border flex flex-col justify-between">
        <div>
          <div className="h-14 px-lg flex items-center gap-sm border-b border-sidebar-border">
            <div className="w-6 h-6 rounded-xs bg-primary flex items-center justify-center shrink-0">
              <CandlestickChart className="w-4 h-4 text-on-primary" aria-hidden="true" />
            </div>
            <span className="font-title text-title-sm text-on-sidebar tracking-tight">
              Trading Decision Lab
            </span>
          </div>

          <nav aria-label="Primary Navigation" className="p-md flex md:flex-col gap-xs overflow-x-auto">
            {NAV_ITEMS.map(({ href, label, Icon }) => {
              const isActive = pathname === href;
              return (
                <Link
                  key={href}
                  href={href}
                  aria-current={isActive ? "page" : undefined}
                  className={
                    isActive
                      ? "flex items-center gap-md px-md py-sm rounded-sm bg-sidebar-active text-on-sidebar border border-sidebar-border transition-colors whitespace-nowrap"
                      : "flex items-center gap-md px-md py-sm rounded-sm text-sidebar-muted hover:text-on-sidebar hover:bg-sidebar-active transition-colors whitespace-nowrap"
                  }
                >
                  <Icon
                    className={`w-4 h-4 shrink-0 ${isActive ? "text-primary" : ""}`}
                    aria-hidden="true"
                  />
                  <span className="font-label text-label-md">{label}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="hidden md:flex p-lg border-t border-sidebar-border flex-col gap-sm">
          <div className="flex items-center justify-between">
            <span className="font-label text-label-sm text-sidebar-muted">Historical Simulation</span>
          </div>
          <div className="flex items-center gap-sm">
            <span
              role="status"
              aria-label={apiStatus === "online" ? "API Connected" : "API Status"}
              className={`inline-block w-2 h-2 rounded-full shrink-0 ${
                apiStatus === "online"
                  ? "bg-emerald"
                  : apiStatus === "checking"
                    ? "bg-amber"
                    : "bg-red"
              }`}
            />
            <span className="font-label text-label-sm text-on-sidebar">
              {apiStatus === "online"
                ? "API Connected"
                : apiStatus === "checking"
                  ? "Checking API..."
                  : "API Offline"}
            </span>
          </div>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col bg-canvas">
        <header className="min-h-14 px-lg md:px-2xl py-sm bg-surface border-b border-border flex flex-wrap items-center justify-between gap-md shrink-0">
          <div className="flex flex-wrap items-center gap-md">
            <h1 className="font-headline text-headline-lg text-on-surface">{title}</h1>
            <span className="inline-flex items-center px-sm py-xs rounded-xs bg-surface-subtle text-on-surface-subtle border border-border font-label text-label-md">
              AAPL — US Stocks
            </span>
            {subtitleMono ? (
              <span className="font-mono text-mono-sm text-slate tabular-nums">{subtitleMono}</span>
            ) : null}
          </div>

          <div className="flex items-center gap-sm">
            <span className="inline-flex items-center px-md py-xs rounded-full bg-surface-subtle text-slate border border-border font-label text-label-sm">
              Simulation Mode
            </span>
            <span className="hidden sm:inline-flex items-center px-md py-xs rounded-full bg-surface-subtle text-slate border border-border font-label text-label-sm">
              Historical Daily Data
            </span>
          </div>
        </header>

        <main className="flex-1 p-lg md:p-2xl flex flex-col gap-xl max-w-screen-2xl w-full">
          {children}
        </main>
      </div>
    </div>
  );
}
