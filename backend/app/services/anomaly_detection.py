"""Simple, explainable anomaly detection — rolling mean/stddev and median
absolute deviation (MAD). Deliberately not a black-box ML model: every flagged
anomaly ships the exact numbers and formula that produced it.

For a daily series, the most recent point is compared against the trailing
`window` days (excluding itself):
  - z-score      = (latest - mean) / stddev            , flagged if |z| > z_threshold
  - modified z   = 0.6745 * (latest - median) / MAD     , flagged if |mz| > mad_threshold
    (0.6745 is the standard constant that makes the modified z-score
    comparable to a normal z-score; MAD-based detection is more robust to a
    single prior outlier skewing the mean/stddev method)
A point is reported as anomalous if either method flags it.
"""

import statistics
from dataclasses import dataclass
from datetime import date

Z_THRESHOLD = 2.5
MAD_THRESHOLD = 3.5


@dataclass
class AnomalyResult:
    metric: str
    date: date
    observed_value: float
    expected_low: float
    expected_high: float
    difference: float
    method: str  # "zscore" | "mad" | "zscore+mad"
    formula: str


def _mad(values: list[float], median: float) -> float:
    deviations = [abs(v - median) for v in values]
    return statistics.median(deviations) if deviations else 0.0


def detect_anomaly(metric: str, series: list[tuple[date, float]], window: int = 14) -> AnomalyResult | None:
    if len(series) < window + 1:
        return None

    ordered = sorted(series, key=lambda p: p[0])
    latest_date, latest_value = ordered[-1]
    history = [v for _, v in ordered[-(window + 1):-1]]

    mean = statistics.mean(history)
    stddev = statistics.stdev(history) if len(history) > 1 else 0.0
    median = statistics.median(history)
    mad = _mad(history, median)

    flagged_by = []

    if stddev > 0:
        z = (latest_value - mean) / stddev
        if abs(z) > Z_THRESHOLD:
            flagged_by.append("zscore")
    elif latest_value != mean:
        # zero historical variance: any deviation at all is notable, since the metric
        # has never moved before — can't compute a ratio against a zero stddev.
        z = float("inf") if latest_value > mean else float("-inf")
        flagged_by.append("zscore")
    else:
        z = 0.0

    if mad > 0:
        mz = 0.6745 * (latest_value - median) / mad
        if abs(mz) > MAD_THRESHOLD:
            flagged_by.append("mad")
    elif latest_value != median:
        mz = float("inf") if latest_value > median else float("-inf")
        flagged_by.append("mad")
    else:
        mz = 0.0

    if not flagged_by:
        return None

    return AnomalyResult(
        metric=metric,
        date=latest_date,
        observed_value=round(latest_value, 2),
        expected_low=round(mean - Z_THRESHOLD * stddev, 2),
        expected_high=round(mean + Z_THRESHOLD * stddev, 2),
        difference=round(latest_value - mean, 2),
        method="+".join(flagged_by),
        formula=(
            f"z=({latest_value:.2f}-{mean:.2f})/{stddev:.2f}={z:.2f} (threshold {Z_THRESHOLD}); "
            f"modified_z=0.6745*({latest_value:.2f}-{median:.2f})/{mad:.2f}={mz:.2f} (threshold {MAD_THRESHOLD})"
        ),
    )
