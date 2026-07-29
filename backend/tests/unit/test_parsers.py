from app.services.parsers.apache import ApacheCombinedParser, ApacheCommonParser
from app.services.parsers.base import ParseError
from app.services.parsers.cloudflare import CloudflareCsvParser
from app.services.parsers.csv_parser import CsvParser, _guess_mapping
from app.services.parsers.custom import CustomMappingParser
from app.services.parsers.nginx import NginxParser

APACHE_COMMON = '66.249.66.1 - - [28/Jul/2026:10:15:23 +0000] "GET /products/shoes HTTP/1.1" 200 5421'
APACHE_COMBINED = (
    '66.249.66.1 - - [28/Jul/2026:10:15:23 +0000] "GET /category/shoes?page=2 HTTP/1.1" 200 5421 '
    '"https://google.com/" "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"'
)
NGINX_LINE = (
    '157.55.39.2 - - [28/Jul/2026:10:16:00 +0000] "GET /blog/post-1 HTTP/1.1" 404 512 "-" '
    '"Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)" 0.045'
)
BROKEN_LINE = "this is not a valid log line at all"


class TestApacheCommonParser:
    def test_parses_valid_line(self):
        parser = ApacheCommonParser()
        result = parser.parse_line(APACHE_COMMON, 1)
        assert not isinstance(result, ParseError)
        assert result.client_ip == "66.249.66.1"
        assert result.raw_path == "/products/shoes"
        assert result.status_code == 200
        assert result.response_bytes == 5421
        assert result.timestamp_utc is not None

    def test_rejects_combined_format_line(self):
        """Common parser should not silently accept a combined-format line as a match in detect()."""
        parser = ApacheCommonParser()
        detection = parser.detect([APACHE_COMBINED])
        assert detection.confidence < 0.5

    def test_rejects_garbage_line(self):
        parser = ApacheCommonParser()
        result = parser.parse_line(BROKEN_LINE, 1)
        assert isinstance(result, ParseError)
        assert result.line_number == 1


class TestApacheCombinedParser:
    def test_parses_valid_line(self):
        parser = ApacheCombinedParser()
        result = parser.parse_line(APACHE_COMBINED, 1)
        assert not isinstance(result, ParseError)
        assert result.query_string == "page=2"
        assert result.raw_path == "/category/shoes"
        assert result.referrer == "https://google.com/"
        assert "Googlebot" in result.user_agent

    def test_detect_confidence_high_on_matching_sample(self):
        parser = ApacheCombinedParser()
        detection = parser.detect([APACHE_COMBINED] * 5)
        assert detection.confidence == 1.0

    def test_malformed_line_becomes_parse_error_not_exception(self):
        parser = ApacheCombinedParser()
        result = parser.parse_line(BROKEN_LINE, 5)
        assert isinstance(result, ParseError)
        assert result.line_number == 5


class TestNginxParser:
    def test_parses_request_time_as_milliseconds(self):
        parser = NginxParser()
        result = parser.parse_line(NGINX_LINE, 1)
        assert not isinstance(result, ParseError)
        assert result.response_time_ms == 45.0
        assert result.status_code == 404

    def test_detect_prefers_nginx_when_request_time_present(self):
        parser = NginxParser()
        detection = parser.detect([NGINX_LINE])
        assert detection.confidence == 1.0

    def test_detect_scores_lower_without_request_time(self):
        parser = NginxParser()
        detection = parser.detect([APACHE_COMBINED])  # no trailing request_time
        assert detection.confidence < 1.0


class TestCsvParser:
    HEADER = "timestamp,client_ip,method,url,status,bytes,referrer,user_agent"
    ROW = "2026-07-28T10:15:23Z,66.249.66.1,GET,/pricing,200,4321,-,Mozilla/5.0 (compatible; Googlebot/2.1)"

    def test_guess_mapping_finds_known_columns(self):
        mapping = _guess_mapping(self.HEADER.split(","))
        assert mapping["client_ip"] == 1
        assert mapping["url"] == 3
        assert mapping["status_code"] == 4

    def test_parses_row_using_guessed_mapping(self):
        header = self.HEADER.split(",")
        parser = CsvParser(header=header, mapping=_guess_mapping(header))
        result = parser.parse_line(self.ROW, 2)
        assert not isinstance(result, ParseError)
        assert result.client_ip == "66.249.66.1"
        assert result.raw_path == "/pricing"
        assert result.status_code == 200

    def test_detect_requires_comma_and_known_columns(self):
        parser = CsvParser()
        detection = parser.detect([self.HEADER, self.ROW])
        assert detection.confidence > 0.5


class TestCloudflareCsvParser:
    HEADER = "EdgeStartTimestamp,ClientRequestIP,ClientRequestMethod,ClientRequestURI,EdgeResponseStatus,EdgeResponseBytes,ClientRequestReferer,ClientRequestUserAgent"
    ROW = "2026-07-28T10:15:23Z,66.249.66.1,GET,/pricing,200,4321,-,Googlebot/2.1"

    def test_detect_recognizes_cloudflare_signature_columns(self):
        parser = CloudflareCsvParser()
        detection = parser.detect([self.HEADER, self.ROW])
        assert detection.confidence >= 0.6

    def test_parses_row(self):
        header = self.HEADER.split(",")
        parser = CloudflareCsvParser(header=header, mapping=_guess_mapping(header))
        result = parser.parse_line(self.ROW, 2)
        assert not isinstance(result, ParseError)
        assert result.client_ip == "66.249.66.1"
        assert result.status_code == 200


class TestCustomMappingParser:
    def test_parses_pipe_delimited_line(self):
        line = "66.249.66.1|28/Jul/2026:10:15:23 +0000|GET|/custom/path|200|1234"
        parser = CustomMappingParser(
            delimiter="|",
            timestamp_format="%d/%b/%Y:%H:%M:%S %z",
            field_positions={
                "client_ip": 0, "timestamp": 1, "http_method": 2,
                "url": 3, "status_code": 4, "response_bytes": 5,
            },
        )
        result = parser.parse_line(line, 1)
        assert not isinstance(result, ParseError)
        assert result.client_ip == "66.249.66.1"
        assert result.raw_path == "/custom/path"
        assert result.status_code == 200

    def test_parses_epoch_timestamp(self):
        line = "66.249.66.1|1784505644|GET|/x|200|100"
        parser = CustomMappingParser(
            delimiter="|",
            timestamp_format="epoch",
            field_positions={"client_ip": 0, "timestamp": 1, "url": 3, "status_code": 4},
        )
        result = parser.parse_line(line, 1)
        assert not isinstance(result, ParseError)
        assert result.timestamp_utc is not None

    def test_bad_timestamp_format_returns_parse_error_not_exception(self):
        line = "66.249.66.1|not-a-date|GET|/x|200|100"
        parser = CustomMappingParser(
            delimiter="|",
            timestamp_format="%d/%b/%Y:%H:%M:%S %z",
            field_positions={"client_ip": 0, "timestamp": 1, "url": 3, "status_code": 4},
        )
        result = parser.parse_line(line, 1)
        assert isinstance(result, ParseError)
