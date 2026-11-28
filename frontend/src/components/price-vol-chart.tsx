"use client";

import * as React from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceArea,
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
import { Switch } from "@/components/ui/switch";
import {
  formatDateAxis,
  formatDateShort,
  formatNumber,
  formatPct,
  formatPrice,
} from "@/lib/format";
import type {
  VolatilityDistribution,
  VolatilityPoint,
  WindowParam,
} from "@/types/volatility";

interface PriceVolChartProps {
  symbol: string;
  currency: string;
  tradingDays: number;
  windowSize: WindowParam;
  series: VolatilityPoint[];
  distribution: VolatilityDistribution;
}

interface StressBand {
  x1: string;
  x2: string;
}

function computeStressBands(series: VolatilityPoint[]): StressBand[] {
  const bands: StressBand[] = [];
  let startIdx: number | null = null;

  for (let i = 0; i < series.length; i += 1) {
    const isStress = series[i].is_stress;
    if (isStress && startIdx === null) {
      startIdx = i;
    } else if (!isStress && startIdx !== null) {
      const endIdx = i - 1;
      const x1 =
        startIdx === endIdx && startIdx > 0
          ? series[startIdx - 1].date
          : series[startIdx].date;
      const x2 =
        startIdx === endIdx && endIdx < series.length - 1
          ? series[endIdx + 1].date
          : series[endIdx].date;
      bands.push({ x1, x2 });
      startIdx = null;
    }
  }

  if (startIdx !== null) {
    const endIdx = series.length - 1;
    const x1 =
      startIdx === endIdx && startIdx > 0
        ? series[startIdx - 1].date
        : series[startIdx].date;
    const x2 = series[endIdx].date;
    bands.push({ x1, x2 });
  }

  return bands;
}

