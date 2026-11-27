import type {
  BenchmarkParam,
  DataStatus,
  DiscrepancyFlag,
  PeriodParam,
  TermTrend,
  VolatilityRegime,
} from "@/types/volatility";

const FR_DATE_SHORT = new Intl.DateTimeFormat("fr-FR", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

const FR_DATE_AXIS = new Intl.DateTimeFormat("fr-FR", {
  month: "short",
  year: "2-digit",
  timeZone: "UTC",
});

function isValidNumber(value: number | null | undefined): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function formatFrenchNumber(
  value: number,
  decimals: number,
  signed = false
): string {
  const formatter = new Intl.NumberFormat("fr-FR", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  const zeroFormatted = formatter.format(0);
  const formatted = formatter.format(Math.abs(value));
  if (formatted === zeroFormatted) {
    return zeroFormatted;
  }
  if (value < 0) {
    return `-${formatted}`;
  }
  if (signed && value > 0) {
    return `+${formatted}`;
  }
  return formatted;
}

export function formatPct(
  value: number | null | undefined,
  decimals = 1,
  signed = false
): string {
  if (!isValidNumber(value)) return "—";
  return `${formatFrenchNumber(value * 100, decimals, signed)} %`;
}

export function formatPp(
  value: number | null | undefined,
  decimals = 2,
  signed = true
): string {
  if (!isValidNumber(value)) return "—";
  return `${formatFrenchNumber(value, decimals, signed)} pp`;
}

export function formatBps(
  value: number | null | undefined,
  decimals = 1,
  signed = false
): string {
  if (!isValidNumber(value)) return "—";
  return `${formatFrenchNumber(value, decimals, signed)} bps`;
}

export function formatMultiple(
  value: number | null | undefined,
  decimals = 2
): string {
  if (!isValidNumber(value)) return "—";
  return `${formatFrenchNumber(value, decimals, false)}×`;
}

export function formatNumber(
  value: number | null | undefined,
  decimals = 2,
  signed = false
): string {
  if (!isValidNumber(value)) return "—";
  return formatFrenchNumber(value, decimals, signed);
}

export function formatZScore(
  value: number | null | undefined,
  decimals = 2
): string {
  if (!isValidNumber(value)) return "—";
  return `${formatFrenchNumber(value, decimals, true)}σ`;
}

export function formatPercentile(value: number | null | undefined): string {
  if (!isValidNumber(value)) return "—";
  const rounded = Math.round(value);
  return rounded === 1 ? "1er pct" : `${rounded}e pct`;
}

export function formatCorrelation(value: number | null | undefined): string {
  if (!isValidNumber(value)) return "—";
  return formatFrenchNumber(value, 4, false);
}

export function formatPrice(
  value: number | null | undefined,
  currency = "EUR"
): string {
  if (!isValidNumber(value)) return "—";
  const formatted = formatFrenchNumber(value, 2, false);
  if (currency === "EUR") return `${formatted} €`;
  if (currency === "USD") return `${formatted} $`;
  if (currency === "GBP") return `${formatted} £`;
  return `${formatted} ${currency}`;
}

export function formatDateShort(isoDate: string | null | undefined): string {
  if (!isoDate) return "—";
  const parsed = new Date(`${isoDate}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return FR_DATE_SHORT.format(parsed);
}

export function formatDateAxis(isoDate: string): string {
  const parsed = new Date(`${isoDate}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return FR_DATE_AXIS.format(parsed);
}

export const REGIME_META: Record<
  VolatilityRegime,
  { label: string; badgeClass: string; colorHex: string }
> = {
  Calm: {
    label: "Calme",
    badgeClass:
      "bg-emerald-500/15 text-emerald-700 border-emerald-500/30 dark:text-emerald-300",
    colorHex: "#10b981",
  },
  Normal: {
    label: "Normal",
    badgeClass:
      "bg-sky-500/15 text-sky-700 border-sky-500/30 dark:text-sky-300",
    colorHex: "#0ea5e9",
  },
  Elevated: {
    label: "Élevé",
    badgeClass:
      "bg-amber-500/15 text-amber-700 border-amber-500/30 dark:text-amber-300",
    colorHex: "#f59e0b",
  },
  Stress: {
    label: "Stress",
    badgeClass:
      "bg-rose-500/15 text-rose-700 border-rose-500/30 dark:text-rose-300",
    colorHex: "#f43f5e",
  },
};

export const TERM_TREND_META: Record<
  TermTrend,
  { label: string; badgeClass: string }
> = {
  Expanding: {
    label: "En expansion",
    badgeClass:
      "bg-amber-500/15 text-amber-700 border-amber-500/30 dark:text-amber-300",
  },
  Compressing: {
    label: "En compression",
    badgeClass:
      "bg-emerald-500/15 text-emerald-700 border-emerald-500/30 dark:text-emerald-300",
  },
  Stable: {
    label: "Stable",
    badgeClass:
      "bg-slate-500/15 text-slate-700 border-slate-500/30 dark:text-slate-300",
  },
};

export const DATA_STATUS_META: Record<
  DataStatus,
  { label: string; dotClass: string; badgeClass: string }
> = {
  live: {
    label: "Temps réel",
    dotClass: "bg-emerald-500",
    badgeClass:
      "bg-emerald-500/10 text-emerald-700 border-emerald-500/30 dark:text-emerald-300",
  },
  cache: {
    label: "Cache",
    dotClass: "bg-sky-500",
    badgeClass:
      "bg-sky-500/10 text-sky-700 border-sky-500/30 dark:text-sky-300",
  },
  snapshot: {
    label: "Snapshot",
    dotClass: "bg-amber-500",
    badgeClass:
      "bg-amber-500/10 text-amber-700 border-amber-500/30 dark:text-amber-300",
  },
};

export const DISCREPANCY_FLAG_META: Record<
  DiscrepancyFlag,
  { label: string; badgeClass: string }
> = {
  "Adjustment/Dividend Delta": {
    label: "Écart d'ajustement / dividende",
    badgeClass:
      "bg-amber-500/15 text-amber-700 border-amber-500/30 dark:text-amber-300",
  },
  "Rounding/Feed Spread": {
    label: "Écart d'arrondi / flux",
    badgeClass:
      "bg-slate-500/15 text-slate-700 border-slate-500/30 dark:text-slate-300",
  },
};

export const PERIOD_LABELS: Record<PeriodParam, string> = {
  "6m": "6M",
  "1y": "1A",
  "3y": "3A",
  "5y": "5A",
};

export const BENCHMARK_LABELS: Record<BenchmarkParam, string> = {
  "^STOXX50E": "EURO STOXX 50",
  "^GDAXI": "DAX",
  none: "Aucun",
};

const FALLBACK_REGIME_META = {
  label: "Indéterminé",
  badgeClass:
    "bg-slate-500/15 text-slate-700 border-slate-500/30 dark:text-slate-300",
  colorHex: "#64748b",
};

const FALLBACK_TERM_TREND_META = {
  label: "Indéterminé",
  badgeClass:
    "bg-slate-500/15 text-slate-700 border-slate-500/30 dark:text-slate-300",
};

const FALLBACK_DATA_STATUS_META = {
  label: "Inconnu",
  dotClass: "bg-slate-500",
  badgeClass:
    "bg-slate-500/10 text-slate-700 border-slate-500/30 dark:text-slate-300",
};

const FALLBACK_DISCREPANCY_FLAG_META = {
  label: "Écart non classifié",
  badgeClass:
    "bg-slate-500/15 text-slate-700 border-slate-500/30 dark:text-slate-300",
};

export function getRegimeMeta(regime: string | null | undefined): {
  label: string;
  badgeClass: string;
  colorHex: string;
} {
  if (regime && Object.prototype.hasOwnProperty.call(REGIME_META, regime)) {
    return REGIME_META[regime as VolatilityRegime];
  }
  return FALLBACK_REGIME_META;
}

export function getTermTrendMeta(trend: string | null | undefined): {
  label: string;
  badgeClass: string;
} {
  if (trend && Object.prototype.hasOwnProperty.call(TERM_TREND_META, trend)) {
    return TERM_TREND_META[trend as TermTrend];
  }
  return FALLBACK_TERM_TREND_META;
}

export function getDataStatusMeta(status: string | null | undefined): {
  label: string;
  dotClass: string;
  badgeClass: string;
} {
  if (
    status &&
    Object.prototype.hasOwnProperty.call(DATA_STATUS_META, status)
  ) {
    return DATA_STATUS_META[status as DataStatus];
  }
  return FALLBACK_DATA_STATUS_META;
}

export function getDiscrepancyFlagMeta(flag: string | null | undefined): {
  label: string;
  badgeClass: string;
} {
  if (
    flag &&
    Object.prototype.hasOwnProperty.call(DISCREPANCY_FLAG_META, flag)
  ) {
    return DISCREPANCY_FLAG_META[flag as DiscrepancyFlag];
  }
  return FALLBACK_DISCREPANCY_FLAG_META;
}
