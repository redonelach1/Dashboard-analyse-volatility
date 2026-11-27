import type {
  AuditWindowParam,
  BenchmarkParam,
  HealthResponse,
  PeriodParam,
  SourceComparisonResponse,
  SourceParam,
  TickersResponse,
  VolatilityResponse,
  WindowParam,
} from "@/types/volatility";

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
).replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export function isAbortError(error: unknown): boolean {
  if (error instanceof DOMException && error.name === "AbortError") {
    return true;
  }
  if (error instanceof Error && error.name === "AbortError") {
    return true;
  }
  return false;
}

async function parseErrorDetail(res: Response): Promise<string> {
  try {
    const body = (await res.json()) as {
      detail?: string | Array<{ msg?: string; loc?: Array<string | number> }>;
    };
    if (typeof body.detail === "string" && body.detail.trim().length > 0) {
      return body.detail;
    }
    if (Array.isArray(body.detail) && body.detail.length > 0) {
      const first = body.detail[0];
      const msg = first?.msg ? first.msg : "Paramètre de requête invalide.";
      return `Paramètre invalide : ${msg}`;
    }
  } catch {
    // Ignore JSON parse failures on non-JSON error bodies
  }
  if (res.status === 404) {
    return "Instrument introuvable ou aucune donnée de marché disponible.";
  }
  if (res.status === 422) {
    return "Paramètres de requête invalides.";
  }
  return `Erreur serveur (${res.status}) lors du chargement des données.`;
}

async function requestJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: "GET",
      cache: "no-store",
      signal,
      headers: {
        Accept: "application/json",
      },
    });
  } catch (error) {
    if (isAbortError(error)) {
      throw error;
    }
    throw new ApiError(
      0,
      "Impossible de joindre l'API Volatility Desk. Vérifiez que le serveur backend est démarré."
    );
  }

  if (!response.ok) {
    const detail = await parseErrorDetail(response);
    throw new ApiError(response.status, detail);
  }

  return (await response.json()) as T;
}

export function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/v1/health", signal);
}

export function fetchTickers(signal?: AbortSignal): Promise<TickersResponse> {
  return requestJson<TickersResponse>("/api/v1/tickers", signal);
}

export function fetchVolatility(
  params: {
    symbol: string;
    period: PeriodParam;
    window: WindowParam;
    source: SourceParam;
    benchmark: BenchmarkParam;
  },
  signal?: AbortSignal
): Promise<VolatilityResponse> {
  const query = new URLSearchParams({
    period: params.period,
    window: String(params.window),
    source: params.source,
    benchmark: params.benchmark,
  });
  return requestJson<VolatilityResponse>(
    `/api/v1/volatility/${encodeURIComponent(params.symbol)}?${query.toString()}`,
    signal
  );
}

export function fetchCompareSources(
  params: {
    symbol: string;
    window: AuditWindowParam;
  },
  signal?: AbortSignal
): Promise<SourceComparisonResponse> {
  const query = new URLSearchParams({
    window: String(params.window),
  });
  return requestJson<SourceComparisonResponse>(
    `/api/v1/compare-sources/${encodeURIComponent(params.symbol)}?${query.toString()}`,
    signal
  );
}
