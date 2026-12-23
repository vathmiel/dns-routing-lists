#!/usr/bin/env python3
"""Convert compiled hostlist-compiler output into multi-format DNS blocklists."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import urllib.request
from pathlib import Path

DOMAIN_RE = re.compile(
    r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9][a-z0-9-]{0,61}[a-z0-9]$"
)
# Matches pure DNS-level adblock rules like ||example.com^ or ||example.com^$important
ADBLOCK_BLOCK_RE = re.compile(r"^\|\|([a-z0-9.-]+)\^(?:\$(?:important|all))?$", re.IGNORECASE)
ADBLOCK_ALLOW_RE = re.compile(r"^@@\|\|([a-z0-9.-]+)\^", re.IGNORECASE)
TLD_BLOCK_RE = re.compile(
    r"^\|\|(?:\*\.)?([a-z0-9-]+)\^(?:\$denyallow=([a-z0-9.|_-]+))?$",
    re.IGNORECASE,
)


def load_clean_domains(path: Path) -> set[str]:
    if not path or not path.exists():
        return set()
    return {
        line.strip().lower().rstrip(".")
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith(("#", "!"))
    }


def is_subdomain_of_any(domain: str, domain_set: set[str]) -> bool:
    parts = domain.split(".")
    for i in range(len(parts)):
        candidate = ".".join(parts[i:])
        if candidate in domain_set:
            return True
    return False


def collapse_subdomains(domains: set[str]) -> set[str]:
    """Remove subdomains when a parent domain is already blocked."""
    ordered = sorted(domains, key=lambda d: (d.count("."), len(d)))
    kept: set[str] = set()
    for dom in ordered:
        parts = dom.split(".")
        redundant = False
        for i in range(1, len(parts)):
            if ".".join(parts[i:]) in kept:
                redundant = True
                break
        if not redundant:
            kept.add(dom)
    return kept


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True, help="Profile name (e.g. comfort, strict)")
    parser.add_argument("--input", required=True, type=Path, help="Compiled adblock input")
    parser.add_argument("--allowlist", required=True, type=Path, help="Clean allowlist file")
    parser.add_argument(
        "--tlds-url",
        action="append",
        default=[],
        help="Optional adblock/plain TLD blocklist URL(s) (bypassing hostlist-compiler PublicSuffix drop)",
    )
    parser.add_argument("--out-dir", required=True, type=Path, help="Output directory")
    parser.add_argument("--stats-out", required=True, type=Path, help="Per-target stats JSON")
    args = parser.parse_args()

    allow_domains = load_clean_domains(args.allowlist)
    blocked_domains: set[str] = set()
    blocked_tlds: set[str] = set()
    tld_denyallow: dict[str, set[str]] = {}
    upstream_allows: set[str] = set()

    for raw in args.input.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith(("!", "#")):
            continue

        m_allow = ADBLOCK_ALLOW_RE.match(line)
        if m_allow:
            dom = m_allow.group(1).lower().rstrip(".")
            if DOMAIN_RE.match(dom):
                upstream_allows.add(dom)
            continue

        m_block = ADBLOCK_BLOCK_RE.match(line)
        if m_block:
            dom = m_block.group(1).lower().rstrip(".")
            if DOMAIN_RE.match(dom):
                blocked_domains.add(dom)
            elif TLD_BLOCK_RE.match(line) and "." not in dom and len(dom) >= 2:
                blocked_tlds.add(dom)

    for url in args.tlds_url:
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "dns-routing-lists-builder/1.0"}
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                tld_text = resp.read().decode("utf-8", errors="ignore")
            for raw_tld in tld_text.splitlines():
                tline = raw_tld.strip().lower()
                if not tline or tline.startswith(("!", "#")):
                    continue
                m_tld = TLD_BLOCK_RE.match(tline)
                if m_tld:
                    tld = m_tld.group(1).lower()
                    blocked_tlds.add(tld)
                    if m_tld.group(2):
                        for da in m_tld.group(2).split("|"):
                            da_clean = da.strip().lower().rstrip(".")
                            if DOMAIN_RE.match(da_clean):
                                tld_denyallow.setdefault(tld, set()).add(da_clean)
                elif "." not in tline and re.match(r"^[a-z0-9-]{2,}$", tline):
                    blocked_tlds.add(tline)
        except Exception as exc:
            print(f"[{args.name}] WARNING: failed to fetch TLDs from {url}: {exc}", file=sys.stderr)

    # Combine explicit allowlist and upstream @@|| allow rules
    effective_allows = allow_domains | upstream_allows

    # Remove explicitly allowed domains (and their subdomains) from blocked set
    filtered_blocked = {
        d for d in blocked_domains if not is_subdomain_of_any(d, effective_allows)
    }

    # Collapse subdomains for compact, fast DNS loading
    collapsed = collapse_subdomains(filtered_blocked)

    # Also drop domains already covered by a blocked TLD unless an allowlist entry lives under that TLD
    tlds_with_allows = {d.rsplit(".", 1)[-1] for d in effective_allows if "." in d}
    safe_blocked_tlds = sorted(blocked_tlds - tlds_with_allows)
    safe_blocked_tld_set = set(safe_blocked_tlds)
    if safe_blocked_tld_set:
        collapsed = {d for d in collapsed if d.rsplit(".", 1)[-1] not in safe_blocked_tld_set}

    sorted_domains = sorted(collapsed)
    # Keep explicit passthrough rules for user allowlist entries that might sit under a blocked parent/TLD
    sorted_allows = sorted(allow_domains)

    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    serial = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H")

    args.out_dir.mkdir(parents=True, exist_ok=True)

    # 1. AdBlock syntax (AdGuard Home, Pi-hole v6, Blocky, NextDNS)
    adblock_lines = [
        f"! Title: {args.name} DNS Blocklist",
        f"! Updated: {now_utc}",
        f"! Domains: {len(sorted_domains)} | TLDs: {len(safe_blocked_tlds)} | Allowlist overrides: {len(sorted_allows)}",
        "!",
    ]
    for tld in safe_blocked_tlds:
        da_list = sorted(tld_denyallow.get(tld, set()))
        if da_list:
            adblock_lines.append(f"||*.{tld}^$denyallow={'|'.join(da_list)}")
        else:
            adblock_lines.append(f"||*.{tld}^")
    adblock_lines.extend(f"||{d}^" for d in sorted_domains)
    if sorted_allows:
        adblock_lines.append("! --- Protected Allowlist Overrides ---")
        adblock_lines.extend(f"@@||{d}^" for d in sorted_allows)
    (args.out_dir / "adblock.txt").write_text("\n".join(adblock_lines) + "\n", encoding="utf-8")

    # 2. Plain domains (SmartDNS, Technitium, Blocky, custom scripts)
    domains_lines = [
        f"# Title: {args.name} DNS Blocklist (domains)",
        f"# Updated: {now_utc}",
        f"# Domains: {len(sorted_domains)}",
    ]
    domains_lines.extend(sorted_domains)
    (args.out_dir / "domains.txt").write_text("\n".join(domains_lines) + "\n", encoding="utf-8")

    # 3. Hosts format (0.0.0.0 domain)
    hosts_lines = [
        f"# Title: {args.name} DNS Blocklist (hosts)",
        f"# Updated: {now_utc}",
        f"# Domains: {len(sorted_domains)}",
    ]
    hosts_lines.extend(f"0.0.0.0 {d}" for d in sorted_domains)
    (args.out_dir / "hosts.txt").write_text("\n".join(hosts_lines) + "\n", encoding="utf-8")

    # 4. RPZ zone file (Unbound, BIND, Knot, PowerDNS) with rpz-passthru for allowlist
    rpz_lines = [
        f"; Title: {args.name} DNS Blocklist (RPZ)",
        f"; Updated: {now_utc}",
        "$TTL 300",
        f"@ IN SOA localhost. root.localhost. ({serial} 3600 900 604800 300)",
        "  IN NS localhost.",
    ]
    rpz_allows = set(sorted_allows)
    for tld in safe_blocked_tlds:
        rpz_allows |= tld_denyallow.get(tld, set())
    for d in sorted(rpz_allows):
        rpz_lines.append(f"{d} CNAME rpz-passthru.")
        rpz_lines.append(f"*.{d} CNAME rpz-passthru.")
    for tld in safe_blocked_tlds:
        rpz_lines.append(f"*.{tld} CNAME .")
    for d in sorted_domains:
        rpz_lines.append(f"{d} CNAME .")
        rpz_lines.append(f"*.{d} CNAME .")
    (args.out_dir / "rpz.txt").write_text("\n".join(rpz_lines) + "\n", encoding="utf-8")

    # 5. sing-box headless rule-set JSON (version 2)
    sb_suffixes = [f".{tld}" for tld in safe_blocked_tlds] + sorted_domains
    sb_rules = []
    if sb_suffixes:
        sb_rules.append({"domain_suffix": sb_suffixes})
    sb_json = {"version": 2, "rules": sb_rules}
    (args.out_dir / "sing-box.json").write_text(
        json.dumps(sb_json, indent=2) + "\n",
        encoding="utf-8",
    )

    stats = {
        "name": args.name,
        "type": "dns-blocklist",
        "updated_utc": now_utc,
        "domains": len(sorted_domains),
        "tlds": len(safe_blocked_tlds),
        "allowlist_overrides": len(sorted_allows),
        "outputs": [
            f"dist/{args.name}/adblock.txt",
            f"dist/{args.name}/domains.txt",
            f"dist/{args.name}/hosts.txt",
            f"dist/{args.name}/rpz.txt",
            f"dist/{args.name}/sing-box.json",
            f"dist/{args.name}/sing-box.srs",
        ],
    }
    args.stats_out.parent.mkdir(parents=True, exist_ok=True)
    args.stats_out.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print(
        f"[{args.name}] compiled {len(sorted_domains)} domains, "
        f"{len(safe_blocked_tlds)} TLDs, {len(sorted_allows)} allowlist overrides"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
