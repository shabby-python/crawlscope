from app.services.crawler_classification import classify

GOOGLEBOT_DESKTOP_UA = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
GOOGLEBOT_SMARTPHONE_UA = (
    "Mozilla/5.0 (Linux; Android 6.0.1; Nexus 5X Build/MMB29P) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Mobile Safari/537.36 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
)
BINGBOT_UA = "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)"
GPTBOT_UA = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; GPTBot/1.2; +https://openai.com/gptbot)"
AHREFS_UA = "Mozilla/5.0 (compatible; AhrefsBot/7.0; +http://ahrefs.com/robot/)"
HUMAN_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"


class TestCrawlerClassification:
    def test_googlebot_desktop(self):
        result = classify(GOOGLEBOT_DESKTOP_UA)
        assert result.crawler_name == "Googlebot Desktop"
        assert result.crawler_family == "Googlebot"
        assert result.crawler_category == "search_engine"
        assert result.claimed_bot is True
        assert result.verification_supported is True

    def test_googlebot_smartphone_detected_by_mobile_marker(self):
        result = classify(GOOGLEBOT_SMARTPHONE_UA)
        assert result.crawler_name == "Googlebot Smartphone"
        assert result.crawler_device == "smartphone"

    def test_bingbot(self):
        result = classify(BINGBOT_UA)
        assert result.crawler_name == "Bingbot"
        assert result.crawler_family == "Bingbot"
        assert result.verification_supported is True

    def test_ai_crawler_gptbot_not_verification_supported(self):
        result = classify(GPTBOT_UA)
        assert result.crawler_name == "GPTBot"
        assert result.crawler_category == "ai_crawler"
        assert result.verification_supported is False

    def test_seo_crawler_ahrefsbot(self):
        result = classify(AHREFS_UA)
        assert result.crawler_category == "seo_crawler"

    def test_human_traffic_is_not_claimed_bot(self):
        result = classify(HUMAN_UA)
        assert result.crawler_name is None
        assert result.claimed_bot is False

    def test_empty_user_agent(self):
        result = classify(None)
        assert result.crawler_name is None
        assert result.claimed_bot is False

    def test_unknown_bot_catch_all(self):
        result = classify("SomeRandomCrawlerBot/1.0")
        assert result.crawler_name == "Unknown Bot"
        assert result.crawler_category == "unknown_bot"

    def test_first_match_wins_googlebot_not_shadowed_by_catch_all(self):
        """Regression guard: the generic 'bot' catch-all pattern must never win
        over a specific Googlebot definition earlier in the list."""
        result = classify(GOOGLEBOT_DESKTOP_UA)
        assert result.crawler_name != "Unknown Bot"
