from app.services.format_detection import detect_format

APACHE_COMBINED = (
    '66.249.66.1 - - [28/Jul/2026:10:15:23 +0000] "GET /shoes HTTP/1.1" 200 5421 '
    '"https://google.com/" "Mozilla/5.0 (compatible; Googlebot/2.1)"'
)
APACHE_COMMON = '66.249.66.1 - - [28/Jul/2026:10:15:23 +0000] "GET /shoes HTTP/1.1" 200 5421'
NGINX_WITH_RT = APACHE_COMBINED + " 0.045"
CSV_SAMPLE = [
    "timestamp,client_ip,method,url,status,bytes,referrer,user_agent",
    "2026-07-28T10:15:23Z,66.249.66.1,GET,/pricing,200,4321,-,Googlebot/2.1",
]
GARBAGE = ["not a log line", "still not a log line", "definitely not one either"]


class TestFormatDetection:
    def test_detects_apache_combined(self):
        outcome = detect_format([APACHE_COMBINED] * 5)
        assert outcome.detected_format == "apache_combined"
        assert outcome.confidence >= 0.6

    def test_detects_apache_common(self):
        outcome = detect_format([APACHE_COMMON] * 5)
        assert outcome.detected_format == "apache_common"

    def test_detects_nginx_when_request_time_present(self):
        outcome = detect_format([NGINX_WITH_RT] * 5)
        assert outcome.detected_format == "nginx"

    def test_detects_csv(self):
        outcome = detect_format(CSV_SAMPLE)
        assert outcome.detected_format == "csv"

    def test_returns_none_below_confidence_threshold(self):
        outcome = detect_format(GARBAGE)
        assert outcome.detected_format is None

    def test_empty_sample(self):
        outcome = detect_format([])
        assert outcome.detected_format is None
