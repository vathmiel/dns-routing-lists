#!/usr/bin/env python3
"""Prepare exclusion patterns for @adguard/hostlist-compiler and clean allowlists."""

from __future__ import annotations

import argparse
import re
import sys
import urllib.request
from pathlib import Path

DOMAIN_RE = re.compile(
    r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9][a-z0-9-]{0,61}[a-z0-9]$"
)


def normalize_domain(raw: str) -> str | None:
    line = raw.strip().lower()
    if not line or line.startswith(("#", "!", "//")):
        return None
    # Strip inline comments
    for marker in ("#", "!"):
        if marker in line:
            line = line.split(marker, 1)[0].strip()
    # Strip adblock wrappers if user pasted @@||domain^ or ||domain^
    if line.startswith("@@"):
        line = line[2:]
    if line.startswith("||"):
        line = line[2:]
    line = line.split("^", 1)[0].strip().lstrip("*.")
    # Strip hosts prefix if present
    parts = line.split()
    if len(parts) >= 2 and parts[0] in ("0.0.0.0", "127.0.0.1", "::", "::1"):
        line = parts[1]
    line = line.rstrip(".")
    if DOMAIN_RE.match(line):
        return line
    return None


def fetch_remote_domains(url: str) -> set[str]:
    domains: set[str] = set()
    req = urllib.request.Request(url, headers={"User-Agent": "dns-routing-lists-builder/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            text = resp.read().decode("utf-8", errors="ignore")
        for line in text.splitlines():
            dom = normalize_domain(line)
            if dom:
                domains.add(dom)
        print(f"[allowlist] fetched {len(domains)} domains from {url}")
    except Exception as exc:
        print(f"[allowlist] WARNING: failed to fetch {url}: {exc}", file=sys.stderr)
    return domains


def read_local_domains(path: Path) -> set[str]:
    domains: set[str] = set()
    if not path.exists():
        return domains
    for line in path.read_text(encoding="utf-8").splitlines():
        dom = normalize_domain(line)
        if dom:
            domains.add(dom)
    return domains


def to_hostlist_regex(domain: str) -> str:
    escaped = re.escape(domain)
    # Matches ||domain^, ||sub.domain^, 0.0.0.0 domain, or plain domain
    return f"/^(\\|\\||[0-9a-f.:]+\\s+)?([a-z0-9-]+\\.)*{escaped}(\\^|\\s|$)/i"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", required=True, type=Path, help="Local allowlist file")
    parser.add_argument(
        "--remote-url",
        action="append",
        default=[],
        help="Optional remote plain/adblock allowlist URL(s) to merge",
    )
    parser.add_argument(
        "--out-exclusions",
        required=True,
        type=Path,
        help="Output exclusions file for hostlist-compiler",
    )
    parser.add_argument(
        "--out-clean",
        required=True,
        type=Path,
        help="Output clean domains file (1 domain per line)",
    )
    args = parser.parse_args()

    domains = read_local_domains(args.local)
    for url in args.remote_url:
        domains |= fetch_remote_domains(url)

    sorted_domains = sorted(domains)
    args.out_exclusions.parent.mkdir(parents=True, exist_ok=True)
    args.out_clean.parent.mkdir(parents=True, exist_ok=True)

    args.out_clean.write_text(
        "\n".join(sorted_domains) + ("\n" if sorted_domains else ""),
        encoding="utf-8",
    )

    regex_lines = [to_hostlist_regex(d) for d in sorted_domains]
    args.out_exclusions.write_text(
        "\n".join(regex_lines) + ("\n" if regex_lines else ""),
        encoding="utf-8",
    )

    print(
        f"[allowlist] wrote {len(sorted_domains)} clean domains -> {args.out_clean} "
        f"and regex exclusions -> {args.out_exclusions}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
