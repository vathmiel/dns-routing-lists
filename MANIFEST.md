# Build Manifest

Last updated (UTC): `2026-12-26T13:14:25Z`

| List | Type | Summary | Main Outputs |
| :--- | :--- | :--- | :--- |
| **comfort** | `dns-blocklist` | 538,043 domains, 0 TLDs, 925 allow overrides | `comfort/adblock.txt`, `domains.txt`, `rpz.txt`, `sing-box.srs` |
| **strict** | `dns-blocklist` | 932,886 domains, 433 TLDs, 11 allow overrides | `strict/adblock.txt`, `domains.txt`, `rpz.txt`, `sing-box.srs` |
| **ru-ads** | `dns-blocklist` | 5,403 domains, 0 TLDs, 0 allow overrides | `ru-ads/adblock.txt`, `domains.txt`, `rpz.txt`, `sing-box.srs` |
| **user-proxy** | `sing-box-routing` | 1,058 suffixes, 0 exact, 0 CIDRs | `user-proxy/sing-box.srs`, `sing-box.json`, `domains.txt`, `ip_cidr.txt` |
| **user-direct** | `sing-box-routing` | 544 suffixes, 0 exact, 36,217 CIDRs | `user-direct/sing-box.srs`, `sing-box.json`, `domains.txt`, `ip_cidr.txt` |
| **server-block** | `sing-box-routing` | 418 suffixes, 11 exact, 27 CIDRs | `server-block/sing-box.srs`, `sing-box.json`, `domains.txt`, `ip_cidr.txt` |
| **server-warp** | `sing-box-routing` | 779 suffixes, 0 exact, 0 CIDRs | `server-warp/sing-box.srs`, `sing-box.json`, `domains.txt`, `ip_cidr.txt` |
