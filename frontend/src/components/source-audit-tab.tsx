"use client";

import * as React from "react";
import {
  AlertTriangle,
  ArrowDownUp,
  ArrowUpDown,
  Info,
  RefreshCw,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ReferenceLine,
  XAxis,
  YAxis,
} from "recharts";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ChartContainer,
  ChartTooltip,
  type ChartConfig,
} from "@/components/ui/chart";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  formatBps,
  formatCorrelation,
  formatDateAxis,
  formatDateShort,
  formatNumber,
  formatPct,
  formatPp,
  formatPrice,
  getDataStatusMeta,
  getDiscrepancyFlagMeta,
} from "@/lib/format";
import { cn } from "@/lib/utils";
import type {
  AuditWindowParam,
  ComparisonPoint,
  DiscrepancyItem,
  SourceComparisonResponse,
  WindowParam,
} from "@/types/volatility";

interface SourceAuditTabProps {
  symbol: string;
  currency?: string;
  globalWindow: WindowParam;
  auditWindow: AuditWindowParam;
  data: SourceComparisonResponse | null;
  loading: boolean;
  error: string | null;
  onAuditWindowChange: (window: AuditWindowParam) => void;
  onRetry: () => void;
}

type SortKey =
  | "date"
  | "yahoo_close"
  | "eodhd_close"
  | "close_diff_bps"
  | "flag";
type SortDirection = "asc" | "desc";

