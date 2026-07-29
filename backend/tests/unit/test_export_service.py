from app.services.export_service import csv_safe_cell, flatten_for_csv, rows_to_csv


class TestCsvSafeCell:
    def test_neutralizes_equals_formula(self):
        assert csv_safe_cell("=cmd|'/c calc'!A1") == "'=cmd|'/c calc'!A1"

    def test_neutralizes_plus_formula(self):
        assert csv_safe_cell("+1+1") == "'+1+1"

    def test_neutralizes_minus_formula(self):
        assert csv_safe_cell("-1+1") == "'-1+1"

    def test_neutralizes_at_formula(self):
        assert csv_safe_cell("@SUM(1,1)") == "'@SUM(1,1)"

    def test_leaves_normal_string_untouched(self):
        assert csv_safe_cell("/blog/post-1") == "/blog/post-1"

    def test_leaves_non_string_untouched(self):
        assert csv_safe_cell(404) == 404
        assert csv_safe_cell(None) is None


class TestRowsToCsv:
    def test_writes_header_and_rows(self):
        csv_text = rows_to_csv([{"a": 1, "b": "x"}], ["a", "b"])
        lines = csv_text.strip().splitlines()
        assert lines[0] == "a,b"
        assert lines[1] == "1,x"

    def test_neutralizes_formula_cells_in_output(self):
        csv_text = rows_to_csv([{"path": "=HYPERLINK(\"evil\")"}], ["path"])
        assert "'=HYPERLINK" in csv_text


class TestFlattenForCsv:
    def test_flattens_list_values(self):
        result = flatten_for_csv([{"crawler_families": ["Googlebot", "Bingbot"]}])
        assert result[0]["crawler_families"] == "Googlebot; Bingbot"

    def test_flattens_dict_values(self):
        result = flatten_for_csv([{"status_code_distribution": {"2xx": 5, "4xx": 1}}])
        assert result[0]["status_code_distribution"] == "2xx=5; 4xx=1"
