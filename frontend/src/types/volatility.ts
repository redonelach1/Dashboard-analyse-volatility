export type PeriodParam = "6m" | "1y" | "3y" | "5y";
export type WindowParam = 20 | 60 | 252;
export type AuditWindowParam = 20 | 60;
export type SourceParam = "yahoo" | "eodhd";
export type BenchmarkParam = "^STOXX50E" | "^GDAXI" | "none";

export type DataStatus = "live" | "cache" | "snapshot";
export type VolatilityRegime = "Calm" | "Normal" | "Elevated" | "Stress";
export type TermTrend = "Expanding" | "Compressing" | "Stable";
export type DiscrepancyFlag = "Adjustment/Dividend Delta" | "Rounding/Feed Spread";

export interface HealthResponse {
  status: "ok";
  service: string;
  eodhd_configured: boolean;
  cached_tickers: string[];
  snapshot_tickers: Record<string, string[]>;
  latest_snapshot_at: string | null;
}

export interface TickerInfo {
  symbol: string;
  eodhd_symbol: string | null;
  name: string;
  sector: string;
  currency: string;
  kind: "equity" | "benchmark";
  is_default: boolean;
}

export interface TickersResponse {
  equities: TickerInfo[];
  benchmarks: TickerInfo[];
}

export interface VolatilityMeta {
  symbol: string;
  name: string;
  sector: string;
  currency: string;
  source: SourceParam;
  data_status: DataStatus;
  as_of_date: string;
  period: PeriodParam;
  effective_period: PeriodParam;
  window: WindowParam;
  benchmark: BenchmarkParam;
  trading_days: number;
  notice: string | null;
}

export interface VolatilityKPIs {
  current_vol: number | null;
  current_parkinson_vol: number | null;
  vol_20d: number | null;
  vol_60d: number | null;
  vol_252d: number | null;
  percentile: number;
  z_score: number | null;
  regime: VolatilityRegime;
  term_ratio: number | null;
  term_trend: TermTrend | null;
  vol_1m_change: number | null;
  max_drawdown: number | null;
  relative_vol: number | null;
  beta_60d: number | null;
  hist_min: number | null;
  hist_median: number | null;
  hist_max: number | null;
  current_drawdown: number | null;
}

export interface VolatilityPoint {
  date: string; // YYYY-MM-DD
  close: number;
  log_return: number | null;
  vol_primary: number | null;
  vol_20d: number | null;
  vol_60d: number | null;
  vol_252d: number | null;
  parkinson_vol: number | null;
  drawdown: number;
  bench_vol: number | null;
  relative_vol: number | null;
  beta_60d: number | null;
  is_stress: boolean;
}

export interface DistributionBin {
  bin_start: number;
  bin_end: number;
  count: number;
  regime: VolatilityRegime;
}

export interface VolatilityDistribution {
  p25: number | null;
  p50: number | null;
  p75: number | null;
  p90: number | null;
  current_value: number | null;
  bins: DistributionBin[];
}

export interface VolatilityResponse {
  meta: VolatilityMeta;
  kpis: VolatilityKPIs;
  summary_text: string;
  series: VolatilityPoint[];
  distribution: VolatilityDistribution;
}

export interface ComparisonMeta {
  symbol: string;
  yahoo_symbol: string;
  eodhd_symbol: string;
  yahoo_status: DataStatus;
  eodhd_status: DataStatus;
  window: AuditWindowParam;
  overlap_start: string;
  overlap_end: string;
  scope_note: string;
}

export interface ComparisonAudit {
  shared_days: number;
  yahoo_only_dates: string[];
  eodhd_only_dates: string[];
  mean_abs_close_diff_bps: number;
  max_abs_close_diff_bps: number;
  return_correlation: number;
  current_vol_diff_pp: number | null;
  vol_rmse_pp: number | null;
}

export interface ComparisonPoint {
  date: string;
  yahoo_close: number;
  eodhd_close: number;
  close_diff_bps: number;
  yahoo_vol: number | null;
  eodhd_vol: number | null;
  vol_diff_pp: number | null;
}

export interface DiscrepancyItem {
  date: string;
  yahoo_close: number;
  eodhd_close: number;
  close_diff_bps: number;
  flag: DiscrepancyFlag;
}

export interface SourceComparisonResponse {
  comparison_available: boolean;
  reason: string | null;
  meta: ComparisonMeta | null;
  audit: ComparisonAudit | null;
  series: ComparisonPoint[];
  top_discrepancies: DiscrepancyItem[];
}
