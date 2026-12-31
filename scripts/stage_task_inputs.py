#!/usr/bin/env python3
"""Fingerprint external MaterialX website PDF assets for Nift v4.25 cache keys."""
from __future__ import annotations
import hashlib, json, os, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def sha_file(p: Path):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda:f.read(1024*1024),b''): h.update(c)
    return h.hexdigest()
def main():
    assets=Path(os.environ.get('MATERIALX_ASSETS_SRC','/data/upstream/materialx-website/assets'))
    py=os.environ.get('MATERIALX_PYTHON','/data/venvs/usd/bin/python')
    files={}
    if assets.exists():
        for p in sorted(assets.glob('*.pdf')): files[p.name]=[p.stat().st_size,sha_file(p)]
    p=subprocess.run([py,'--version'],capture_output=True,text=True)
    data={'schema':'materialx-external-inputs-v1','assets':{'path':str(assets),'files':files},
          'toolchains':[{'command':[py,'--version'],'returncode':p.returncode,'output':(p.stdout+p.stderr).strip()}]}
    raw=json.dumps(data,sort_keys=True,separators=(',',':')).encode()
    target=ROOT/'.task-inputs.json'
    if target.exists() and target.read_bytes()==raw:
        print(json.dumps({'changed':False,'bytes':len(raw)}))
    else:
        tmp=target.with_suffix('.tmp'); tmp.write_bytes(raw); os.replace(tmp,target)
        print(json.dumps({'changed':True,'bytes':len(raw)}))
if __name__=='__main__': main()
