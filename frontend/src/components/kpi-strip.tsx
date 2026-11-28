"use client";

import { Activity, ArrowDownRight, Gauge, TrendingUp } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  BENCHMARK_LABELS,
  PERIOD_LABELS,
  formatMultiple,
  formatNumber,
  formatPct,
  formatPercentile,
  formatZScore,
  getRegimeMeta,
  getTermTrendMeta,
} from "@/lib/format";
import { cn } from "@/lib/utils";
import type {
  BenchmarkParam,
  PeriodParam,
  VolatilityDistribution,
  VolatilityKPIs,
  VolatilityPoint,
  WindowParam,
} from "@/types/volatility";

interface KpiStripProps {
  kpis: VolatilityKPIs;
  distribution: VolatilityDistribution;
  series: VolatilityPoint[];
  windowSize: WindowParam;
  effectivePeriod: PeriodParam;
  benchmark: BenchmarkParam;
}

function getSeriesExtremes(series: VolatilityPoint[]): {
  min: number | null;
  max: number | null;
  latestDrawdown: number | null;
} {
  let min: number | null = null;
  let max: number | null = null;
  let latestDrawdown: number | null = null;

  for (const pt of series) {
    if (typeof pt.vol_primary === "number" && Number.isFinite(pt.vol_primary)) {
      if (min === null || pt.vol_primary < min) min = pt.vol_primary;
      if (max === null || pt.vol_primary > max) max = pt.vol_primary;
    }
    if (typeof pt.drawdown === "number" && Number.isFinite(pt.drawdown)) {
      latestDrawdown = pt.drawdown;
    }
  }
  return { min, max, latestDrawdown };
}