export function PriceVolChart({
  symbol,
  currency,
  tradingDays,
  windowSize,
  series,
  distribution,
}: PriceVolChartProps) {
  const [showParkinson, setShowParkinson] = React.useState(false);

  const stressBands = React.useMemo(
    () => computeStressBands(series),
    [series]
  );

  const hasPrimaryVol = React.useMemo(
    () =>
      series.filter(
        (pt) =>
          typeof pt.vol_primary === "number" && Number.isFinite(pt.vol_primary)
      ).length >= 5,
    [series]
  );

  const hasParkinsonData = React.useMemo(
    () =>
      series.some(
        (pt) =>
          typeof pt.parkinson_vol === "number" &&
          Number.isFinite(pt.parkinson_vol)
      ),
    [series]
  );

  const priceChartConfig: ChartConfig = {
    close: {
      label: "Cours ajusté",
      color: "var(--chart-1)",
    },
  };

  const volChartConfig: ChartConfig = {
    vol_primary: {
      label: `Volatilité ${windowSize}J`,
      color: "var(--chart-1)",
    },
    vol_60d: {
      label: "Tendance 60J",
      color: "var(--chart-2)",
    },
    parkinson_vol: {
      label: `Parkinson ${windowSize}J`,
      color: "var(--chart-3)",
    },
  };

  return (
    <Card className="border-border/80 shadow-xs">
      <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3 pb-3">
        <div>
          <CardTitle className="text-sm font-semibold text-foreground">
            Évolution du cours ajusté et de la volatilité
          </CardTitle>
          <p className="text-xs text-muted-foreground">
            <span className="mono-num font-medium text-foreground">
              {symbol}
            </span>{" "}
            · <span className="mono-num">{tradingDays}</span> séances · Fenêtre{" "}
            <span className="mono-num">{windowSize}J</span>
            {stressBands.length > 0 && (
              <span className="ml-2 inline-flex items-center gap-1 text-rose-500">
                <span className="inline-block h-2 w-2 rounded-xs bg-rose-500/50" />
                Zones Stress (P90+)
              </span>
            )}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-xs">
          {/* Legend pills */}
          <div className="flex flex-wrap items-center gap-3 text-muted-foreground">
            <span className="inline-flex items-center gap-1.5">
              <span
                className="h-0.5 w-3.5 rounded-full"
                style={{ backgroundColor: "var(--chart-1)" }}
              />
              Vol. {windowSize}J
            </span>
            {windowSize !== 60 && (
              <span className="inline-flex items-center gap-1.5">
                <span
                  className="h-0.5 w-3.5 border-t-2 border-dashed"
                  style={{ borderColor: "var(--chart-2)" }}
                />
                Tendance 60J
              </span>
            )}
            {showParkinson && hasParkinsonData && (
              <span className="inline-flex items-center gap-1.5">
                <span
                  className="h-0.5 w-3.5 rounded-full"
                  style={{ backgroundColor: "var(--chart-3)" }}
                />
                Parkinson {windowSize}J
              </span>
            )}
          </div>

          {/* Parkinson Switch */}
          <div className="flex items-center gap-2 rounded-md border border-border bg-muted/30 px-2.5 py-1">
            <Switch
              id="parkinson-toggle"
              checked={showParkinson && hasParkinsonData}
              onCheckedChange={setShowParkinson}
              disabled={!hasParkinsonData}
            />
            <label
              htmlFor="parkinson-toggle"
              className="cursor-pointer select-none text-xs font-medium text-foreground"
            >
              Volatilité de Parkinson (High-Low)
            </label>
          </div>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        {series.length === 0 ? (
          <div className="flex h-[320px] items-center justify-center rounded-md border border-dashed border-border/80 bg-muted/20 text-xs text-muted-foreground">
            Aucune série temporelle disponible pour cette sélection.
          </div>
        ) : (
          <>
            {/* Top Panel: Adjusted Close Price + Stress Bands */}
            <div>
              <p className="mb-1 text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
                Cours ajusté ({currency})
              </p>
              <ChartContainer
                config={priceChartConfig}
                className="aspect-auto h-[210px] w-full"
              >
                <AreaChart
                  data={series}
                  syncId="volatility-desk-price-vol"
                  margin={{ top: 8, right: 16, left: 0, bottom: 0 }}
                >
                  <defs>
                    <linearGradient
                      id="priceAreaFill"
                      x1="0"
                      y1="0"
                      x2="0"
                      y2="1"
                    >
                      <stop
                        offset="5%"
                        stopColor="var(--chart-1)"
                        stopOpacity={0.28}
                      />
                      <stop
                        offset="95%"
                        stopColor="var(--chart-1)"
                        stopOpacity={0.02}
                      />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="date"
                    tickFormatter={formatDateAxis}
                    minTickGap={40}
                    tickLine={false}
                    axisLine={false}
                    className="mono-num text-[11px]"
                  />
                  <YAxis
                    domain={["auto", "auto"]}
                    tickFormatter={(v: number) => formatNumber(v, 1)}
                    tickLine={false}
                    axisLine={false}
                    width={52}
                    className="mono-num text-[11px]"
                  />
                  {stressBands.map((band, idx) => (
                    <ReferenceArea
                      key={`${band.x1}-${band.x2}-${idx}`}
                      x1={band.x1}
                      x2={band.x2}
                      fill="var(--chart-5)"
                      fillOpacity={0.14}
                      strokeOpacity={0}
                    />
                  ))}
                  <ChartTooltip
                    content={({ active, payload }) => {
                      if (!active || !payload?.length) return null;
                      const pt = payload[0]?.payload as
                        | VolatilityPoint
                        | undefined;
                      if (!pt) return null;
                      return (
                        <div className="min-w-[185px] rounded-lg border border-border/60 bg-background/95 p-2.5 text-xs shadow-xl">
                          <div className="mb-1 flex items-center justify-between gap-2">
                            <span className="mono-num font-semibold text-foreground">
                              {formatDateShort(pt.date)}
                            </span>
                            {pt.is_stress && (
                              <span className="rounded bg-rose-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-rose-500">
                                Stress
                              </span>
                            )}
                          </div>
                          <div className="flex justify-between gap-4">
                            <span className="text-muted-foreground">
                              Cours ajusté
                            </span>
                            <span className="mono-num font-medium text-foreground">
                              {formatPrice(pt.close, currency)}
                            </span>
                          </div>
                          <div className="flex justify-between gap-4">
                            <span className="text-muted-foreground">
                              Rendement j.
                            </span>
                            <span className="mono-num font-medium text-foreground">
                              {formatPct(pt.log_return, 2, true)}
                            </span>
                          </div>
                        </div>
                      );
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="close"
                    name="Cours ajusté"
                    stroke="var(--chart-1)"
                    strokeWidth={1.75}
                    fill="url(#priceAreaFill)"
                  />
                </AreaChart>
              </ChartContainer>
            </div>

            {/* Bottom Panel: Rolling Volatility + 60D Trend + Parkinson + P50/P90 */}
            <div>
              <p className="mb-1 text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
                Volatilité réalisée annualisée ({windowSize}J)
              </p>
              {!hasPrimaryVol ? (
                <div className="flex h-[240px] items-center justify-center rounded-md border border-dashed border-border/80 bg-muted/20 px-6 text-center text-xs text-muted-foreground">
                  Historique insuffisant pour calculer une volatilité glissante
                  sur cette fenêtre (par exemple, la source EODHD Free Starter
                  est limitée à 1 an pour une fenêtre de 252J).
                </div>
              ) : (
                <ChartContainer
                  config={volChartConfig}
                  className="aspect-auto h-[250px] w-full"
                >
                  <ComposedChart
                    data={series}
                    syncId="volatility-desk-price-vol"
                    margin={{ top: 10, right: 16, left: 0, bottom: 0 }}
                  >
                    <defs>
                      <linearGradient
                        id="volAreaFill"
                        x1="0"
                        y1="0"
                        x2="0"
                        y2="1"
                      >
                        <stop
                          offset="5%"
                          stopColor="var(--chart-1)"
                          stopOpacity={0.2}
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
                      minTickGap={40}
                      tickLine={false}
                      axisLine={false}
                      className="mono-num text-[11px]"
                    />
                    <YAxis
                      tickFormatter={(v: number) => formatPct(v, 0)}
                      tickLine={false}
                      axisLine={false}
                      width={52}
                      className="mono-num text-[11px]"
                    />
                    {distribution.p50 !== null && (
                      <ReferenceLine
                        y={distribution.p50}
                        stroke="var(--muted-foreground)"
                        strokeDasharray="4 4"
                        strokeOpacity={0.7}
                        label={{
                          value: `P50 (${formatPct(distribution.p50)})`,
                          position: "insideBottomLeft",
                          fill: "var(--muted-foreground)",
                          fontSize: 10,
                        }}
                      />
                    )}
                    {distribution.p90 !== null && (
                      <ReferenceLine
                        y={distribution.p90}
                        stroke="var(--chart-5)"
                        strokeDasharray="4 4"
                        strokeOpacity={0.85}
                        label={{
                          value: `P90 Stress (${formatPct(distribution.p90)})`,
                          position: "insideTopRight",
                          fill: "var(--chart-5)",
                          fontSize: 10,
                        }}
                      />
                    )}
                    <ChartTooltip
                      content={({ active, payload }) => {
                        if (!active || !payload?.length) return null;
                        const pt = payload[0]?.payload as
                          | VolatilityPoint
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
                                  Volatilité {windowSize}J
                                </span>
                                <span className="mono-num font-semibold text-foreground">
                                  {formatPct(pt.vol_primary)}
                                </span>
                              </div>
                              {windowSize !== 60 && (
                                <div className="flex justify-between gap-4">
                                  <span className="text-muted-foreground">
                                    Tendance 60J
                                  </span>
                                  <span className="mono-num font-medium text-foreground">
                                    {formatPct(pt.vol_60d)}
                                  </span>
                                </div>
                              )}
                              {showParkinson && hasParkinsonData && (
                                <div className="flex justify-between gap-4">
                                  <span className="text-muted-foreground">
                                    Parkinson {windowSize}J
                                  </span>
                                  <span className="mono-num font-medium text-emerald-500">
                                    {formatPct(pt.parkinson_vol)}
                                  </span>
                                </div>
                              )}
                            </div>
                          </div>
                        );
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="vol_primary"
                      name={`Volatilité ${windowSize}J`}
                      stroke="var(--chart-1)"
                      strokeWidth={2}
                      fill="url(#volAreaFill)"
                      dot={false}
                      connectNulls={false}
                    />
                    {windowSize !== 60 && (
                      <Line
                        type="monotone"
                        dataKey="vol_60d"
                        name="Tendance 60J"
                        stroke="var(--chart-2)"
                        strokeDasharray="4 3"
                        strokeWidth={1.5}
                        dot={false}
                        connectNulls={false}
                      />
                    )}
                    {showParkinson && hasParkinsonData && (
                      <Line
                        type="monotone"
                        dataKey="parkinson_vol"
                        name={`Parkinson ${windowSize}J`}
                        stroke="var(--chart-3)"
                        strokeWidth={1.75}
                        dot={false}
                        connectNulls={false}
                      />
                    )}
                  </ComposedChart>
                </ChartContainer>
              )}
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
