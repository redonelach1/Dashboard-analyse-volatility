"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ChartContainer,
  ChartTooltip,
  type ChartConfig,
} from "@/components/ui/chart";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  BENCHMARK_LABELS,
  formatDateAxis,
  formatDateShort,
  formatMultiple,
  formatNumber,
  formatPct,
} from "@/lib/format";
import type {
  BenchmarkParam,
  VolatilityPoint,
  WindowParam,
} from "@/types/volatility";

interface RelativeRiskChartProps {
  symbol: string;
  benchmark: BenchmarkParam;
  windowSize: WindowParam;
  series: VolatilityPoint[];
}

export function RelativeRiskChart({
  symbol,
  benchmark,
  windowSize,
  series,
}: RelativeRiskChartProps) {
  const hasBenchmarkSeries =
    benchmark !== "none" &&
    series.filter(
      (pt) =>
        typeof pt.vol_primary === "number" &&
        Number.isFinite(pt.vol_primary) &&
        typeof pt.bench_vol === "number" &&
        Number.isFinite(pt.bench_vol)
    ).length >= 5;

  const benchmarkLabel = BENCHMARK_LABELS[benchmark];

  const relConfig: ChartConfig = {
    vol_primary: {
      label: `${symbol} (${windowSize}J)`,
      color: "var(--chart-1)",
    },
    bench_vol: {
      label: `${benchmarkLabel} (${windowSize}J)`,
      color: "var(--chart-4)",
    },
  };

  const ddConfig: ChartConfig = {
    drawdown: {
      label: "Drawdown",
      color: "var(--chart-5)",
    },
  };

  return (
    <Card className="border-border/80 shadow-xs">
      <Tabs defaultValue="benchmark" className="w-full">
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-2">
          <div>
            <CardTitle className="text-sm font-semibold text-foreground">
              Risque relatif &amp; Drawdown
            </CardTitle>
            <p className="text-xs text-muted-foreground">
              Comparaison indicielle et perte maximale depuis le sommet
            </p>
          </div>
          <TabsList className="h-8">
            <TabsTrigger value="benchmark" className="text-xs">
              Titre vs Indice
            </TabsTrigger>
            <TabsTrigger value="drawdown" className="text-xs">
              Drawdown
            </TabsTrigger>
          </TabsList>
        </CardHeader>

        <CardContent>
          <TabsContent value="benchmark" className="mt-0">
            {!hasBenchmarkSeries ? (
              <div className="flex h-[260px] items-center justify-center rounded-md border border-dashed border-border/80 bg-muted/20 px-4 text-center text-xs text-muted-foreground">
                {benchmark === "none"
                  ? "Sélectionnez un indice de référence (EURO STOXX 50 ou DAX) dans la barre de contrôle pour afficher la comparaison relative."
                  : "Historique insuffisant sur cette fenêtre pour afficher la comparaison indicielle."}
              </div>
            ) : (
              <div className="space-y-2">
                <div className="flex flex-wrap items-center justify-end gap-3 text-[11px] text-muted-foreground">
                  <span className="inline-flex items-center gap-1.5">
                    <span
                      className="h-0.5 w-3.5 rounded-full"
                      style={{ backgroundColor: "var(--chart-1)" }}
                    />
                    {symbol} ({windowSize}J)
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <span
                      className="h-0.5 w-3.5 rounded-full"
                      style={{ backgroundColor: "var(--chart-4)" }}
                    />
                    {benchmarkLabel} ({windowSize}J)
                  </span>
                </div>
                <ChartContainer
                  config={relConfig}
                  className="aspect-auto h-[238px] w-full"
                >
                  <ComposedChart
                    data={series}
                    margin={{ top: 10, right: 12, left: 0, bottom: 0 }}
                  >
                    <defs>
                      <linearGradient
                        id="relVolFill"
                        x1="0"
                        y1="0"
                        x2="0"
                        y2="1"
                      >
                        <stop
                          offset="5%"
                          stopColor="var(--chart-1)"
                          stopOpacity={0.18}
                        />
                        <stop
                          offset="95%"
                          stopColor="var(--chart-1)"
                          stopOpacity={0.01}
                        />
                      </linearGradient>
                    </defs>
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
                    width={46}
                    className="mono-num text-[11px]"
                  />
                  <ChartTooltip
                    content={({ active, payload }) => {
                      if (!active || !payload?.length) return null;
                      const pt = payload[0]?.payload as
                        | VolatilityPoint
                        | undefined;
                      if (!pt) return null;
                      return (
                        <div className="min-w-[190px] rounded-lg border border-border/60 bg-background/95 p-2.5 text-xs shadow-xl">
                          <p className="mono-num mb-1.5 font-semibold text-foreground">
                            {formatDateShort(pt.date)}
                          </p>
                          <div className="space-y-1">
                            <div className="flex justify-between gap-4">
                              <span className="text-muted-foreground">
                                {symbol}
                              </span>
                              <span className="mono-num font-medium text-foreground">
                                {formatPct(pt.vol_primary)}
                              </span>
                            </div>
                            <div className="flex justify-between gap-4">
                              <span className="text-muted-foreground">
                                {benchmarkLabel}
                              </span>
                              <span className="mono-num font-medium text-foreground">
                                {formatPct(pt.bench_vol)}
                              </span>
                            </div>
                            <div className="flex justify-between gap-4 border-t border-border/60 pt-1">
                              <span className="text-muted-foreground">
                                Ratio relatif
                              </span>
                              <span className="mono-num font-medium text-foreground">
                                {formatMultiple(pt.relative_vol)}
                              </span>
                            </div>
                            <div className="flex justify-between gap-4">
                              <span className="text-muted-foreground">
                                Bêta 60J
                              </span>
                              <span className="mono-num font-medium text-foreground">
                                {formatNumber(pt.beta_60d, 2)}
                              </span>
                            </div>
                          </div>
                        </div>
                      );
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="vol_primary"
                    name={symbol}
                    stroke="var(--chart-1)"
                    strokeWidth={2}
                    fill="url(#relVolFill)"
                    dot={false}
                    connectNulls={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="bench_vol"
                    name={benchmarkLabel}
                    stroke="var(--chart-4)"
                    strokeWidth={1.75}
                    dot={false}
                    connectNulls={false}
                  />
                </ComposedChart>
              </ChartContainer>
              </div>
            )}
          </TabsContent>

          <TabsContent value="drawdown" className="mt-0">
            {series.length === 0 ? (
              <div className="flex h-[260px] items-center justify-center rounded-md border border-dashed border-border/80 bg-muted/20 text-xs text-muted-foreground">
                Aucune donnée de drawdown disponible.
              </div>
            ) : (
              <ChartContainer
                config={ddConfig}
                className="aspect-auto h-[260px] w-full"
              >
                <AreaChart
                  data={series}
                  margin={{ top: 10, right: 12, left: 0, bottom: 0 }}
                >
                  <defs>
                    <linearGradient
                      id="drawdownFill"
                      x1="0"
                      y1="0"
                      x2="0"
                      y2="1"
                    >
                      <stop
                        offset="5%"
                        stopColor="var(--chart-5)"
                        stopOpacity={0.08}
                      />
                      <stop
                        offset="95%"
                        stopColor="var(--chart-5)"
                        stopOpacity={0.38}
                      />
                    </linearGradient>
                  </defs>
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
                    domain={["auto", 0]}
                    tickLine={false}
                    axisLine={false}
                    width={48}
                    className="mono-num text-[11px]"
                  />
                  <ReferenceLine
                    y={0}
                    stroke="var(--border)"
                    strokeDasharray="2 2"
                  />
                  <ChartTooltip
                    content={({ active, payload }) => {
                      if (!active || !payload?.length) return null;
                      const pt = payload[0]?.payload as
                        | VolatilityPoint
                        | undefined;
                      if (!pt) return null;
                      return (
                        <div className="min-w-[165px] rounded-lg border border-border/60 bg-background/95 p-2.5 text-xs shadow-xl">
                          <p className="mono-num mb-1 font-semibold text-foreground">
                            {formatDateShort(pt.date)}
                          </p>
                          <div className="flex justify-between gap-4">
                            <span className="text-muted-foreground">
                              Drawdown
                            </span>
                            <span className="mono-num font-semibold text-rose-500">
                              {formatPct(pt.drawdown)}
                            </span>
                          </div>
                        </div>
                      );
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="drawdown"
                    name="Drawdown"
                    stroke="var(--chart-5)"
                    strokeWidth={1.75}
                    fill="url(#drawdownFill)"
                  />
                </AreaChart>
              </ChartContainer>
            )}
          </TabsContent>
        </CardContent>
      </Tabs>
    </Card>
  );
}
