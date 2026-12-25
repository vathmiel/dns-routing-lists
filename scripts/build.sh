#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"
BUILD_DIR="${ROOT_DIR}/.build"
DIST_DIR="${ROOT_DIR}/dist"
STATS_DIR="${BUILD_DIR}/stats"
SING_BOX_BIN="${SING_BOX_BIN:-sing-box}"

rm -rf "${BUILD_DIR}"
mkdir -p "${BUILD_DIR}" "${DIST_DIR}" "${STATS_DIR}"

echo "==> Checking dependencies"
command -v python3 >/dev/null 2>&1 || { echo "python3 is required" >&2; exit 1; }
command -v "${SING_BOX_BIN}" >/dev/null 2>&1 || { echo "sing-box binary is required (${SING_BOX_BIN})" >&2; exit 1; }

if [[ -x "${ROOT_DIR}/node_modules/.bin/hostlist-compiler" ]]; then
  HOSTLIST_CMD=("${ROOT_DIR}/node_modules/.bin/hostlist-compiler")
elif command -v hostlist-compiler >/dev/null 2>&1; then
  HOSTLIST_CMD=("hostlist-compiler")
else
  HOSTLIST_CMD=("npx" "--yes" "@adguard/hostlist-compiler")
fi

echo "==> 1/4 Preparing allowlists & exclusions"
python3 "${ROOT_DIR}/scripts/prepare_exclusions.py" \
  --local "${ROOT_DIR}/lists/comfort-allow.txt" \
  --remote-url "https://raw.githubusercontent.com/hagezi/dns-blocklists/main/adblock/whitelist-referral.txt" \
  --out-exclusions "${BUILD_DIR}/comfort-exclusions.generated.txt" \
  --out-clean "${BUILD_DIR}/comfort-allow.clean.txt"

python3 "${ROOT_DIR}/scripts/prepare_exclusions.py" \
  --local "${ROOT_DIR}/lists/strict-allow.txt" \
  --out-exclusions "${BUILD_DIR}/strict-exclusions.generated.txt" \
  --out-clean "${BUILD_DIR}/strict-allow.clean.txt"

echo "==> 2/4 Compiling DNS blocklists (comfort & strict)"
for profile in comfort strict; do
  "${HOSTLIST_CMD[@]}" \
    -c "${ROOT_DIR}/config/${profile}.compiler.json" \
    -o "${BUILD_DIR}/${profile}.adblock.raw.txt"

  EXTRA_ARGS=()
  if [[ "${profile}" == "strict" ]]; then
    EXTRA_ARGS+=(--tlds-url "https://raw.githubusercontent.com/hagezi/dns-blocklists/main/adblock/spam-tlds.txt")
  fi

  python3 "${ROOT_DIR}/scripts/convert_dns.py" \
    --name "${profile}" \
    --input "${BUILD_DIR}/${profile}.adblock.raw.txt" \
    --allowlist "${BUILD_DIR}/${profile}-allow.clean.txt" \
    --out-dir "${DIST_DIR}/${profile}" \
    --stats-out "${STATS_DIR}/${profile}.json" \
    ${EXTRA_ARGS[@]+"${EXTRA_ARGS[@]}"}

  "${SING_BOX_BIN}" rule-set compile \
    --output "${DIST_DIR}/${profile}/sing-box.srs" \
    "${DIST_DIR}/${profile}/sing-box.json"
done

echo "==> 3/4 Building routing rule-sets (user-proxy, user-direct, server-block, server-warp)"
python3 "${ROOT_DIR}/scripts/build_routing.py" \
  --config "${ROOT_DIR}/config/routing.json" \
  --repo-root "${ROOT_DIR}" \
  --work-dir "${BUILD_DIR}/routing" \
  --dist-dir "${DIST_DIR}" \
  --stats-dir "${STATS_DIR}" \
  --sing-box "${SING_BOX_BIN}"

echo "==> 4/5 Building unified client artifacts (ru-ads, Happ .dat, Mihomo)"
python3 "${ROOT_DIR}/scripts/build_client_artifacts.py" \
  --dist-dir "${DIST_DIR}" \
  --stats-dir "${STATS_DIR}" \
  --sing-box "${SING_BOX_BIN}"

echo "==> 5/5 Generating dist/stats.json and dist/MANIFEST.md"
python3 - "${STATS_DIR}" "${DIST_DIR}" <<'PY'
import datetime as dt
import json
import sys
from pathlib import Path

stats_dir = Path(sys.argv[1])
dist_dir = Path(sys.argv[2])
order = ["comfort", "strict", "ru-ads", "user-proxy", "user-direct", "server-block", "server-warp"]
items = []
for name in order:
    p = stats_dir / f"{name}.json"
    if p.exists():
        items.append(json.loads(p.read_text(encoding="utf-8")))

now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
summary = {"updated_utc": now_utc, "lists": items}
(dist_dir / "stats.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

lines = [
    "# Build Manifest",
    "",
    f"Last updated (UTC): `{now_utc}`",
    "",
    "| List | Type | Summary | Main Outputs |",
    "| :--- | :--- | :--- | :--- |",
]
for it in items:
    if it["type"] == "dns-blocklist":
        desc = f"{it['domains']:,} domains, {it['tlds']} TLDs, {it['allowlist_overrides']} allow overrides"
        main_out = f"`{it['name']}/adblock.txt`, `domains.txt`, `rpz.txt`, `sing-box.srs`"
    else:
        desc = f"{it['domain_suffix']:,} suffixes, {it['domain']:,} exact, {it['ip_cidr']:,} CIDRs"
        main_out = f"`{it['name']}/sing-box.srs`, `sing-box.json`, `domains.txt`, `ip_cidr.txt`"
    lines.append(f"| **{it['name']}** | `{it['type']}` | {desc} | {main_out} |")

(dist_dir / "MANIFEST.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
PY

echo "==> Done! Artifacts written to ${DIST_DIR}"
