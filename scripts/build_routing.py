#!/usr/bin/env python3
"""Build merged, optimized routing lists (user-direct, server-block) from roscomvpn .srs sources."""

from __future__ import annotations

import argparse
import datetime as dt
import ipaddress
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


def download_with_fallback(urls: list[str], dest: Path, retries: int = 3) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    last_err: Exception | None = None
    for url in urls:
        for attempt in range(1, retries + 1):
            try:
                req = urllib.request.Request(
                    url, headers={"User-Agent": "dns-routing-lists-builder/1.0"}
                )
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = resp.read()
                if not data:
                    raise ValueError("empty response body")
                dest.write_bytes(data)
                return
            except Exception as exc:
                last_err = exc
                print(
                    f"[routing] WARN attempt {attempt}/{retries} failed for {url}: {exc}",
                    file=sys.stderr,
                )
                time.sleep(attempt)
    raise RuntimeError(f"Failed to download {dest.name} from all mirrors: {last_err}")


def decompile_srs(sing_box_bin: str, srs_path: Path, json_path: Path) -> dict:
    subprocess.run(
        [sing_box_bin, "rule-set", "decompile", "--output", str(json_path), str(srs_path)],
        check=True,
    )
    return json.loads(json_path.read_text(encoding="utf-8"))


def collect_rules(node: object, buckets: dict[str, set[str]]) -> None:
    if isinstance(node, list):
        for item in node:
            collect_rules(item, buckets)
        return
    if not isinstance(node, dict):
        return

    for key in ("domain", "domain_suffix", "domain_keyword", "domain_regex", "ip_cidr"):
        val = node.get(key)
        if isinstance(val, str):
            buckets[key].add(val.strip())
        elif isinstance(val, list):
            for entry in val:
                if isinstance(entry, str) and entry.strip():
                    buckets[key].add(entry.strip())

    if "rules" in node:
        collect_rules(node["rules"], buckets)


def parse_override_file(path: Path) -> dict[str, set[str]]:
    res: dict[str, set[str]] = {
        "domain": set(),
        "domain_suffix": set(),
        "domain_keyword": set(),
        "domain_regex": set(),
        "ip_cidr": set(),
    }
    if not path.exists():
        return res
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", "!")):
            continue
        if "#" in line:
            line = line.split("#", 1)[0].strip()
        if not line:
            continue

        if line.startswith("full:"):
            res["domain"].add(line[5:].strip().lower().lstrip("."))
        elif line.startswith("keyword:"):
            res["domain_keyword"].add(line[8:].strip().lower())
        elif line.startswith("regex:"):
            res["domain_regex"].add(line[6:].strip())
        else:
            # Try IP / CIDR first
            try:
                net = ipaddress.ip_network(line, strict=False)
                res["ip_cidr"].add(str(net))
                continue
            except ValueError:
                pass
            res["domain_suffix"].add(line.lower().lstrip("."))
    return res


def collapse_domain_suffixes(suffixes: set[str]) -> set[str]:
    cleaned = {s.lower().lstrip(".").rstrip(".") for s in suffixes if s.strip()}
    cleaned.discard("")
    ordered = sorted(cleaned, key=lambda d: (d.count("."), len(d)))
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


def is_covered_by_suffix(domain: str, suffixes: set[str]) -> bool:
    parts = domain.lower().lstrip(".").rstrip(".").split(".")
    for i in range(len(parts)):
        if ".".join(parts[i:]) in suffixes:
            return True
    return False


def collapse_cidrs(cidrs: set[str], exclude_cidrs: set[str]) -> list[str]:
    v4_nets = []
    v6_nets = []
    excluded_v4 = set()
    excluded_v6 = set()

    for raw in exclude_cidrs:
        try:
            net = ipaddress.ip_network(raw, strict=False)
            if net.version == 4:
                excluded_v4.add(net)
            else:
                excluded_v6.add(net)
        except ValueError:
            continue

    for raw in cidrs:
        try:
            net = ipaddress.ip_network(raw, strict=False)
            if net.version == 4:
                if net not in excluded_v4:
                    v4_nets.append(net)
            else:
                if net not in excluded_v6:
                    v6_nets.append(net)
        except ValueError:
            continue

    collapsed_v4 = [str(n) for n in ipaddress.collapse_addresses(v4_nets)]
    collapsed_v6 = [str(n) for n in ipaddress.collapse_addresses(v6_nets)]
    return collapsed_v4 + collapsed_v6


