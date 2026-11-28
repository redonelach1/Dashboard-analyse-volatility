"use client";

import * as React from "react";
import { useTheme } from "next-themes";
import {
  Activity,
  Moon,
  Search,
  Sun,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  BENCHMARK_LABELS,
  PERIOD_LABELS,
  formatDateShort,
  getDataStatusMeta,
} from "@/lib/format";
import { cn } from "@/lib/utils";
import type {
  BenchmarkParam,
  DataStatus,
  PeriodParam,
  SourceParam,
  TickerInfo,
  WindowParam,
} from "@/types/volatility";

const FALLBACK_EQUITIES: TickerInfo[] = [
  {
    symbol: "S92.DE",
    eodhd_symbol: "S92.XETRA",
    name: "SMA Solar Technology",
    sector: "Renewable Energy",
    currency: "EUR",
    kind: "equity",
    is_default: true,
  },
  {
    symbol: "ENR.DE",
    eodhd_symbol: "ENR.XETRA",
    name: "Siemens Energy",
    sector: "Energy Technology",
    currency: "EUR",
    kind: "equity",
    is_default: true,
  },
  {
    symbol: "SU.PA",
    eodhd_symbol: "SU.PA",
    name: "Schneider Electric",
    sector: "Industrials",
    currency: "EUR",
    kind: "equity",
    is_default: false,
  },
  {
    symbol: "SAP.DE",
    eodhd_symbol: "SAP.XETRA",
    name: "SAP SE",
    sector: "Technology",
    currency: "EUR",
    kind: "equity",
    is_default: false,
  },
  {
    symbol: "TTE.PA",
    eodhd_symbol: "TTE.PA",
    name: "TotalEnergies",
    sector: "Energy",
    currency: "EUR",
    kind: "equity",
    is_default: false,
  },
];

const QUICK_PICKS = [
  { symbol: "S92.DE", label: "SMA Solar" },
  { symbol: "ENR.DE", label: "Siemens Energy" },
];

const PERIOD_OPTIONS: PeriodParam[] = ["6m", "1y", "3y", "5y"];
const WINDOW_OPTIONS: WindowParam[] = [20, 60, 252];
const BENCHMARK_OPTIONS: BenchmarkParam[] = ["^STOXX50E", "^GDAXI", "none"];
const TICKER_REGEX = /^[A-Z0-9^._-]{1,20}$/;

interface ControlBarProps {
  symbol: string;
  period: PeriodParam;
  effectivePeriod?: PeriodParam;
  windowSize: WindowParam;
  benchmark: BenchmarkParam;
  source: SourceParam;
  equities: TickerInfo[];
  dataStatus?: DataStatus;
  asOfDate?: string;
  onSymbolChange: (symbol: string) => void;
  onPeriodChange: (period: PeriodParam) => void;
  onWindowChange: (window: WindowParam) => void;
  onBenchmarkChange: (benchmark: BenchmarkParam) => void;
  onSourceChange: (source: SourceParam) => void;
}

