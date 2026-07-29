"""Forward-confirmed reverse DNS (FCrDNS) bot verification.

1. Reverse-resolve the client IP to a hostname (PTR record).
2. Check the hostname ends with an allowed suffix for the claimed crawler
   (e.g. `.googlebot.com` for Googlebot) — this is the "claimed vs detected"
   check; a hostname under an unrelated domain means the UA is spoofed.
3. Forward-resolve that hostname back to an IP (A record) and confirm the
   original IP is in the result set — this is the "confirmed" half: it stops
   an attacker who controls reverse DNS for some IP from claiming any
   hostname they like, since they'd also need forward DNS control for it.

Never trusted alone: `crawler_classification.classify()` already flagged the
UA as *claiming* to be a supported crawler; this function only up- or
downgrades that claim to verified/failed based on DNS evidence.
"""

from dataclasses import dataclass

import dns.exception
import dns.resolver
import dns.reversename

from app.services.crawler_classification import get_definition


@dataclass
class VerificationOutcome:
    status: str  # verified | failed | not_applicable | lookup_error
    reverse_dns_hostname: str | None
    forward_dns_confirmed: bool | None
    error_detail: str | None = None


def _resolver(timeout: float) -> dns.resolver.Resolver:
    resolver = dns.resolver.Resolver()
    resolver.timeout = timeout
    resolver.lifetime = timeout
    return resolver


def verify_bot_ip(ip: str, crawler_name: str, timeout_seconds: float = 3.0, retries: int = 2) -> VerificationOutcome:
    definition = get_definition(crawler_name)
    if not definition or not definition.verification_supported:
        return VerificationOutcome("not_applicable", None, None)

    resolver = _resolver(timeout_seconds)
    hostname: str | None = None
    last_error: str | None = None

    for _ in range(retries + 1):
        try:
            rev_name = dns.reversename.from_address(ip)
            answer = resolver.resolve(rev_name, "PTR")
            hostname = str(answer[0]).rstrip(".")
            break
        except dns.resolver.NXDOMAIN:
            return VerificationOutcome("failed", None, False, "No PTR record for this IP")
        except (dns.exception.Timeout, dns.resolver.NoNameservers, dns.resolver.NoAnswer) as exc:
            last_error = str(exc)
            continue

    if hostname is None:
        return VerificationOutcome("lookup_error", None, None, last_error or "Reverse DNS lookup failed")

    allowed_suffixes = definition.allowed_reverse_dns_suffixes
    if not any(hostname.endswith(suffix) for suffix in allowed_suffixes):
        return VerificationOutcome("failed", hostname, False, f"Hostname {hostname} not under an allowed domain")

    forward_ips: set[str] = set()
    for _ in range(retries + 1):
        try:
            answer = resolver.resolve(hostname, "A")
            forward_ips = {str(r) for r in answer}
            break
        except (dns.exception.Timeout, dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.resolver.NoNameservers) as exc:
            last_error = str(exc)
            continue

    if not forward_ips:
        return VerificationOutcome("lookup_error", hostname, None, last_error or "Forward DNS lookup failed")

    if ip in forward_ips:
        return VerificationOutcome("verified", hostname, True)
    return VerificationOutcome("failed", hostname, False, "Forward DNS did not resolve back to the original IP")