def build_target(
    name: str,
    target_cfg: dict,
    geosite_bases: list[str],
    geoip_bases: list[str],
    repo_root: Path,
    work_dir: Path,
    dist_dir: Path,
    sing_box_bin: str,
) -> dict:
    buckets: dict[str, set[str]] = {
        "domain": set(),
        "domain_suffix": set(),
        "domain_keyword": set(),
        "domain_regex": set(),
        "ip_cidr": set(),
    }

    target_work = work_dir / name
    target_work.mkdir(parents=True, exist_ok=True)

    for cat in target_cfg.get("geosite", []):
        srs_path = target_work / f"geosite-{cat}.srs"
        json_path = target_work / f"geosite-{cat}.json"
        urls = [f"{base}/{cat}.srs" for base in geosite_bases]
        download_with_fallback(urls, srs_path)
        data = decompile_srs(sing_box_bin, srs_path, json_path)
        collect_rules(data, buckets)
        print(f"[{name}] merged geosite:{cat}")

    for cat in target_cfg.get("geoip", []):
        srs_path = target_work / f"geoip-{cat}.srs"
        json_path = target_work / f"geoip-{cat}.json"
        urls = [f"{base}/{cat}.srs" for base in geoip_bases]
        download_with_fallback(urls, srs_path)
        data = decompile_srs(sing_box_bin, srs_path, json_path)
        collect_rules(data, buckets)
        print(f"[{name}] merged geoip:{cat}")

    extra = parse_override_file(repo_root / target_cfg["extra_file"])
    exclude = parse_override_file(repo_root / target_cfg["exclude_file"])

    for key in buckets:
        buckets[key] |= extra[key]

    # Normalize & apply exclusions
    excluded_domains = {
        d.lower().lstrip(".").rstrip(".")
        for d in (exclude["domain"] | exclude["domain_suffix"])
    }

    suffixes = collapse_domain_suffixes(buckets["domain_suffix"])
    suffixes = {s for s in suffixes if s not in excluded_domains}

    domains = {
        d.lower().lstrip(".").rstrip(".")
        for d in buckets["domain"]
        if d.strip()
    }
    domains = {
        d
        for d in domains
        if d not in excluded_domains and not is_covered_by_suffix(d, suffixes)
    }

    keywords = sorted(
        k
        for k in (buckets["domain_keyword"] - exclude["domain_keyword"])
        if k.lower().strip(".") not in excluded_domains
    )
    regexes = sorted(buckets["domain_regex"] - exclude["domain_regex"])
    cidrs = collapse_cidrs(buckets["ip_cidr"], exclude["ip_cidr"])

    sorted_domains = sorted(domains)
    sorted_suffixes = sorted(suffixes)

    # IMPORTANT: Each matcher field in its own rule object guarantees logical OR in sing-box!
    rules: list[dict] = []
    if sorted_domains:
        rules.append({"domain": sorted_domains})
    if sorted_suffixes:
        rules.append({"domain_suffix": sorted_suffixes})
    if keywords:
        rules.append({"domain_keyword": keywords})
    if regexes:
        rules.append({"domain_regex": regexes})
    if cidrs:
        rules.append({"ip_cidr": cidrs})

    out_dir = dist_dir / name
    out_dir.mkdir(parents=True, exist_ok=True)
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    sb_json_path = out_dir / "sing-box.json"
    sb_srs_path = out_dir / "sing-box.srs"
    sb_json_path.write_text(
        json.dumps({"version": 2, "rules": rules}, indent=2) + "\n",
        encoding="utf-8",
    )

    subprocess.run(
        [sing_box_bin, "rule-set", "compile", "--output", str(sb_srs_path), str(sb_json_path)],
        check=True,
    )

    # Flat helper lists for routers (dnsmasq/OpenWrt/MikroTik/Keenetic)
    all_domains = sorted(set(sorted_suffixes) | set(sorted_domains))
    (out_dir / "domains.txt").write_text(
        f"# Title: {name} (domains)\n# Updated: {now_utc}\n# Count: {len(all_domains)}\n"
        + "\n".join(all_domains)
        + ("\n" if all_domains else ""),
        encoding="utf-8",
    )
    (out_dir / "ip_cidr.txt").write_text(
        f"# Title: {name} (IP CIDRs)\n# Updated: {now_utc}\n# Count: {len(cidrs)}\n"
        + "\n".join(cidrs)
        + ("\n" if cidrs else ""),
        encoding="utf-8",
    )

    stats = {
        "name": name,
        "type": "sing-box-routing",
        "updated_utc": now_utc,
        "domain": len(sorted_domains),
        "domain_suffix": len(sorted_suffixes),
        "domain_keyword": len(keywords),
        "domain_regex": len(regexes),
        "ip_cidr": len(cidrs),
        "outputs": [
            f"dist/{name}/sing-box.srs",
            f"dist/{name}/sing-box.json",
            f"dist/{name}/domains.txt",
            f"dist/{name}/ip_cidr.txt",
        ],
    }
    print(
        f"[{name}] compiled sing-box.srs: "
        f"{len(sorted_suffixes)} suffixes, {len(sorted_domains)} exact domains, {len(cidrs)} CIDRs"
    )
    return stats


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--repo-root", required=True, type=Path)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--dist-dir", required=True, type=Path)
    parser.add_argument("--stats-dir", required=True, type=Path)
    parser.add_argument("--sing-box", default="sing-box")
    args = parser.parse_args()

    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    args.stats_dir.mkdir(parents=True, exist_ok=True)

    for name, target_cfg in cfg["targets"].items():
        stats = build_target(
            name=name,
            target_cfg=target_cfg,
            geosite_bases=cfg["geosite_base_urls"],
            geoip_bases=cfg["geoip_base_urls"],
            repo_root=args.repo_root,
            work_dir=args.work_dir,
            dist_dir=args.dist_dir,
            sing_box_bin=args.sing_box,
        )
        (args.stats_dir / f"{name}.json").write_text(
            json.dumps(stats, indent=2) + "\n",
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
