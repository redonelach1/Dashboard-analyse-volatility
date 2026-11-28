"use client";

import * as React from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { ControlBar } from "@/components/control-bar";
import { DistributionChart } from "@/components/distribution-chart";
import { KpiStrip } from "@/components/kpi-strip";
import { PriceVolChart } from "@/components/price-vol-chart";
import { RelativeRiskChart } from "@/components/relative-risk-chart";
import { RiskSummary } from "@/components/risk-summary";
import { SourceAuditTab } from "@/components/source-audit-tab";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  ApiError,
  fetchCompareSources,
  fetchTickers,
  fetchVolatility,
  isAbortError,
} from "@/lib/api";
import type {
  AuditWindowParam,
  BenchmarkParam,
  PeriodParam,
  SourceComparisonResponse,
  SourceParam,
  TickerInfo,
  VolatilityResponse,
  WindowParam,
} from "@/types/volatility";

export default function DashboardPage() {
  const [symbol, setSymbol] = React.useState<string>("S92.DE");
  const [period, setPeriod] = React.useState<PeriodParam>("3y");
  const [windowSize, setWindowSize] = React.useState<WindowParam>(20);
  const [benchmark, setBenchmark] =
    React.useState<BenchmarkParam>("^STOXX50E");
  const [source, setSource] = React.useState<SourceParam>("yahoo");
  const [activeTab, setActiveTab] = React.useState<"analysis" | "audit">(
    "analysis"
  );
  const [auditWindow, setAuditWindow] = React.useState<AuditWindowParam>(20);
  const [clampNotice, setClampNotice] = React.useState<string | null>(null);

  const [equities, setEquities] = React.useState<TickerInfo[]>([]);
  const [volData, setVolData] = React.useState<VolatilityResponse | null>(null);
  const [volLoading, setVolLoading] = React.useState<boolean>(true);
  const [volError, setVolError] = React.useState<string | null>(null);
  const [volReloadNonce, setVolReloadNonce] = React.useState<number>(0);

  const [auditData, setAuditData] =
    React.useState<SourceComparisonResponse | null>(null);
  const [auditLoading, setAuditLoading] = React.useState<boolean>(false);
  const [auditError, setAuditError] = React.useState<string | null>(null);
  const [auditReloadNonce, setAuditReloadNonce] = React.useState<number>(0);

  // Fetch ticker registry once on mount
  React.useEffect(() => {
    const controller = new AbortController();
    fetchTickers(controller.signal)
      .then((res) => {
        setEquities(res.equities);
      })
      .catch((err) => {
        if (!isAbortError(err)) {
          // ControlBar holds fallback defaults if /tickers is temporarily unreachable
        }
      });
    return () => controller.abort();
  }, []);

  // Fetch Tab 1 volatility analytics on control changes
  React.useEffect(() => {
    const controller = new AbortController();
    setVolLoading(true);
    setVolError(null);

    fetchVolatility(
      {
        symbol,
        period,
        window: windowSize,
        source,
        benchmark,
      },
      controller.signal
    )
      .then((res) => {
        setVolData(res);
        setVolLoading(false);
      })
      .catch((err) => {
        if (isAbortError(err)) return;
        const msg =
          err instanceof ApiError
            ? err.detail
            : "Erreur inattendue lors du chargement de la volatilité.";
        setVolError(msg);
        setVolLoading(false);
      });

    return () => controller.abort();
  }, [symbol, period, windowSize, source, benchmark, volReloadNonce]);

  // Fetch Tab 2 dual-source reconciliation when Tab 2 is active
  React.useEffect(() => {
    if (activeTab !== "audit") return;
    const controller = new AbortController();
    setAuditLoading(true);
    setAuditError(null);

    fetchCompareSources(
      {
        symbol,
        window: auditWindow,
      },
      controller.signal
    )
      .then((res) => {
        setAuditData(res);
        setAuditLoading(false);
      })
      .catch((err) => {
        if (isAbortError(err)) return;
        const msg =
          err instanceof ApiError
            ? err.detail
            : "Erreur inattendue lors de l'audit multi-sources.";
        setAuditError(msg);
        setAuditLoading(false);
      });

    return () => controller.abort();
  }, [activeTab, symbol, auditWindow, auditReloadNonce]);

  function handleSourceChange(nextSource: SourceParam) {
    setSource(nextSource);
    if (nextSource === "eodhd" && (period === "3y" || period === "5y")) {
      setPeriod("1y");
      setClampNotice(
        "Source EODHD sélectionnée : la période a été ramenée automatiquement à 1A (historique EODHD Free Starter limité à 1 an)."
      );
    } else {
      setClampNotice(null);
    }
  }

  function handlePeriodChange(nextPeriod: PeriodParam) {
    setClampNotice(null);
    setPeriod(nextPeriod);
  }

  function handleWindowChange(nextWindow: WindowParam) {
    setWindowSize(nextWindow);
    if (nextWindow === 20 || nextWindow === 60) {
      setAuditWindow(nextWindow);
    } else {
      setAuditWindow(20);
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <ControlBar
        symbol={symbol}
        period={period}
        effectivePeriod={volData?.meta.effective_period}
        windowSize={windowSize}
        benchmark={benchmark}
        source={source}
        equities={equities}
        dataStatus={volData?.meta.data_status}
        asOfDate={volData?.meta.as_of_date}
        onSymbolChange={setSymbol}
        onPeriodChange={handlePeriodChange}
        onWindowChange={handleWindowChange}
        onBenchmarkChange={setBenchmark}
        onSourceChange={handleSourceChange}
      />

      <main className="mx-auto w-full max-w-[1440px] flex-1 space-y-5 px-4 py-5 sm:px-6">
        <Tabs
          value={activeTab}
          onValueChange={(v) => setActiveTab(v as "analysis" | "audit")}
          className="space-y-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <TabsList className="h-9">
              <TabsTrigger value="analysis" className="px-4 text-xs sm:text-sm">
                Analyse de volatilité
              </TabsTrigger>
              <TabsTrigger value="audit" className="px-4 text-xs sm:text-sm">
                Audit multi-sources
              </TabsTrigger>
            </TabsList>

            {volData && !volLoading && (() => {
              const pts = volData.series;
              const firstDate = pts.length > 0 ? pts[0].date : null;
              const lastPt = pts.length > 0 ? pts[pts.length - 1] : null;
              const prevPt = pts.length > 1 ? pts[pts.length - 2] : null;
              const lastClose = lastPt?.close ?? null;
              const prevClose = prevPt?.close ?? null;
              const dayRetPct =
                lastClose !== null && prevClose !== null && prevClose > 0
                  ? ((lastClose - prevClose) / prevClose) * 100
                  : null;
              return (
                <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                  <div className="flex items-center gap-1.5 rounded-md border border-border/70 bg-card/70 px-2.5 py-1">
                    <span className="font-semibold text-foreground">
                      {volData.meta.name}
                    </span>
                    <span>· {volData.meta.sector} ·</span>
                    <span className="mono-num">{volData.meta.currency}</span>
                  </div>
                  {lastClose !== null && (
                    <div className="mono-num flex items-center gap-1.5 rounded-md border border-border/70 bg-card/70 px-2.5 py-1">
                      <span className="font-semibold text-foreground">
                        {lastClose.toLocaleString("fr-FR", {
                          minimumFractionDigits: 2,
                          maximumFractionDigits: 2,
                        })}{" "}
                        {volData.meta.currency}
                      </span>
                      {dayRetPct !== null && (
                        <span
                          className={
                            dayRetPct >= 0
                              ? "text-emerald-600 dark:text-emerald-400"
                              : "text-rose-600 dark:text-rose-400"
                          }
                        >
                          ({dayRetPct >= 0 ? "+" : ""}
                          {dayRetPct.toLocaleString("fr-FR", {
                            minimumFractionDigits: 2,
                            maximumFractionDigits: 2,
                          })}{" "}
                          %)
                        </span>
                      )}
                    </div>
                  )}
                  {firstDate && lastPt && (
                    <span className="mono-num hidden sm:inline text-[11px] text-muted-foreground">
                      {firstDate} → {lastPt.date}
                    </span>
                  )}
                </div>
              );
            })()}
          </div>

          {/* Tab 1: Portfolio Manager Volatility Analysis */}
          <TabsContent value="analysis" className="mt-0 space-y-5">
            {volLoading && (
              <div className="space-y-4">
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                  <Skeleton className="h-28 rounded-lg" />
                  <Skeleton className="h-28 rounded-lg" />
                  <Skeleton className="h-28 rounded-lg" />
                  <Skeleton className="h-28 rounded-lg" />
                </div>
                <Skeleton className="h-20 w-full rounded-lg" />
                <Skeleton className="h-[460px] w-full rounded-lg" />
                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <Skeleton className="h-[320px] rounded-lg" />
                  <Skeleton className="h-[320px] rounded-lg" />
                </div>
              </div>
            )}

            {!volLoading && volError && (
              <Card className="border-rose-500/40 bg-rose-500/5">
                <CardContent className="flex flex-wrap items-center justify-between gap-3 py-5">
                  <div className="flex items-center gap-2.5 text-sm text-rose-600 dark:text-rose-300">
                    <AlertTriangle className="h-4 w-4 shrink-0" />
                    <span>{volError}</span>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => setVolReloadNonce((n) => n + 1)}
                    className="gap-1.5 text-xs"
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    Réessayer
                  </Button>
                </CardContent>
              </Card>
            )}

            {!volLoading && !volError && volData && (
              <>
                <KpiStrip
                  kpis={volData.kpis}
                  distribution={volData.distribution}
                  series={volData.series}
                  windowSize={volData.meta.window}
                  effectivePeriod={volData.meta.effective_period}
                  benchmark={volData.meta.benchmark}
                />

                <RiskSummary
                  summaryText={volData.summary_text}
                  notice={volData.meta.notice}
                  clampNotice={clampNotice}
                />

                <PriceVolChart
                  symbol={volData.meta.symbol}
                  currency={volData.meta.currency}
                  tradingDays={volData.meta.trading_days}
                  windowSize={volData.meta.window}
                  series={volData.series}
                  distribution={volData.distribution}
                />

                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <DistributionChart
                    windowSize={volData.meta.window}
                    distribution={volData.distribution}
                  />
                  <RelativeRiskChart
                    symbol={volData.meta.symbol}
                    benchmark={volData.meta.benchmark}
                    windowSize={volData.meta.window}
                    series={volData.series}
                  />
                </div>
              </>
            )}
          </TabsContent>

          {/* Tab 2: Dual-Source Data Audit */}
          <TabsContent value="audit" className="mt-0">
            <SourceAuditTab
              symbol={symbol}
              currency={
                volData?.meta.symbol === symbol
                  ? volData.meta.currency
                  : "EUR"
              }
              globalWindow={windowSize}
              auditWindow={auditWindow}
              data={auditData}
              loading={auditLoading}
              error={auditError}
              onAuditWindowChange={setAuditWindow}
              onRetry={() => setAuditReloadNonce((n) => n + 1)}
            />
          </TabsContent>
        </Tabs>
      </main>

      {/* French Financial Disclosure Footer */}
      <footer className="mt-8 border-t border-border/70 bg-card/40">
        <div className="mx-auto max-w-[1440px] px-4 py-4 sm:px-6">
          <p className="text-[11px] leading-relaxed text-muted-foreground">
            <span className="font-semibold text-foreground">
              Mention méthodologique :
            </span>{" "}
            L&apos;ensemble des indicateurs présentés sur{" "}
            <span className="font-medium text-foreground">Volatility Desk</span>{" "}
            mesure exclusivement la{" "}
            <span className="font-medium text-foreground">
              volatilité réalisée (historique)
            </span>
            , calculée à partir des rendements logarithmiques quotidiens sur
            cours de clôture ajustés (dividendes et divisions d&apos;actions)
            et annualisée par un facteur{" "}
            <span className="mono-num font-medium text-foreground">√252</span>{" "}
            (écart-type d&apos;échantillon,{" "}
            <span className="mono-num">ddof=1</span>). Ces mesures ne
            constituent pas une volatilité implicite issue des marchés
            d&apos;options et ne sauraient constituer un conseil en
            investissement.
          </p>
        </div>
      </footer>
    </div>
  );
}