export function ControlBar({
  symbol,
  period,
  effectivePeriod,
  windowSize,
  benchmark,
  source,
  equities,
  dataStatus,
  asOfDate,
  onSymbolChange,
  onPeriodChange,
  onWindowChange,
  onBenchmarkChange,
  onSourceChange,
}: ControlBarProps) {
  const { theme, resolvedTheme, setTheme } = useTheme();
  const [mounted, setMounted] = React.useState(false);
  const [customTicker, setCustomTicker] = React.useState("");
  const [tickerError, setTickerError] = React.useState<string | null>(null);

  React.useEffect(() => {
    setMounted(true);
  }, []);

  const equityOptions = equities.length > 0 ? equities : FALLBACK_EQUITIES;
  const selectValue = equityOptions.some((t) => t.symbol === symbol)
    ? symbol
    : "__custom__";

  function handleCustomSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const cleaned = customTicker.trim().toUpperCase();
    if (!cleaned) {
      setTickerError("Veuillez saisir un symbole boursier.");
      return;
    }
    if (cleaned.includes("..") || !TICKER_REGEX.test(cleaned)) {
      setTickerError(
        "Symbole invalide (ex. S92.DE, MC.PA, ^STOXX50E)."
      );
      return;
    }
    setTickerError(null);
    onSymbolChange(cleaned);
  }

  const statusMeta = dataStatus ? getDataStatusMeta(dataStatus) : null;
  const isDark = mounted ? (resolvedTheme ?? theme) === "dark" : true;

  return (
    <header className="sticky top-0 z-40 border-b border-border/80 bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/85">
      <div className="h-0.5 w-full bg-gradient-to-r from-sky-500 via-cyan-400 to-indigo-500" />
      <div className="mx-auto flex max-w-[1440px] flex-col gap-3 px-4 py-3 sm:px-6">
        {/* Top Row: Brand, Quick Picks, Peer & Custom Ticker, Freshness + Theme */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-sky-500/30 bg-sky-500/10 shadow-xs">
              <Activity className="h-4 w-4 text-sky-500" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-base font-semibold tracking-tight text-foreground">
                  Volatility Desk
                </span>
                <span className="hidden rounded border border-border bg-muted/60 px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wider text-muted-foreground sm:inline-block">
                  Actions Europe
                </span>
              </div>
              <p className="text-xs text-muted-foreground">
                Moniteur de risque actions européennes
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Quick-select pills */}
            <div className="flex items-center gap-1.5">
              {QUICK_PICKS.map((item) => {
                const active = symbol === item.symbol;
                return (
                  <Button
                    key={item.symbol}
                    type="button"
                    size="sm"
                    variant={active ? "default" : "outline"}
                    onClick={() => {
                      setTickerError(null);
                      onSymbolChange(item.symbol);
                    }}
                    className={cn(
                      "h-8 gap-1.5 text-xs",
                      active && "font-semibold"
                    )}
                  >
                    <span className="mono-num">{item.symbol}</span>
                    <span className="hidden md:inline text-muted-foreground data-[active=true]:text-primary-foreground/80" data-active={active}>
                      {item.label}
                    </span>
                  </Button>
                );
              })}
            </div>

            {/* Peer dropdown */}
            <Select
              value={selectValue}
              onValueChange={(val) => {
                if (val && val !== "__custom__") {
                  setTickerError(null);
                  onSymbolChange(val);
                }
              }}
            >
              <SelectTrigger
                className="h-8 w-[195px] text-xs"
                aria-label="Sélectionner une valeur européenne"
              >
                <SelectValue placeholder="Valeurs suivies" />
              </SelectTrigger>
              <SelectContent>
                {equityOptions.map((ticker) => (
                  <SelectItem key={ticker.symbol} value={ticker.symbol}>
                    <span className="mono-num font-medium">{ticker.symbol}</span>
                    <span className="ml-1.5 text-muted-foreground">
                      — {ticker.name}
                    </span>
                  </SelectItem>
                ))}
                {selectValue === "__custom__" && (
                  <SelectItem value="__custom__">
                    <span className="mono-num font-medium">{symbol}</span>
                    <span className="ml-1.5 text-muted-foreground">
                      — Personnalisé
                    </span>
                  </SelectItem>
                )}
              </SelectContent>
            </Select>

            {/* Custom Ticker Form */}
            <form
              onSubmit={handleCustomSubmit}
              className="flex items-center gap-1.5"
            >
              <div className="relative">
                <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
                <Input
                  type="text"
                  value={customTicker}
                  onChange={(e) => {
                    setCustomTicker(e.target.value);
                    if (tickerError) setTickerError(null);
                  }}
                  placeholder="Ticker (ex. MC.PA)"
                  aria-label="Symbole boursier personnalisé"
                  className="mono-num h-8 w-[145px] pl-8 text-xs uppercase placeholder:normal-case"
                />
              </div>
              <Button type="submit" size="sm" variant="secondary" className="h-8 text-xs">
                Analyser
              </Button>
            </form>

            {/* Freshness Badge */}
            {statusMeta && (
              <Tooltip>
                <TooltipTrigger asChild>
                  <Badge
                    variant="outline"
                    className={cn(
                      "h-8 cursor-default gap-1.5 px-2.5 text-xs font-medium",
                      statusMeta.badgeClass
                    )}
                  >
                    <span
                      className={cn(
                        "h-2 w-2 rounded-full",
                        statusMeta.dotClass
                      )}
                    />
                    {statusMeta.label}
                  </Badge>
                </TooltipTrigger>
                <TooltipContent side="bottom">
                  <div className="space-y-0.5 text-xs">
                    <p>
                      Données arrêtées au{" "}
                      <span className="mono-num font-semibold">
                        {formatDateShort(asOfDate)}
                      </span>
                    </p>
                    {effectivePeriod && effectivePeriod !== period && (
                      <p className="text-muted-foreground">
                        Période effective : {PERIOD_LABELS[effectivePeriod]}
                      </p>
                    )}
                  </div>
                </TooltipContent>
              </Tooltip>
            )}

            {/* Theme Toggle */}
            <Button
              type="button"
              variant="outline"
              size="icon"
              className="h-8 w-8"
              onClick={() => setTheme(isDark ? "light" : "dark")}
              aria-label={
                isDark ? "Passer en mode clair" : "Passer en mode sombre"
              }
              title={
                isDark ? "Passer en mode clair" : "Passer en mode sombre"
              }
            >
              {mounted ? (
                isDark ? (
                  <Sun className="h-4 w-4 text-amber-400" />
                ) : (
                  <Moon className="h-4 w-4 text-slate-700" />
                )
              ) : (
                <Sun className="h-4 w-4 opacity-50" />
              )}
            </Button>
          </div>
        </div>

        {tickerError && (
          <p className="text-xs font-medium text-rose-500" role="alert">
            {tickerError}
          </p>
        )}

        {/* Bottom Row: Segmented Controls */}
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-border/60 pt-2.5 text-xs">
          {/* Period */}
          <div className="flex items-center gap-2">
            <span className="font-medium text-muted-foreground">Période</span>
            <div
              className="inline-flex rounded-md border border-border bg-muted/40 p-0.5"
              role="group"
              aria-label="Période d'analyse"
            >
              {PERIOD_OPTIONS.map((opt) => {
                const disabled =
                  source === "eodhd" && (opt === "3y" || opt === "5y");
                const active = period === opt;
                const buttonEl = (
                  <button
                    key={opt}
                    type="button"
                    disabled={disabled}
                    onClick={() => onPeriodChange(opt)}
                    className={cn(
                      "mono-num rounded px-2.5 py-1 text-xs font-medium transition-colors",
                      active
                        ? "bg-background text-foreground shadow-xs"
                        : "text-muted-foreground hover:text-foreground",
                      disabled && "cursor-not-allowed opacity-40"
                    )}
                  >
                    {PERIOD_LABELS[opt]}
                  </button>
                );

                if (disabled) {
                  return (
                    <Tooltip key={opt}>
                      <TooltipTrigger asChild>
                        <span className="inline-flex">{buttonEl}</span>
                      </TooltipTrigger>
                      <TooltipContent side="bottom">
                        Limité à 1A sur EODHD Free Starter
                      </TooltipContent>
                    </Tooltip>
                  );
                }

                return buttonEl;
              })}
            </div>
          </div>

          {/* Rolling Window */}
          <div className="flex items-center gap-2">
            <span className="font-medium text-muted-foreground">Fenêtre</span>
            <div
              className="inline-flex rounded-md border border-border bg-muted/40 p-0.5"
              role="group"
              aria-label="Fenêtre de calcul"
            >
              {WINDOW_OPTIONS.map((opt) => {
                const active = windowSize === opt;
                return (
                  <button
                    key={opt}
                    type="button"
                    onClick={() => onWindowChange(opt)}
                    className={cn(
                      "mono-num rounded px-2.5 py-1 text-xs font-medium transition-colors",
                      active
                        ? "bg-background text-foreground shadow-xs"
                        : "text-muted-foreground hover:text-foreground"
                    )}
                  >
                    {opt}J
                  </button>
                );
              })}
            </div>
          </div>

          {/* Benchmark */}
          <div className="flex items-center gap-2">
            <span className="font-medium text-muted-foreground">Indice</span>
            <Select
              value={benchmark}
              onValueChange={(val) => onBenchmarkChange(val as BenchmarkParam)}
            >
              <SelectTrigger
                className="h-7 w-[160px] text-xs"
                aria-label="Indice de référence"
              >
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {BENCHMARK_OPTIONS.map((opt) => (
                  <SelectItem key={opt} value={opt}>
                    {BENCHMARK_LABELS[opt]}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {/* Source */}
          <div className="flex items-center gap-2">
            <span className="font-medium text-muted-foreground">Source</span>
            <div
              className="inline-flex rounded-md border border-border bg-muted/40 p-0.5"
              role="group"
              aria-label="Source de données"
            >
              {(
                [
                  { value: "yahoo", label: "Yahoo Finance" },
                  { value: "eodhd", label: "EODHD" },
                ] as const
              ).map((opt) => {
                const active = source === opt.value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => onSourceChange(opt.value)}
                    className={cn(
                      "rounded px-2.5 py-1 text-xs font-medium transition-colors",
                      active
                        ? "bg-background text-foreground shadow-xs"
                        : "text-muted-foreground hover:text-foreground"
                    )}
                  >
                    {opt.label}
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </header>
  );
}
