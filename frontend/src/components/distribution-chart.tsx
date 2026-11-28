"use client";

import * as React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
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
import { formatPct, getRegimeMeta } from "@/lib/format";
import type {
  DistributionBin,
  VolatilityDistribution,
  WindowParam,
} from "@/types/volatility";

interface DistributionChartProps {
  windowSize: WindowParam;
  distribution: VolatilityDistribution;
}

interface ChartBin extends DistributionBin {
  binKey: string;
  binLabel: string;
}

function findBinKey(bins: ChartBin[], value: number | null): string | null {
  if (value === null || !Number.isFinite(value) || bins.length === 0) {
    return null;
  }

  for (const bin of bins) {
    if (value >= bin.bin_start && value <= bin.bin_end) {
      return bin.binKey;
    }
  }

  let closest = bins[0];
  let bestDist = Infinity;
  for (const bin of bins) {
    const mid = (bin.bin_start + bin.bin_end) / 2;
    const dist = Math.abs(mid - value);
    if (dist < bestDist) {
      bestDist = dist;
      closest = bin;
    }
  }
  return closest.binKey;
}

export function DistributionChart({
  windowSize,
  distribution,
}: DistributionChartProps) {
  const chartBins = React.useMemo<ChartBin[]>(
    () =>
      distribution.bins.map((bin, idx) => ({
        ...bin,
        binKey: `${idx}-${bin.bin_start.toFixed(6)}`,
        binLabel: formatPct(bin.bin_start, 0),
      })),
    [distribution.bins]
  );

  const p25Key = React.useMemo(
    () => findBinKey(chartBins, distribution.p25),
    [chartBins, distribution.p25]
  );
  const p75Key = React.useMemo(
    () => findBinKey(chartBins, distribution.p75),
    [chartBins, distribution.p75]
  );
  const todayKey = React.useMemo(
    () => findBinKey(chartBins, distribution.current_value),
    [chartBins, distribution.current_value]
  );

  const chartConfig: ChartConfig = {
    count: {
      label: "Séances",
      color: "var(--chart-1)",
    },
  };

  return (
    <Card className="border-border/80 shadow-xs">
      <CardHeader className="pb-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="text-sm font-semibold text-foreground">
              Distribution historique de la volatilité ({windowSize}J)
            </CardTitle>
            <p className="text-xs text-muted-foreground">
              Répartition par régime et zone interquartile P25–P75
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
            {(["Calm", "Normal", "Elevated", "Stress"] as const).map(
              (regime) => {
                const regimeMeta = getRegimeMeta(regime);
                return (
                  <span
                    key={regime}
                    className="inline-flex items-center gap-1"
                  >
                    <span
                      className="h-2 w-2 rounded-xs"
                      style={{ backgroundColor: regimeMeta.colorHex }}
                    />
                    {regimeMeta.label}
                  </span>
                );
              }
            )}
          </div>
        </div>
      </CardHeader>

      <CardContent>
        {chartBins.length <= 1 ? (
          <div className="flex h-[260px] items-center justify-center rounded-md border border-dashed border-border/80 bg-muted/20 px-6 text-center text-xs text-muted-foreground">
            Distribution indisponible (nombre de séances valides insuffisant sur
            la fenêtre {windowSize}J — la source EODHD Free Starter est limitée à
            ~1 an).
          </div>
        ) : (
          <ChartContainer
            config={chartConfig}
            className="aspect-auto h-[260px] w-full"
          >
            <BarChart
              data={chartBins}
              margin={{ top: 24, right: 12, left: 0, bottom: 0 }}
            >
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis
                dataKey="binKey"
                tickFormatter={(val: string) => {
                  const found = chartBins.find((b) => b.binKey === val);
                  return found ? found.binLabel : val;
                }}
                interval="preserveStartEnd"
                minTickGap={22}
                tickLine={false}
                axisLine={false}
                className="mono-num text-[11px]"
              />
              <YAxis
                allowDecimals={false}
                tickLine={false}
                axisLine={false}
                width={38}
                className="mono-num text-[11px]"
              />
              {p25Key && p75Key && p25Key !== p75Key && (
                <ReferenceArea
                  x1={p25Key}
                  x2={p75Key}
                  fill="var(--chart-1)"
                  fillOpacity={0.1}
                  strokeOpacity={0}
                />
              )}
              {todayKey && (
                <ReferenceLine
                  x={todayKey}
                  stroke="var(--foreground)"
                  strokeWidth={2}
                  label={{
                    value: "Aujourd'hui",
                    position: "top",
                    fill: "var(--foreground)",
                    fontSize: 11,
                    fontWeight: 600,
                  }}
                />
              )}
              <ChartTooltip
                content={({ active, payload }) => {
                  if (!active || !payload?.length) return null;
                  const bin = payload[0]?.payload as ChartBin | undefined;
                  if (!bin) return null;
                  const meta = getRegimeMeta(bin.regime);
                  return (
                    <div className="min-w-[190px] rounded-lg border border-border/60 bg-background/95 p-2.5 text-xs shadow-xl">
                      <p className="mono-num mb-1.5 font-semibold text-foreground">
                        [{formatPct(bin.bin_start)} – {formatPct(bin.bin_end)}]
                      </p>
                      <div className="space-y-1">
                        <div className="flex justify-between gap-4">
                          <span className="text-muted-foreground">Séances</span>
                          <span className="mono-num font-semibold text-foreground">
                            {bin.count}
                          </span>
                        </div>
                        <div className="flex justify-between gap-4">
                          <span className="text-muted-foreground">Régime</span>
                          <span
                            className="font-semibold"
                            style={{ color: meta.colorHex }}
                          >
                            {meta.label}
                          </span>
                        </div>
                      </div>
                    </div>
                  );
                }}
              />
              <Bar dataKey="count" name="Séances" radius={[3, 3, 0, 0]}>
                {chartBins.map((bin) => (
                  <Cell
                    key={bin.binKey}
                    fill={getRegimeMeta(bin.regime).colorHex}
                    fillOpacity={0.85}
                  />
                ))}
              </Bar>
            </BarChart>
          </ChartContainer>
        )}
      </CardContent>
    </Card>
  );
}
