from datetime import date, timedelta

from app.services.anomaly_detection import detect_anomaly


def _series(values: list[float], start: date | None = None) -> list[tuple[date, float]]:
    start = start or date(2026, 7, 1)
    return [(start + timedelta(days=i), v) for i, v in enumerate(values)]


class TestAnomalyDetection:
    def test_no_anomaly_in_stable_series(self):
        values = [100, 102, 98, 101, 99, 100, 103, 97, 100, 101, 99, 102, 98, 100, 101]
        result = detect_anomaly("requests", _series(values))
        assert result is None

    def test_flags_sharp_spike(self):
        values = [100] * 14 + [500]
        result = detect_anomaly("requests", _series(values))
        assert result is not None
        assert result.observed_value == 500
        assert "zscore" in result.method or "mad" in result.method

    def test_flags_sharp_drop(self):
        values = [200] * 14 + [5]
        result = detect_anomaly("requests", _series(values))
        assert result is not None
        assert result.difference < 0

    def test_insufficient_history_returns_none(self):
        values = [100, 105, 98]
        result = detect_anomaly("requests", _series(values), window=14)
        assert result is None

    def test_flat_history_with_no_variance_returns_none(self):
        values = [100] * 15
        result = detect_anomaly("requests", _series(values))
        assert result is None

    def test_formula_string_is_populated(self):
        values = [100] * 14 + [900]
        result = detect_anomaly("requests", _series(values))
        assert result is not None
        assert "z=" in result.formula
        assert "modified_z=" in result.formula
