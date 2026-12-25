#!/usr/bin/env python3
"""Build lightweight unified client artifacts (ru-ads, Happ .dat, Mihomo rule-providers)."""

from __future__ import annotations

import argparse
import datetime as dt
import ipaddress
import json
import subprocess
from pathlib import Path

RU_TLDS = (".ru", ".su", ".by", ".kz", ".xn--p1ai")
RU_KEYWORDS = (
    "yandex.",
    "ya.ru",
    "vk.com",
    "vk.me",
    "vk-portal.net",
    "mail.ru",
    "my.com",
    "mytarget",
    "mytracker",
    "adfox",
    "adriver",
    "sber",
    "rambler",
    "avito",
    "ozon",
    "wildberries",
    "wb.ru",
    "rutube",
    "kinopoisk",
    "2gis",
    "tinkoff",
    "tbank",
    "alfabank",
    "ok.ru",
    "dzen.ru",
    "yadro.ru",
    "smi2",
    "directadvert",
    "mgid",
    "lentainform",
    "marketgid",
    "begun",
    "bannerbank",
    "luxup",
    "rtbsystem",
    "hybrid.ai",
    "relap",
    "buzzoola",
    "betweenx",
    "betweendigital",
    "adlook",
    "nativeroll",
    "videonow",
    "pladform",
    "otm-r",
    "weborama",
    "tns-counter",
    "mediascope",
    "top100",
    "liveinternet",
    "metrika",
    "appmetrica",
)

PRIVATE_DOMAINS = [
    "localhost",
    "local",
    "lan",
    "home.arpa",
    "internal",
    "intranet",
    "corp",
    "localdomain",
    "test",
    "invalid",
    "example",
]

PRIVATE_CIDRS = [
    "0.0.0.0/8",
    "10.0.0.0/8",
    "100.64.0.0/10",
    "127.0.0.0/8",
    "169.254.0.0/16",
    "172.16.0.0/12",
    "192.0.0.0/24",
    "192.0.2.0/24",
    "192.168.0.0/16",
    "198.18.0.0/15",
    "198.51.100.0/24",
    "203.0.113.0/24",
    "224.0.0.0/4",
    "240.0.0.0/4",
    "255.255.255.255/32",
    "::/128",
    "::1/128",
    "fc00::/7",
    "fe80::/10",
    "ff00::/8",
]


def varint(n: int) -> bytes:
    if n < 0:
        raise ValueError("Negative varint")
    out = bytearray()
    while n > 127:
        out.append((n & 127) | 128)
        n >>= 7
    out.append(n)
    return bytes(out)


def pb_varint_field(field: int, value: int) -> bytes:
    return varint((field << 3) | 0) + varint(value)


def pb_bytes_field(field: int, payload: bytes) -> bytes:
    return varint((field << 3) | 2) + varint(len(payload)) + payload


def encode_geosite_list(sections: dict[str, list[tuple[int, str]]]) -> bytes:
    """Encode V2Ray/Xray GeoSiteList protobuf (Domain.Type: 0=Plain, 1=Regex, 2=RootDomain, 3=Full)."""
    out = bytearray()
    for tag in sorted(sections):
        entries = sorted(set(sections[tag]))
        if not entries:
            continue
        site = bytearray(pb_bytes_field(1, tag.upper().encode("ascii")))
        for dtype, val in entries:
            dom_msg = bytearray()
            if dtype != 0:
                dom_msg += pb_varint_field(1, dtype)
            dom_msg += pb_bytes_field(2, val.encode("utf-8"))
            site += pb_bytes_field(2, bytes(dom_msg))
        out += pb_bytes_field(1, bytes(site))
    return bytes(out)


def encode_geoip_list(sections: dict[str, list[str]]) -> bytes:
    """Encode V2Ray/Xray GeoIPList protobuf."""
    out = bytearray()
    for tag in sorted(sections):
        cidrs = sections[tag]
        if not cidrs:
            continue
        geoip = bytearray(pb_bytes_field(1, tag.upper().encode("ascii")))
        for raw in cidrs:
            net = ipaddress.ip_network(raw, strict=False)
            cidr_msg = pb_bytes_field(1, net.network_address.packed)
            if net.prefixlen != 0:
                cidr_msg += pb_varint_field(2, net.prefixlen)
            geoip += pb_bytes_field(2, cidr_msg)
        out += pb_bytes_field(1, bytes(geoip))
    return bytes(out)


