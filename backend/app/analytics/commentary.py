"""Deterministic two-sentence French portfolio manager volatility commentary."""

from __future__ import annotations

import math

_PERIOD_FR: dict[str, str] = {
    "6m": "6 mois",
    "1y": "1 an",
    "3y": "3 ans",
    "5y": "5 ans",
}

_REGIME_FR: dict[str, str] = {
    "Calm": "Calme",
    "Normal": "Normal",
    "Elevated": "Élevé",
    "Stress": "Stress",
}

_TERM_TREND_FR: dict[str, str] = {
    "Expanding": "en expansion",
    "Compressing": "en compression",
    "Stable": "stable",
}

_BENCHMARK_FR: dict[str, str] = {
    "^STOXX50E": "EURO STOXX 50",
    "^GDAXI": "DAX",
}


def _format_percentile_fr(percentile: float) -> str:
    pct_int = max(0, min(100, round(percentile)))
    if pct_int == 1:
        return "1er"
    return f"{pct_int}e"


def _format_z_score_fr(z_score: float | None) -> str:
    if z_score is None or not math.isfinite(z_score):
        return "écart-type indisponible"
    sign = "+" if z_score >= 0.0 else ""
    return f"{sign}{z_score:.2f}σ par rapport à la moyenne"


def generate_pm_commentary(
    *,
    stock_name: str,
    window: int,
    period: str,
    current_vol: float | None,
    percentile: float,
    z_score: float | None,
    regime: str,
    term_ratio: float | None,
    term_trend: str | None,
    relative_vol: float | None,
    benchmark: str,
    max_drawdown: float | None,
) -> str:
    """Return a deterministic two-sentence French risk brief for equity PMs."""
    period_fr = _PERIOD_FR.get(period, period)
    regime_fr = _REGIME_FR.get(regime, "Normal")
    clean_name = stock_name.strip() or "le titre"

    if current_vol is not None and math.isfinite(current_vol):
        pct_str = _format_percentile_fr(percentile)
        z_str = _format_z_score_fr(z_score)
        sentence_1 = (
            f"La volatilité réalisée {window}J de {clean_name} s'établit à "
            f"{current_vol * 100.0:.1f} % ({pct_str} percentile sur {period_fr}, {z_str}), "
            f"plaçant le titre en régime {regime_fr}."
        )
    else:
        sentence_1 = (
            f"L'historique disponible pour {clean_name} sur {period_fr} est insuffisant "
            f"pour estimer la volatilité réalisée sur {window} séances."
        )

    bench_label = _BENCHMARK_FR.get(benchmark)
    has_term = (
        term_ratio is not None
        and math.isfinite(term_ratio)
        and term_trend in _TERM_TREND_FR
    )
    has_rel = (
        relative_vol is not None
        and math.isfinite(relative_vol)
        and bench_label is not None
    )
    dd_str = (
        f"{max_drawdown * 100.0:.1f} %"
        if max_drawdown is not None and math.isfinite(max_drawdown)
        else "indisponible"
    )

    if has_term and has_rel:
        assert term_trend is not None
        assert term_ratio is not None
        assert relative_vol is not None
        assert bench_label is not None
        trend_fr = _TERM_TREND_FR[term_trend]
        sentence_2 = (
            f"La structure par terme ({trend_fr}, ratio 20J/60J à {term_ratio:.2f}) "
            f"s'accompagne d'une volatilité relative de {relative_vol:.2f}x face à "
            f"l'indice {bench_label}."
        )
    elif has_term:
        assert term_trend is not None
        assert term_ratio is not None
        trend_fr = _TERM_TREND_FR[term_trend]
        sentence_2 = (
            f"La structure par terme ressort {trend_fr} avec un ratio 20J/60J de "
            f"{term_ratio:.2f}, pour un repli maximal de {dd_str} sur la période."
        )
    elif has_rel:
        assert relative_vol is not None
        assert bench_label is not None
        sentence_2 = (
            f"La volatilité relative atteint {relative_vol:.2f}x face à l'indice "
            f"{bench_label}, avec un repli maximal de {dd_str} sur la période."
        )
    else:
        sentence_2 = (
            f"Le repli maximal observé sur la période s'élève à {dd_str}, sans ratio "
            "de structure par terme ni volatilité relative calculable."
        )

    return f"{sentence_1} {sentence_2}"
