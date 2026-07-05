#!/usr/bin/env python3
"""Download product manuals (PDF) from the Internet Archive for a RAG demo.

Strategy:
  1. Query IA advancedsearch API for candidate items (device/product manuals).
  2. For each candidate, fetch item metadata, find a single PDF file within a
     sensible size range (small enough for a demo, big enough to be real).
  3. Download it into ./manuals with a clean filename.
  4. Stop once we have TARGET files.
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manuals")
TARGET = 100
MIN_BYTES = 100 * 1024          # skip tiny/garbage PDFs (<100 KB)
MAX_BYTES = 5 * 1024 * 1024     # "a few MB max" -> 5 MB cap
UA = "Mozilla/5.0 (manual-rag-demo; contact jayadev@getprovision.co)"

# Queries aimed at real consumer/product manuals (electronics, appliances, tools...)
QUERIES = [
    'title:("user manual") AND mediatype:texts',
    'title:("owner\'s manual") AND mediatype:texts',
    'title:("instruction manual") AND mediatype:texts',
    'title:("user guide") AND mediatype:texts',
    'title:("service manual") AND mediatype:texts',
    'title:("operating instructions") AND mediatype:texts',
    'subject:("owners manual") AND mediatype:texts',
    'subject:("manual") AND (camera OR printer OR router OR appliance OR television) AND mediatype:texts',
]


def http_get(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def search(query, rows=200):
    params = urllib.parse.urlencode({
        "q": query,
        "fl[]": "identifier",
        "rows": rows,
        "page": 1,
        "output": "json",
        "sort[]": "downloads desc",
    }, doseq=True)
    # doseq turns fl[] list weirdly; build manually instead
    base = "https://archive.org/advancedsearch.php?"
    q = urllib.parse.quote(query)
    url = f"{base}q={q}&fl[]=identifier&rows={rows}&page=1&output=json&sort[]=downloads+desc"
    try:
        data = json.loads(http_get(url))
        return [d["identifier"] for d in data["response"]["docs"]]
    except Exception as e:
        print(f"  search failed for {query!r}: {e}", file=sys.stderr)
        return []


def clean_name(identifier):
    name = re.sub(r"[^A-Za-z0-9._-]", "_", identifier)
    return name[:120]


def pick_pdf(identifier):
    """Return (download_url, size_bytes) for a suitable PDF file, or None."""
    try:
        meta = json.loads(http_get(f"https://archive.org/metadata/{identifier}"))
    except Exception:
        return None
    files = meta.get("files", [])
    server = meta.get("server")
    d1 = meta.get("dir")
    candidates = []
    for f in files:
        name = f.get("name", "")
        if not name.lower().endswith(".pdf"):
            continue
        try:
            size = int(f.get("size", 0))
        except (TypeError, ValueError):
            size = 0
        if size < MIN_BYTES or size > MAX_BYTES:
            continue
        candidates.append((name, size))
    if not candidates:
        return None
    # prefer the smallest qualifying PDF (keeps demo lean)
    candidates.sort(key=lambda x: x[1])
    name, size = candidates[0]
    url = f"https://archive.org/download/{identifier}/{urllib.parse.quote(name)}"
    return url, size


def download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as out:
        out.write(r.read())


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    have = len([f for f in os.listdir(OUT_DIR) if f.endswith(".pdf")])
    seen = set()
    manifest_path = os.path.join(OUT_DIR, "_manifest.jsonl")
    manifest = open(manifest_path, "a")

    for query in QUERIES:
        if have >= TARGET:
            break
        print(f"\n== query: {query}")
        ids = search(query)
        print(f"   {len(ids)} candidates")
        for ident in ids:
            if have >= TARGET:
                break
            if ident in seen:
                continue
            seen.add(ident)
            picked = pick_pdf(ident)
            if not picked:
                continue
            url, size = picked
            fname = clean_name(ident) + ".pdf"
            dest = os.path.join(OUT_DIR, fname)
            if os.path.exists(dest):
                continue
            try:
                download(url, dest)
            except Exception as e:
                print(f"   x {ident}: {e}", file=sys.stderr)
                if os.path.exists(dest):
                    os.remove(dest)
                continue
            # verify it's really a PDF
            with open(dest, "rb") as fh:
                head = fh.read(5)
            if head[:4] != b"%PDF":
                os.remove(dest)
                continue
            have += 1
            print(f"   [{have:3d}/{TARGET}] {fname}  ({size/1024:.0f} KB)")
            manifest.write(json.dumps({
                "identifier": ident, "file": fname, "size": size, "url": url,
            }) + "\n")
            manifest.flush()
            time.sleep(0.2)  # be polite to IA

    manifest.close()
    print(f"\nDONE. {have} PDFs in {OUT_DIR}")


if __name__ == "__main__":
    main()
