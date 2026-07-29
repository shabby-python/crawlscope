from app.services.url_normalization import NormalizationSettings, normalize_url

DEFAULT_SETTINGS = NormalizationSettings(
    force_https=True,
    force_www="strip",
    strip_trailing_slash=True,
    lowercase_host=True,
    sort_query_params=True,
    tracking_parameters=["utm_source", "utm_medium", "gclid"],
)


class TestUrlNormalization:
    def test_forces_https_and_strips_www(self):
        result = normalize_url("/shoes", None, "www.Example.COM", "example.com", "http", DEFAULT_SETTINGS)
        assert result.normalized_url == "https://example.com/shoes"

    def test_strips_trailing_slash_except_root(self):
        result = normalize_url("/shoes/", None, "example.com", "example.com", "https", DEFAULT_SETTINGS)
        assert result.normalized_path == "/shoes"
        root = normalize_url("/", None, "example.com", "example.com", "https", DEFAULT_SETTINGS)
        assert root.normalized_path == "/"

    def test_collapses_duplicate_slashes(self):
        result = normalize_url("/shoes//red", None, "example.com", "example.com", "https", DEFAULT_SETTINGS)
        assert result.normalized_path == "/shoes/red"

    def test_decodes_percent_encoded_characters(self):
        result = normalize_url("/caf%C3%A9", None, "example.com", "example.com", "https", DEFAULT_SETTINGS)
        assert result.normalized_path == "/café"

    def test_strips_tracking_parameters_from_normalized_url_but_keeps_them_in_names(self):
        result = normalize_url(
            "/shoes", "utm_source=ads&color=red", "example.com", "example.com", "https", DEFAULT_SETTINGS
        )
        assert "utm_source" not in result.normalized_url
        assert "color=red" in result.normalized_url
        assert "utm_source" in result.query_parameter_names  # raw names preserved for reporting

    def test_sorts_query_parameters(self):
        result = normalize_url("/shoes", "z=1&a=2", "example.com", "example.com", "https", DEFAULT_SETTINGS)
        assert result.normalized_url.endswith("?a=2&z=1")

    def test_directory_and_extension_extraction(self):
        result = normalize_url("/blog/post.html", None, "example.com", "example.com", "https", DEFAULT_SETTINGS)
        assert result.directory == "/blog"
        assert result.file_extension == "html"

    def test_no_extension_for_extensionless_path(self):
        result = normalize_url("/blog/post", None, "example.com", "example.com", "https", DEFAULT_SETTINGS)
        assert result.file_extension is None

    def test_force_www_variant(self):
        settings = NormalizationSettings(force_www="force")
        result = normalize_url("/x", None, "example.com", "example.com", "https", settings)
        assert result.normalized_url.startswith("https://www.example.com")

    def test_falls_back_to_project_domain_when_host_missing(self):
        result = normalize_url("/x", None, None, "example.com", "https", DEFAULT_SETTINGS)
        assert "example.com" in result.normalized_url

    def test_has_query_parameters_flag(self):
        with_query = normalize_url("/x", "a=1", "example.com", "example.com", "https", DEFAULT_SETTINGS)
        without_query = normalize_url("/x", None, "example.com", "example.com", "https", DEFAULT_SETTINGS)
        assert with_query.has_query_parameters is True
        assert without_query.has_query_parameters is False
