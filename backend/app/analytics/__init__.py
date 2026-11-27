"""Pure quantitative volatility, reconciliation, and French commentary analytics."""

from app.analytics.commentary import generate_pm_commentary
from app.analytics.reconciliation import compute_source_comparison
from app.analytics.volatility import (
    classify_regime,
    compute_log_returns,
    compute_parkinson_vol,
    compute_realized_vol,
    compute_term_structure,
    compute_volatility_analysis,
)

__all__ = [
    "classify_regime",
    "compute_log_returns",
    "compute_parkinson_vol",
    "compute_realized_vol",
    "compute_source_comparison",
    "compute_term_structure",
    "compute_volatility_analysis",
    "generate_pm_commentary",
]
