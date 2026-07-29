from app.services.robots_service import parse_robots_txt, path_is_disallowed

SAMPLE = """\
User-agent: *
Disallow: /cart
Disallow: /checkout
Disallow: /account/
Allow: /

User-agent: GPTBot
Disallow: /

Sitemap: https://www.example.com/sitemap.xml
"""


class TestParseRobotsTxt:
    def test_parses_wildcard_group(self):
        parsed = parse_robots_txt(SAMPLE)
        assert "/cart" in parsed["user_agents"]["*"]["disallow"]
        assert "/checkout" in parsed["user_agents"]["*"]["disallow"]

    def test_parses_specific_agent_group_separately(self):
        parsed = parse_robots_txt(SAMPLE)
        assert parsed["user_agents"]["GPTBot"]["disallow"] == ["/"]
        assert "/" not in parsed["user_agents"]["*"]["disallow"]

    def test_parses_sitemap_directive(self):
        parsed = parse_robots_txt(SAMPLE)
        assert parsed["sitemaps"] == ["https://www.example.com/sitemap.xml"]

    def test_groups_consecutive_user_agent_lines(self):
        content = "User-agent: A\nUser-agent: B\nDisallow: /private\n"
        parsed = parse_robots_txt(content)
        assert parsed["user_agents"]["A"]["disallow"] == ["/private"]
        assert parsed["user_agents"]["B"]["disallow"] == ["/private"]

    def test_new_user_agent_after_rules_starts_new_group(self):
        content = "User-agent: A\nDisallow: /a-only\nUser-agent: B\nDisallow: /b-only\n"
        parsed = parse_robots_txt(content)
        assert parsed["user_agents"]["A"]["disallow"] == ["/a-only"]
        assert parsed["user_agents"]["B"]["disallow"] == ["/b-only"]
        assert "/b-only" not in parsed["user_agents"]["A"]["disallow"]


class TestPathIsDisallowed:
    def test_disallowed_path_for_wildcard(self):
        parsed = parse_robots_txt(SAMPLE)
        assert path_is_disallowed(parsed, "/cart", "Googlebot") is True

    def test_allowed_path_falls_through(self):
        parsed = parse_robots_txt(SAMPLE)
        assert path_is_disallowed(parsed, "/products/shoes", "Googlebot") is False

    def test_specific_agent_overrides_wildcard(self):
        parsed = parse_robots_txt(SAMPLE)
        assert path_is_disallowed(parsed, "/products/shoes", "GPTBot") is True

    def test_unknown_agent_falls_back_to_wildcard(self):
        parsed = parse_robots_txt(SAMPLE)
        assert path_is_disallowed(parsed, "/cart", "SomeOtherBot") is True

    def test_allow_wins_on_more_specific_match(self):
        content = "User-agent: *\nDisallow: /shoes\nAllow: /shoes/featured\n"
        parsed = parse_robots_txt(content)
        assert path_is_disallowed(parsed, "/shoes/red", "Googlebot") is True
        assert path_is_disallowed(parsed, "/shoes/featured", "Googlebot") is False
