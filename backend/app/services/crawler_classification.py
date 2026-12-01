import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

DEFINITIONS_PATH = Path(__file__).resolve().parent.parent / "data" / "crawler_definitions.yaml"


@dataclass
class CrawlerDef:
    name: str
    family: str
    category: str
    device_type: str | None
    verification_supported: bool
    allowed_reverse_dns_suffixes: list[str]
    compiled_patterns: list[re.Pattern]


@dataclass(frozen=True)
class ClassificationResult:
    crawler_name: str | None
    crawler_family: str | None
    crawler_category: str | None
    crawler_device: str | None
    claimed_bot: bool
    verification_supported: bool


@lru_cache
def load_definitions() -> list[CrawlerDef]:
    with open(DEFINITIONS_PATH, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    defs = []
    for entry in raw:
        patterns = [re.compile(p, re.IGNORECASE) for p in entry["user_agent_patterns"]]
        defs.append(
            CrawlerDef(
                name=entry["name"],
                family=entry["family"],
                category=entry["category"],
                device_type=entry.get("device_type"),
                verification_supported=entry.get("verification_supported", False),
                allowed_reverse_dns_suffixes=entry.get("allowed_reverse_dns_suffixes") or [],
                compiled_patterns=patterns,
            )
        )
    return defs


# Log files repeat the same handful of user agents across millions of lines,
# so memoizing turns ~30 regex scans per line into a dict lookup.
@lru_cache(maxsize=16384)
def classify(user_agent: str | None) -> ClassificationResult:
    if not user_agent:
        return ClassificationResult(None, None, None, None, False, False)
    for definition in load_definitions():
        if any(p.search(user_agent) for p in definition.compiled_patterns):
            return ClassificationResult(
                crawler_name=definition.name,
                crawler_family=definition.family,
                crawler_category=definition.category,
                crawler_device=definition.device_type,
                claimed_bot=True,
                verification_supported=definition.verification_supported,
            )
    return ClassificationResult(None, None, None, None, False, False)


def get_definition(name: str) -> CrawlerDef | None:
    return next((d for d in load_definitions() if d.name == name), None)