export function SourceAuditTab({
  symbol,
  currency = "EUR",
  globalWindow,
  auditWindow,
  data,
  loading,
  error,
  onAuditWindowChange,
  onRetry,
}: SourceAuditTabProps) {
  const [sortKey, setSortKey] = React.useState<SortKey>("close_diff_bps");
  const [sortDir, setSortDir] = React.useState<SortDirection>("desc");

  function handleSort(nextKey: SortKey) {
    if (sortKey === nextKey) {
      setSortDir((prev) => (prev === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(nextKey);
      setSortDir("desc");
    }
  }

  const sortedDiscrepancies = React.useMemo<DiscrepancyItem[]>(() => {
    if (!data?.top_discrepancies?.length) return [];
    const copy = [...data.top_discrepancies];
    copy.sort((a, b) => {
      let cmp = 0;
      switch (sortKey) {
        case "date":
          cmp = a.date.localeCompare(b.date);
          break;
        case "yahoo_close":
          cmp = a.yahoo_close - b.yahoo_close;
          break;
        case "eodhd_close":
          cmp = a.eodhd_close - b.eodhd_close;
          break;
        case "close_diff_bps":
          cmp = Math.abs(a.close_diff_bps) - Math.abs(b.close_diff_bps);
          break;
        case "flag":
          cmp = getDiscrepancyFlagMeta(a.flag).label.localeCompare(
            getDiscrepancyFlagMeta(b.flag).label
          );
          break;
      }
      return sortDir === "asc" ? cmp : -cmp;
    });
    return copy;
  }, [data, sortKey, sortDir]);

  const overlayConfig: ChartConfig = {
    yahoo_vol: {
      label: "Yahoo Finance",
      color: "var(--chart-1)",
    },
    eodhd_vol: {
      label: "EODHD",
      color: "var(--chart-2)",
    },
  };

  const spreadConfig: ChartConfig = {
    vol_diff_pp: {
      label: "Écart (pp)",
      color: "var(--chart-4)",
    },
  };

  return (
    <div className="space-y-4">
      {/* Audit Window Switcher Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border/80 bg-card px-4 py-2.5">
        <div className="text-xs text-muted-foreground">
          Réconciliation croisée Yahoo Finance vs EODHD pour{" "}
          <span className="mono-num font-semibold text-foreground">
            {symbol}
          </span>
          {globalWindow === 252 && (
            <span className="ml-2 text-sky-600 dark:text-sky-400">
              (Fenêtre globale 252J automatiquement ramenée à {auditWindow}J
              pour la comparaison 1 an)
            </span>
          )}
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="font-medium text-muted-foreground">
            Fenêtre d&apos;audit
          </span>
          <div
            className="inline-flex rounded-md border border-border bg-muted/40 p-0.5"
            role="group"
            aria-label="Fenêtre de comparaison multi-sources"
          >
            {([20, 60] as const).map((w) => (
              <button
                key={w}
                type="button"
                onClick={() => onAuditWindowChange(w)}
                className={cn(
                  "mono-num rounded px-2.5 py-1 text-xs font-medium transition-colors",
                  auditWindow === w
                    ? "bg-background text-foreground shadow-xs"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                {w}J
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Loading Skeleton */}
      {loading && (
        <div className="space-y-4">
          <Skeleton className="h-16 w-full rounded-lg" />
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Skeleton className="h-28 rounded-lg" />
            <Skeleton className="h-28 rounded-lg" />
            <Skeleton className="h-28 rounded-lg" />
            <Skeleton className="h-28 rounded-lg" />
          </div>
          <Skeleton className="h-[360px] w-full rounded-lg" />
          <Skeleton className="h-[260px] w-full rounded-lg" />
        </div>
      )}

      {/* Error State */}
      {!loading && error && (
        <Card className="border-rose-500/40 bg-rose-500/5">
          <CardContent className="flex flex-wrap items-center justify-between gap-3 py-4">
            <div className="flex items-center gap-2.5 text-sm text-rose-600 dark:text-rose-300">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={onRetry}
              className="gap-1.5 text-xs"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Réessayer
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Unavailable State */}
      {!loading && !error && data && !data.comparison_available && (
        <Card className="border-amber-500/40 bg-amber-500/5">
          <CardContent className="flex items-start gap-3 py-5">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-500" />
            <div className="space-y-1">
              <p className="text-sm font-semibold text-foreground">
                Comparaison multi-sources indisponible pour {symbol}
              </p>
              <p className="text-xs leading-relaxed text-muted-foreground">
                {data.reason ||
                  "Le flux EODHD ne dispose pas de données exploitables pour cet instrument."}
              </p>
              <p className="text-xs text-muted-foreground">
                Les indicateurs principaux basés sur Yahoo Finance restent
                pleinement disponibles dans l&apos;onglet « Analyse de
                volatilité ».
              </p>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Available State */}
      {!loading &&
        !error &&
        data &&
        data.comparison_available &&
        data.meta &&
        data.audit && (
          <div className="space-y-4">
            {/* Scope Banner */}
            <Card className="border-border/80 bg-card/90">
              <CardContent className="flex flex-wrap items-center justify-between gap-3 py-3.5">
                <div className="flex items-start gap-2.5">
                  <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-500" />
                  <div className="space-y-0.5 text-xs">
                    <p className="font-medium text-foreground">
                      {data.meta.scope_note}
                    </p>
                    <p className="text-muted-foreground">
                      Période commune :{" "}
                      <span className="mono-num font-medium text-foreground">
                        {formatDateShort(data.meta.overlap_start)}
                      </span>{" "}
                      →{" "}
                      <span className="mono-num font-medium text-foreground">
                        {formatDateShort(data.meta.overlap_end)}
                      </span>{" "}
                      · Yahoo :{" "}
                      <span className="mono-num font-medium">
                        {data.meta.yahoo_symbol}
                      </span>{" "}
                      vs EODHD :{" "}
                      <span className="mono-num font-medium">
                        {data.meta.eodhd_symbol}
                      </span>
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <Badge
                    variant="outline"
                    className={cn(
                      "gap-1.5 text-xs",
                      getDataStatusMeta(data.meta.yahoo_status).badgeClass
                    )}
                  >
                    <span
                      className={cn(
                        "h-1.5 w-1.5 rounded-full",
                        getDataStatusMeta(data.meta.yahoo_status).dotClass
                      )}
                    />
                    Yahoo : {getDataStatusMeta(data.meta.yahoo_status).label}
                  </Badge>
                  <Badge
                    variant="outline"
                    className={cn(
                      "gap-1.5 text-xs",
                      getDataStatusMeta(data.meta.eodhd_status).badgeClass
                    )}
                  >
                    <span
                      className={cn(
                        "h-1.5 w-1.5 rounded-full",
                        getDataStatusMeta(data.meta.eodhd_status).dotClass
                      )}
                    />
                    EODHD : {getDataStatusMeta(data.meta.eodhd_status).label}
                  </Badge>
                </div>
              </CardContent>
            </Card>

            {/* 4 Audit KPI Cards */}
            <section
              aria-label="Indicateurs d'audit multi-sources"
              className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4"
            >
              <Card className="border-border/80">
                <CardHeader className="pb-2">
                  <CardTitle className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
                    Séances communes
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-1.5">
                  <div className="mono-num text-3xl font-semibold text-foreground">
                    {data.audit.shared_days}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Yahoo seul :{" "}
                    <span className="mono-num font-medium text-foreground">
                      {data.audit.yahoo_only_dates.length}
                    </span>{" "}
                    · EODHD seul :{" "}
                    <span className="mono-num font-medium text-foreground">
                      {data.audit.eodhd_only_dates.length}
                    </span>
                  </p>
                </CardContent>
              </Card>

              <Card className="border-border/80">
                <CardHeader className="pb-2">
                  <CardTitle className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
                    Corrélation des rendements (r)
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-1.5">
                  <div className="mono-num text-3xl font-semibold text-foreground">
                    {formatCorrelation(data.audit.return_correlation)}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Rendements log quotidiens alignés
                  </p>
                </CardContent>
              </Card>

              <Card className="border-border/80">
                <CardHeader className="pb-2">
                  <CardTitle className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
                    Écart cours moyen / max
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-1.5">
                  <div className="mono-num text-3xl font-semibold text-foreground">
                    {formatBps(data.audit.mean_abs_close_diff_bps)}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Max absolu :{" "}
                    <span className="mono-num font-medium text-foreground">
                      {formatBps(data.audit.max_abs_close_diff_bps)}
                    </span>
                  </p>
                </CardContent>
              </Card>

              <Card className="border-border/80">
                <CardHeader className="pb-2">
                  <CardTitle className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
                    Écart vol. actuel &amp; RMSE
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-1.5">
                  <div className="mono-num text-3xl font-semibold text-foreground">
                    {formatPp(data.audit.current_vol_diff_pp)}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    RMSE série ({auditWindow}J) :{" "}
                    <span className="mono-num font-medium text-foreground">
                      {formatPp(data.audit.vol_rmse_pp, 2, false)}
                    </span>
                  </p>
                </CardContent>
              </Card>
            </section>

            {/* Dual-Feed Overlay & Spread Charts */}
            <Card className="border-border/80">
              <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-2">
                <div>
                  <CardTitle className="text-sm font-semibold text-foreground">
                    Comparaison des courbes de volatilité ({auditWindow}J) et
                    écart quotidien
                  </CardTitle>
                  <p className="text-xs text-muted-foreground">
                    Superposition Yahoo Finance vs EODHD après chauffe de{" "}
                    {auditWindow}J et différentiel en points de pourcentage
                    (Yahoo − EODHD)
                  </p>
                </div>
                <div className="flex items-center gap-3 text-xs text-muted-foreground">
                  <span className="inline-flex items-center gap-1.5">
                    <span
                      className="h-0.5 w-3.5 rounded-full"
                      style={{ backgroundColor: "var(--chart-1)" }}
                    />
                    Yahoo Finance
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span
                      className="h-0.5 w-3.5 rounded-full"
                      style={{ backgroundColor: "var(--chart-2)" }}
                    />
                    EODHD
                  </span>
                </div>
              </CardHeader>

              <CardContent className="space-y-4">
                {data.series.length === 0 ||
                !data.series.some(
                  (pt) => pt.yahoo_vol !== null || pt.eodhd_vol !== null
                ) ? (
                  <div className="flex h-[240px] items-center justify-center rounded-md border border-dashed border-border/80 bg-muted/20 px-6 text-center text-xs text-muted-foreground">
                    Historique commun insuffisant pour tracer les courbes de
                    volatilité ({auditWindow}J) sur la période de chevauchement.
                  </div>
                ) : (() => {
                  const chartSeries = data.series.filter(
                    (pt) => pt.yahoo_vol !== null || pt.eodhd_vol !== null
                  );
                  return (
                  <>
                <ChartContainer
                  config={overlayConfig}
                  className="aspect-auto h-[220px] w-full"
                >
                  <LineChart
                    data={chartSeries}
                    syncId="volatility-desk-audit"
                    margin={{ top: 12, right: 16, left: 0, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis
                      dataKey="date"
                      tickFormatter={formatDateAxis}
                      minTickGap={36}
                      tickLine={false}
                      axisLine={false}
                      className="mono-num text-[11px]"
                    />
                    <YAxis
                      tickFormatter={(v: number) => formatPct(v, 0)}
                      tickLine={false}
                      axisLine={false}
                      width={58}
                      className="mono-num text-[11px]"
                    />
                    <ChartTooltip
                      content={({ active, payload }) => {
                        if (!active || !payload?.length) return null;
                        const pt = payload[0]?.payload as
                          | ComparisonPoint
                          | undefined;
                        if (!pt) return null;
                        return (
                          <div className="min-w-[205px] rounded-lg border border-border/60 bg-background/95 p-2.5 text-xs shadow-xl">
                            <p className="mono-num mb-1.5 font-semibold text-foreground">
                              {formatDateShort(pt.date)}
                            </p>
                            <div className="space-y-1">
                              <div className="flex justify-between gap-4">
                                <span className="text-muted-foreground">
                                  Vol. Yahoo
                                </span>
                                <span className="mono-num font-medium text-foreground">
                                  {formatPct(pt.yahoo_vol)}
                                </span>
                              </div>
                              <div className="flex justify-between gap-4">
                                <span className="text-muted-foreground">
                                  Vol. EODHD
                                </span>
                                <span className="mono-num font-medium text-foreground">
                                  {formatPct(pt.eodhd_vol)}
                                </span>
                              </div>
                              <div className="flex justify-between gap-4 border-t border-border/60 pt-1">
                                <span className="text-muted-foreground">
                                  Écart (pp)
                                </span>
                                <span className="mono-num font-semibold text-foreground">
                                  {formatPp(pt.vol_diff_pp)}
                                </span>
                              </div>
                            </div>
                          </div>
                        );
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="yahoo_vol"
                      name="Yahoo Finance"
                      stroke="var(--chart-1)"
                      strokeWidth={2}
                      dot={false}
                      connectNulls={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="eodhd_vol"
                      name="EODHD"
                      stroke="var(--chart-2)"
                      strokeWidth={1.75}
                      dot={false}
                      connectNulls={false}
                    />
                  </LineChart>
                </ChartContainer>

                <ChartContainer
                  config={spreadConfig}
                  className="aspect-auto h-[160px] w-full"
                >
                  <BarChart
                    data={chartSeries}
                    syncId="volatility-desk-audit"
                    margin={{ top: 8, right: 16, left: 0, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis
                      dataKey="date"
                      tickFormatter={formatDateAxis}
                      minTickGap={36}
                      tickLine={false}
                      axisLine={false}
                      className="mono-num text-[11px]"
                    />
                    <YAxis
                      tickFormatter={(v: number) => formatNumber(v, 2)}
                      tickLine={false}
                      axisLine={false}
                      width={54}
                      className="mono-num text-[11px]"
                    />
                    <ReferenceLine y={0} stroke="var(--border)" />
                    <ChartTooltip
                      content={({ active, payload }) => {
                        if (!active || !payload?.length) return null;
                        const pt = payload[0]?.payload as
                          | ComparisonPoint
                          | undefined;
                        if (!pt) return null;
                        return (
                          <div className="min-w-[185px] rounded-lg border border-border/60 bg-background/95 p-2.5 text-xs shadow-xl">
                            <p className="mono-num mb-1 font-semibold text-foreground">
                              {formatDateShort(pt.date)}
                            </p>
                            <div className="flex justify-between gap-4">
                              <span className="text-muted-foreground">
                                Écart (Yahoo − EODHD)
                              </span>
                              <span className="mono-num font-semibold text-foreground">
                                {formatPp(pt.vol_diff_pp)}
                              </span>
                            </div>
                          </div>
                        );
                      }}
                    />
                    <Bar dataKey="vol_diff_pp" name="Écart (pp)">
                      {data.series.map((pt) => (
                        <Cell
                          key={pt.date}
                          fill={
                            (pt.vol_diff_pp ?? 0) >= 0
                              ? "var(--chart-1)"
                              : "var(--chart-2)"
                          }
                          fillOpacity={0.8}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ChartContainer>
                  </>
                  );
                })()}
              </CardContent>
            </Card>

            {/* Sortable Top-10 Discrepancy Table */}
            <Card className="border-border/80">
              <CardHeader className="pb-2">
                <CardTitle className="text-sm font-semibold text-foreground">
                  Top 10 des séances les plus divergentes (clôture ajustée)
                </CardTitle>
                <p className="text-xs text-muted-foreground">
                  Classement interactif par écart absolu en points de base (bps)
                  et diagnostic automatique
                </p>
              </CardHeader>
              <CardContent>
                {sortedDiscrepancies.length === 0 ? (
                  <p className="py-6 text-center text-xs text-muted-foreground">
                    Aucune divergence détectée sur la période commune.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>
                            <button
                              type="button"
                              onClick={() => handleSort("date")}
                              className="inline-flex items-center gap-1 font-semibold hover:text-foreground"
                            >
                              Date
                              <ArrowUpDown className="h-3 w-3" />
                            </button>
                          </TableHead>
                          <TableHead className="text-right">
                            <button
                              type="button"
                              onClick={() => handleSort("yahoo_close")}
                              className="inline-flex items-center gap-1 font-semibold hover:text-foreground"
                            >
                              Clôture aj. Yahoo
                              <ArrowUpDown className="h-3 w-3" />
                            </button>
                          </TableHead>
                          <TableHead className="text-right">
                            <button
                              type="button"
                              onClick={() => handleSort("eodhd_close")}
                              className="inline-flex items-center gap-1 font-semibold hover:text-foreground"
                            >
                              Clôture aj. EODHD
                              <ArrowUpDown className="h-3 w-3" />
                            </button>
                          </TableHead>
                          <TableHead className="text-right">
                            <button
                              type="button"
                              onClick={() => handleSort("close_diff_bps")}
                              className="inline-flex items-center gap-1 font-semibold hover:text-foreground"
                            >
                              Écart (bps)
                              <ArrowDownUp className="h-3 w-3" />
                            </button>
                          </TableHead>
                          <TableHead>
                            <button
                              type="button"
                              onClick={() => handleSort("flag")}
                              className="inline-flex items-center gap-1 font-semibold hover:text-foreground"
                            >
                              Diagnostic
                              <ArrowUpDown className="h-3 w-3" />
                            </button>
                          </TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {sortedDiscrepancies.map((row) => {
                          const flagMeta = getDiscrepancyFlagMeta(row.flag);
                          return (
                            <TableRow key={row.date}>
                              <TableCell className="mono-num font-medium">
                                {formatDateShort(row.date)}
                              </TableCell>
                              <TableCell className="mono-num text-right">
                                {formatPrice(row.yahoo_close, currency)}
                              </TableCell>
                              <TableCell className="mono-num text-right">
                                {formatPrice(row.eodhd_close, currency)}
                              </TableCell>
                              <TableCell
                                className={cn(
                                  "mono-num text-right font-semibold",
                                  Math.abs(row.close_diff_bps) > 50
                                    ? "text-amber-600 dark:text-amber-400"
                                    : "text-foreground"
                                )}
                              >
                                {formatBps(row.close_diff_bps, 2, true)}
                              </TableCell>
                              <TableCell>
                                <Badge
                                  variant="outline"
                                  className={cn(
                                    "text-xs font-medium",
                                    flagMeta.badgeClass
                                  )}
                                >
                                  {flagMeta.label}
                                </Badge>
                              </TableCell>
                            </TableRow>
                          );
                        })}
                      </TableBody>
                    </Table>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        )}
    </div>
  );
}
