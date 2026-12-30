#!/usr/bin/env python3
"""Complete dependency-aware MaterialX publication (Round 2)."""
from __future__ import annotations
import argparse, json, re, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parents[1]
NIFT = '/root/bin/nift' if Path('/root/bin/nift').exists() else '/home/nick/.local/bin/nift'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--website-src'); ap.add_argument('--docs-root'); ap.add_argument('--api-json'); ap.add_argument('--assets-src')
    ap.add_argument('--nift', default=NIFT); ap.add_argument('--all', action='store_true'); ap.add_argument('--stage', default='all')
    a = ap.parse_args()
    t0 = time.perf_counter()
    import prepare2
    prep = prepare2.prepare(a.website_src, a.docs_root, a.api_json, a.assets_src, a.stage)
    p = subprocess.run([a.nift, 'build'] + (['--all'] if a.all else []), cwd=ROOT, text=True, capture_output=True)
    if p.returncode != 0:
        sys.stderr.write(p.stdout + p.stderr); raise SystemExit(p.returncode)
    m = re.search(r'📦 (\d+) files? (?:re)?built', p.stdout)
    arr = re.search(r'time taken: ([\d.]+) seconds', p.stdout)
    print(json.dumps({'ok': True, 'prep': prep, 'rebuilt': int(m.group(1)) if m else 0, 'nift_seconds': float(arr.group(1)) if arr else None, 'seconds': round(time.perf_counter()-t0, 4)}))
if __name__ == '__main__': main()
