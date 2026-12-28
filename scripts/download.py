#!/usr/bin/env python3
"""Download list sources and stage a local hostlist-compiler configuration."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from http.client import IncompleteRead
from pathlib import Path
from socket import EAI_AGAIN, gaierror

ATTEMPTS = 3


def is_transient(error: Exception) -> bool:
    if isinstance(error, urllib.error.HTTPError):
        return error.code in (408, 429, 500, 502, 503, 504)
    if isinstance(error, urllib.error.URLError):
        error = error.reason
    if isinstance(error, gaierror):
        return error.errno == EAI_AGAIN
    return isinstance(error, (TimeoutError, ConnectionError, IncompleteRead))


def download(urls: list[str]) -> bytes:
    last_error = None
    for url in urls:
        req = urllib.request.Request(url, headers={"User-Agent": "dns-routing-lists-builder/1.0"})
        for attempt in range(1, ATTEMPTS + 1):
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = resp.read()
                if not data:
                    raise ValueError(f"Empty response from {url}")
                return data
            except (OSError, IncompleteRead, ValueError) as exc:
                if isinstance(exc, urllib.error.HTTPError):
                    exc.close()
                last_error = exc
                print(f"[download] {url} ({attempt}/{ATTEMPTS}): {exc}", file=sys.stderr)
                if attempt == ATTEMPTS or not is_transient(exc):
                    break
                time.sleep(2 ** attempt)
    raise RuntimeError(f"Failed to download from {urls}") from last_error


def stage_sources(config: Path, output: Path) -> None:
    settings = json.loads(config.read_text(encoding="utf-8"))
    for index, source in enumerate(settings["sources"]):
        url = source["source"]
        if not url.startswith(("https://", "http://")):
            continue
        data = download([url])
        if source.get("type") == "adblock" and not re.search(rb"^\|\|[a-zA-Z0-9.-]+\^", data, re.M):
            raise ValueError(f"No DNS block rules found in {url}")
        path = output.with_suffix(f".{index}.txt")
        path.write_bytes(data)
        source["source"] = str(path)
    output.write_text(json.dumps(settings), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    stage_sources(args.config, args.output)