def load_sb_json(path: Path) -> dict[str, list[str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    res: dict[str, list[str]] = {
        "domain": [],
        "domain_suffix": [],
        "domain_keyword": [],
        "domain_regex": [],
        "ip_cidr": [],
    }
    for rule in data.get("rules", []):
        for key in res:
            vals = rule.get(key)
            if isinstance(vals, list):
                res[key].extend(vals)
            elif isinstance(vals, str):
                res[key].append(vals)
    return res


def sb_to_geosite_entries(sb: dict[str, list[str]]) -> list[tuple[int, str]]:
    entries: list[tuple[int, str]] = []
    for d in sb["domain"]:
        entries.append((3, d.lstrip(".")))
    for d in sb["domain_suffix"]:
        entries.append((2, d.lstrip(".")))
    for k in sb["domain_keyword"]:
        entries.append((0, k))
    for r in sb["domain_regex"]:
        entries.append((1, r))
    return entries


def write_mihomo_domain_list(path: Path, exact: list[str], suffixes: list[str]) -> None:
    lines = []
    for d in sorted(set(exact)):
        lines.append(d.lstrip("."))
    for s in sorted(set(suffixes)):
        lines.append(f"+.{s.lstrip('.')}")
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist-dir", required=True, type=Path)
    parser.add_argument("--stats-dir", required=True, type=Path)
    parser.add_argument("--sing-box", default="sing-box")
    args = parser.parse_args()

    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # 1. Extract lightweight RU/CIS ad subset from comfort/domains.txt (iOS 50MB safe)
    comfort_domains = [
        line.strip().lower()
        for line in (args.dist_dir / "comfort" / "domains.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    ru_ads = sorted(
        {
            d
            for d in comfort_domains
            if d.endswith(RU_TLDS) or any(k in d for k in RU_KEYWORDS)
        }
    )

    ru_ads_dir = args.dist_dir / "ru-ads"
    ru_ads_dir.mkdir(parents=True, exist_ok=True)
    (ru_ads_dir / "domains.txt").write_text(
        f"# Title: ru-ads (lightweight RU/CIS subset of comfort for mobile/direct traffic)\n"
        f"# Updated: {now_utc}\n"
        f"# Domains: {len(ru_ads)}\n"
        + "\n".join(ru_ads)
        + "\n",
        encoding="utf-8",
    )
    ru_ads_json = ru_ads_dir / "sing-box.json"
    ru_ads_srs = ru_ads_dir / "sing-box.srs"
    ru_ads_json.write_text(
        json.dumps({"version": 2, "rules": [{"domain_suffix": ru_ads}]}, indent=2) + "\n",
        encoding="utf-8",
    )
    subprocess.run(
        [args.sing_box, "rule-set", "compile", "--output", str(ru_ads_srs), str(ru_ads_json)],
        check=True,
    )

    (args.stats_dir / "ru-ads.json").write_text(
        json.dumps(
            {
                "name": "ru-ads",
                "type": "dns-blocklist",
                "updated_utc": now_utc,
                "domains": len(ru_ads),
                "tlds": 0,
                "allowlist_overrides": 0,
                "outputs": [
                    "dist/ru-ads/sing-box.srs",
                    "dist/ru-ads/sing-box.json",
                    "dist/ru-ads/domains.txt",
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # 2. Load unified routing lists
    user_proxy = load_sb_json(args.dist_dir / "user-proxy" / "sing-box.json")
    user_direct = load_sb_json(args.dist_dir / "user-direct" / "sing-box.json")

    # 3. Build Happ / Xray client geosite.dat & geoip.dat
    happ_dir = args.dist_dir / "happ"
    happ_dir.mkdir(parents=True, exist_ok=True)

    geosite_bytes = encode_geosite_list(
        {
            "PRIVATE": [(2, d) for d in PRIVATE_DOMAINS],
            "RU-ADS": [(2, d) for d in ru_ads],
            "USER-PROXY": sb_to_geosite_entries(user_proxy),
            "USER-DIRECT": sb_to_geosite_entries(user_direct),
        }
    )
    (happ_dir / "geosite.dat").write_bytes(geosite_bytes)

    geoip_sections: dict[str, list[str]] = {
        "PRIVATE": PRIVATE_CIDRS,
        "USER-DIRECT": user_direct["ip_cidr"],
    }
    if user_proxy["ip_cidr"]:
        geoip_sections["USER-PROXY"] = user_proxy["ip_cidr"]
    geoip_bytes = encode_geoip_list(geoip_sections)
    (happ_dir / "geoip.dat").write_bytes(geoip_bytes)

    # 4. Build Mihomo / Clash rule-provider text lists
    mihomo_dir = args.dist_dir / "mihomo"
    mihomo_dir.mkdir(parents=True, exist_ok=True)
    write_mihomo_domain_list(mihomo_dir / "ru-ads.txt", [], ru_ads)
    write_mihomo_domain_list(
        mihomo_dir / "user-proxy.txt", user_proxy["domain"], user_proxy["domain_suffix"]
    )
    write_mihomo_domain_list(
        mihomo_dir / "user-direct-domains.txt",
        user_direct["domain"],
        user_direct["domain_suffix"],
    )
    (mihomo_dir / "user-direct-ip.txt").write_text(
        "\n".join(user_direct["ip_cidr"]) + ("\n" if user_direct["ip_cidr"] else ""),
        encoding="utf-8",
    )

    print(
        f"[client-artifacts] ru-ads={len(ru_ads)} domains; "
        f"happ/geosite.dat={len(geosite_bytes)//1024}KB, "
        f"happ/geoip.dat={len(geoip_bytes)//1024}KB"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