export function KpiStrip({
  kpis,
  distribution,
  series,
  windowSize,
  effectivePeriod,
  benchmark,
}: KpiStripProps) {
  const extremes = getSeriesExtremes(series);
  const histMin = kpis.hist_min ?? extremes.min;
  const histMedian = kpis.hist_median ?? distribution.p50;
  const histMax = kpis.hist_max ?? extremes.max;
  const currentDrawdown = kpis.current_drawdown ?? extremes.latestDrawdown;

  const regimeMeta = getRegimeMeta(kpis.regime);
  const termMeta = kpis.term_trend ? getTermTrendMeta(kpis.term_trend) : null;
  const clampedPercentile = Math.min(100, Math.max(0, kpis.percentile));

  return (
    <section
      aria-label="Indicateurs clés de volatilité"
      className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4"
    >
      {/* Card 1: Current Realized Volatility */}
      <Card className="border-border/80 shadow-xs transition-colors hover:border-border">
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
            Volatilité réalisée ({windowSize}J)
          </CardTitle>
          <Activity className="h-3.5 w-3.5 text-sky-500/80" />
        </CardHeader>
        <CardContent className="space-y-2.5">
          <div className="flex items-baseline justify-between gap-2">
            <span className="mono-num text-3xl font-semibold tracking-tight text-foreground">
              {formatPct(kpis.current_vol)}
            </span>
            {kpis.vol_1m_change !== null && (
              <Badge
                variant="outline"
                className={cn(
                  "mono-num text-xs font-medium",
                  kpis.vol_1m_change > 0
                    ? "border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300"
                    : kpis.vol_1m_change < 0
                      ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                      : "border-border bg-muted text-muted-foreground"
                )}
              >
                {formatPct(kpis.vol_1m_change, 1, true)} vs -1M
              </Badge>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            {termMeta ? (
              <Badge
                variant="outline"
                className={cn("text-[11px] font-medium", termMeta.badgeClass)}
              >
                {termMeta.label}
                {kpis.term_ratio !== null && (
                  <span className="mono-num ml-1">
                    · {formatMultiple(kpis.term_ratio)}
                  </span>
                )}
              </Badge>
            ) : (
              <span className="text-muted-foreground">
                Structure par terme 20J/60J indisponible
              </span>
            )}
            <span className="text-muted-foreground">
              Parkinson :{" "}
              <span className="mono-num font-medium text-foreground">
                {formatPct(kpis.current_parkinson_vol)}
              </span>
            </span>
          </div>
        </CardContent>
      </Card>

      {/* Card 2: Historical Regime */}
      <Card className="border-border/80 shadow-xs transition-colors hover:border-border">
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
            Régime historique
          </CardTitle>
          <Gauge className="h-3.5 w-3.5 text-cyan-500/80" />
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <Badge
              variant="outline"
              className={cn("px-2.5 py-0.5 text-sm font-semibold", regimeMeta.badgeClass)}
            >
              {regimeMeta.label}
            </Badge>
            <span className="mono-num text-sm font-medium text-foreground">
              {formatPercentile(kpis.percentile)}{" "}
              <span className="font-sans text-xs font-normal text-muted-foreground">
                sur {PERIOD_LABELS[effectivePeriod]}
              </span>
            </span>
          </div>

          {/* Compact 0-100 segmented gauge */}
          <div className="space-y-1">
            <div className="relative h-2.5 w-full overflow-hidden rounded-full bg-muted">
              <div className="flex h-full w-full">
                <div className="h-full w-1/4 bg-emerald-500/75" />
                <div className="h-full w-1/2 bg-sky-500/75" />
                <div className="h-full w-[15%] bg-amber-500/80" />
                <div className="h-full w-[10%] bg-rose-500/85" />
              </div>
              <div
                aria-label={`Position centile : ${Math.round(clampedPercentile)} %`}
                className="absolute top-0 h-full w-1 -translate-x-1/2 rounded-full bg-foreground ring-2 ring-background"
                style={{ left: `${clampedPercentile}%` }}
              />
            </div>
            <div className="mono-num flex justify-between text-[10px] text-muted-foreground">
              <span>0</span>
              <span>P25</span>
              <span>P75</span>
              <span>P90</span>
              <span>100</span>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Card 3: Z-Score & Range */}
      <Card className="border-border/80 shadow-xs transition-colors hover:border-border">
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
            Z-Score &amp; Plage historique
          </CardTitle>
          <TrendingUp className="h-3.5 w-3.5 text-indigo-500/80" />
        </CardHeader>
        <CardContent className="space-y-2.5">
          <div className="flex items-baseline justify-between gap-2">
            <span className="mono-num text-3xl font-semibold tracking-tight text-foreground">
              {formatZScore(kpis.z_score)}
            </span>
            <span className="text-xs text-muted-foreground">
              vs moyenne ({PERIOD_LABELS[effectivePeriod]})
            </span>
          </div>
          <div className="flex items-center justify-between border-t border-border/60 pt-2 text-xs text-muted-foreground">
            <span>Min / Médiane / Max</span>
            <span className="mono-num font-medium text-foreground">
              {formatPct(histMin)} / {formatPct(histMedian)} /{" "}
              {formatPct(histMax)}
            </span>
          </div>
        </CardContent>
      </Card>

      {/* Card 4: Benchmark & Drawdown */}
      <Card className="border-border/80 shadow-xs transition-colors hover:border-border">
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
            Indice &amp; Drawdown
          </CardTitle>
          <ArrowDownRight className="h-3.5 w-3.5 text-rose-500/80" />
        </CardHeader>
        <CardContent className="space-y-2.5">
          {benchmark === "none" ? (
            <div className="flex h-[36px] items-center">
              <span className="text-sm font-medium text-muted-foreground">
                Aucun indice sélectionné
              </span>
            </div>
          ) : (
            <div className="flex items-baseline justify-between gap-2">
              <div>
                <span className="mono-num text-2xl font-semibold tracking-tight text-foreground">
                  {formatMultiple(kpis.relative_vol)}
                </span>
                <span className="ml-1.5 text-xs text-muted-foreground">
                  vs {BENCHMARK_LABELS[benchmark]}
                </span>
              </div>
              <span className="text-xs text-muted-foreground">
                Bêta 60J :{" "}
                <span className="mono-num font-semibold text-foreground">
                  {formatNumber(kpis.beta_60d, 2)}
                </span>
              </span>
            </div>
          )}

          <div className="flex items-center justify-between border-t border-border/60 pt-2 text-xs text-muted-foreground">
            <span>Drawdown actuel / Max</span>
            <span className="mono-num font-medium text-rose-600 dark:text-rose-400">
              {formatPct(currentDrawdown)} / {formatPct(kpis.max_drawdown)}
            </span>
          </div>
        </CardContent>
      </Card>
    </section>
  );
}
