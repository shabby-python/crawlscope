"""Minimal robots.txt parser and rule matcher.

Only Allow/Disallow/Sitemap directives are parsed (the ones relevant to
cross-referencing crawler requests). Wildcard (`*`) and end-anchor (`$`)
matching follow the de-facto standard (Google's robots.txt spec): `*` matches
any sequence, `$` anchors to end of path, otherwise Disallow is a path
prefix match. The longest matching rule wins; Allow beats Disallow on a tie.
"""

import re
from dataclasses import dataclass


@dataclass
class RobotsRule:
    directive: str  # "allow" | "disallow"
    pattern: str


def parse_robots_txt(content: str) -> dict:
    """Returns {"user_agents": {agent: {"disallow": [...], "allow": [...]}}, "sitemaps": [...]}.

    Follows the standard grouping rule: consecutive `User-agent:` lines (with
    no rule line between them) belong to the same group and share whatever
    Allow/Disallow rules follow; a `User-agent:` line seen *after* a rule has
    already been recorded starts a brand-new group.
    """
    agents: dict[str, dict[str, list[str]]] = {}
    sitemaps: list[str] = []
    current_agents: list[str] = []
    group_has_rules = False

    for raw_line in content.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key = key.strip().lower()
        value = value.strip()

        if key == "user-agent":
            if not current_agents or group_has_rules:
                current_agents = []
                group_has_rules = False
            current_agents.append(value)
            agents.setdefault(value, {"disallow": [], "allow": []})
        elif key == "disallow" and current_agents:
            group_has_rules = True
            if value:
                for a in current_agents:
                    agents[a]["disallow"].append(value)
        elif key == "allow" and current_agents:
            group_has_rules = True
            if value:
                for a in current_agents:
                    agents[a]["allow"].append(value)
        elif key == "sitemap":
            sitemaps.append(value)

    return {"user_agents": agents, "sitemaps": sitemaps}


def _pattern_to_regex(pattern: str) -> re.Pattern:
    escaped = re.escape(pattern).replace(r"\*", ".*")
    if escaped.endswith(r"\$"):
        escaped = escaped[:-2] + "$"
    return re.compile("^" + escaped)


def path_is_disallowed(parsed_rules: dict, path: str, crawler_name: str) -> bool:
    agents = parsed_rules.get("user_agents", {})
    group = agents.get(crawler_name) or agents.get("*")
    if not group:
        return False

    best_match: tuple[int, str] | None = None  # (specificity, directive)
    for directive in ("disallow", "allow"):
        for pattern in group.get(directive, []):
            if _pattern_to_regex(pattern).match(path):
                specificity = len(pattern)
                if best_match is None or specificity > best_match[0] or specificity == best_match[0] and directive == "allow":
                    best_match = (specificity, directive)
    return best_match is not None and best_match[1] == "disallow"
