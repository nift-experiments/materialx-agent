#!/usr/bin/env python3
"""Incremental, dependency-aware MaterialX preparation (Round 2).

Hot no-op/edit paths avoid importing Markdown/BeautifulSoup unless a source
family actually changed. Normalised Doxygen JSON remains the authoritative
API extraction; unchanged assets/search entries/routes are never rewritten.
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from r2lib import read_json, write_json_if_changed, write_text_if_changed, write_bytes_if_changed, load_manifest, save_manifest, sha256_file, prune_empty_dirs

ROOT = Path(__file__).resolve().parents[1]
MODE = json.loads((ROOT/'mode.json').read_text()).get('mode','faithful') if (ROOT/'mode.json').exists() else 'faithful'
PUBLIC = ROOT/'public'; GEN = ROOT/'generated'; CONTENT = ROOT/'content'
API_PREFIX = 'docs/api'

def stat_sig(p: Path):
    st = p.stat()
    return [st.st_size, st.st_mtime_ns]

def tree_sig(root: Path, patterns=None):
    """Return a cheap stat signature; file contents are only read when stats change."""
    root = Path(root); out = {}
    if not root.exists(): return out
    files = [p for p in root.rglob('*') if p.is_file()]
    if patterns is not None:
        files = [p for p in files if any(p.match(x) for x in patterns)]
    for p in sorted(files):
        rel = p.relative_to(root).as_posix(); st = p.stat(); out[rel] = [st.st_size, st.st_mtime_ns]
    return out

def changed_hashes(sig: dict, old_sig: dict, root: Path):
    """Content hash for files whose stat signature changed; returns (hash map, any_changed)."""
    changed = False; res = {}
    for rel, st in sig.items():
        if old_sig.get(rel) == st:
            res[rel] = None
        else:
            changed = True; res[rel] = sha256_file(root/rel)
    if set(old_sig) != set(sig): changed = True
    return res, changed

def hash_files(root: Path, entries):
    out = {}
    for p in entries:
        if p.exists(): out[p.relative_to(root).as_posix()] = sha256_file(p)
    return out

def guides_stage(ws: Path, manifest: dict, stats: dict):
    xs = ws/'src' if (ws/'src').exists() else ws
    data_dir = xs/'_data'
    files = sorted(list(xs.glob('*.html')) + list(data_dir.glob('*')) if data_dir.exists() else list(xs.glob('*.html')))
    files = [p for p in files if p.is_file() and p.name != 'src.json'] + ([xs/'src.json'] if (xs/'src.json').exists() else [])
    sig = {p.relative_to(ws).as_posix(): sha256_file(p) for p in sorted(set(files))}
    prev = manifest.setdefault('guides', {})
    old_sig = prev.get('sig', {}); deleted = sorted(set(old_sig) - set(sig))
    if not deleted and prev.get('sig') == sig and all((GEN/'routes'/(p.stem+'.json')).exists() for p in xs.glob('*.html')):
        return {'changed': False, 'skipped': True}
    t0 = time.perf_counter()
    import prepare_round1 as r1
    res = r1.prepare_guides(ws)
    changed_routes=[]
    for rel in deleted:
        route = Path(rel).stem; rf = GEN/'routes'/(route+'.json')
        if rf.exists(): rf.unlink()
        pub = PUBLIC/(route+'.html')
        if pub.exists(): pub.unlink()
        changed_routes.append(route)
    # changed guide titles/routes (small corpus)
    for p in xs.glob('*.html'):
        if p.stem not in changed_routes: changed_routes.append(p.stem)
    prev['sig'] = sig
    return {'changed': True, **res, 'deleted': len(deleted), 'changed_routes': changed_routes, 'seconds': round(time.perf_counter()-t0, 3)}

def docs_stage(docs_root: Path, manifest: dict):
    md_files = sorted(p for p in docs_root.rglob('*') if p.is_file() and p.suffix in ('.md', '.mdx'))
    img_files = sorted(p for p in docs_root.rglob('*') if p.is_file() and p.suffix.lower() in ('.png','.jpg','.jpeg','.svg','.gif'))
    sig = {p.relative_to(docs_root).as_posix(): sha256_file(p) for p in md_files}
    isig = {p.relative_to(docs_root).as_posix(): [p.stat().st_size, p.stat().st_mtime_ns] for p in img_files}
    prev = manifest.setdefault('docs', {})
    old_sig = prev.get('sig') or {}
    deleted = [rel for rel in old_sig if rel not in sig]
    changed_md = [rel for rel, h in sig.items() if old_sig.get(rel) != h]
    if not deleted and not changed_md and prev.get('isig') == isig and (GEN/'docs.json').exists():
        return {'changed': False, 'skipped': True, 'changed_routes': []}
    t0 = time.perf_counter()
    import prepare_round1 as r1
    imgs_changed = prev.get('isig') != isig
    changed_routes=[]
    res={}
    if deleted and not changed_md and not imgs_changed:
        # Deletion-only update: remove route/output/doc list without re-converting untouched docs.
        old_routes = read_json(GEN/'docs.json', []) or []
        remove_routes=set()
        for rel in deleted:
            p = Path(rel); base = 'documents/Specification' if p.parts[0] == 'Specification' else 'documents/DeveloperGuide'
            remove_routes.add(base + '/' + ('index' if p.stem == 'README' else p.stem))
        write_json_if_changed(GEN/'docs.json', [r for r in old_routes if r not in remove_routes])
        changed_routes=list(remove_routes)
        res={'docs_pages': 0}
    else:
        if old_sig and not imgs_changed and not deleted:
            changed_set = { (docs_root/rel).resolve() for rel,h in sig.items() if old_sig.get(rel)!=h }
            only = changed_set if changed_set else None
        else:
            only = None
        if only is not None:
            res = r1.prepare_docs(docs_root, only=only); res['converted'] = len(only)
            for p0 in only:
                rel0=p0.relative_to(docs_root.resolve()).as_posix(); pp=Path(rel0)
                base='documents/Specification' if pp.parts[0]=='Specification' else 'documents/DeveloperGuide'
                changed_routes.append(base+'/'+('index' if pp.stem=='README' else pp.stem))
        else:
            res = r1.prepare_docs(docs_root)
            # all docs may have changed -> mark all current routes
            for rel0 in sig:
                pp=Path(rel0); base='documents/Specification' if pp.parts[0]=='Specification' else 'documents/DeveloperGuide'
                changed_routes.append(base+'/'+('index' if pp.stem=='README' else pp.stem))
    for rel in deleted:
        p = Path(rel); base = 'documents/Specification' if p.parts[0] == 'Specification' else 'documents/DeveloperGuide'
        route = base + '/' + ('index' if p.stem == 'README' else p.stem)
        rf = GEN/'routes'/(route+'.json')
        if rf.exists(): rf.unlink()
        pub = PUBLIC/(route+'.html')
        if pub.exists(): pub.unlink()
        if route not in changed_routes: changed_routes.append(route)
    prev['sig'] = sig; prev['isig'] = isig
    return {'changed': True, **res, 'deleted': len(deleted), 'changed_routes': changed_routes, 'seconds': round(time.perf_counter()-t0, 3)}

def api_stage(api_json: Path, manifest: dict):
    # Signature: _index + per-compound source JSON stat. Only invoke api_build on changes.
    idx_path = api_json/'_index.json'
    files = sorted(api_json.glob('*.json'))
    sig = {p.name: stat_sig(p) for p in files}
    prev = manifest.setdefault('api', {})
    routes = GEN/'routes'/API_PREFIX
    old_sig = prev.get('sig', {})
    deleted_cids = [Path(k).stem for k in old_sig if k not in sig and k.endswith('.json') and k != '_index.json']
    if prev.get('sig') == sig and (GEN/'api-tracked.json').exists() and routes.exists():
        return {'changed': False, 'skipped': True}
    t0 = time.perf_counter()
    # api_build currently rewrites all route files but write_if_changed avoids mtime churn for unchanged content.
    p = subprocess.run([sys.executable, str(ROOT/'scripts'/'api_build.py'), '--api-json', str(api_json), '--prefix', API_PREFIX, '--label', 'MaterialX', '--tracked-out', str(GEN/'api-tracked.json')], capture_output=True, text=True)
    if p.returncode != 0: raise SystemExit(p.stderr[-3000:])
    try: res = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception: res = {}
    for cid in deleted_cids:
        rid = 'index' if cid == 'indexpage' else cid
        rf = routes/(rid+'.json')
        if rf.exists(): rf.unlink()
        pub = PUBLIC/API_PREFIX/(rid+'.html')
        if pub.exists(): pub.unlink()
    changed_routes=['docs/api/'+('index' if Path(k).stem=='indexpage' else Path(k).stem) for k in sig if prev.get('sig',{}).get(k)!=sig[k] and k!='_index.json']
    changed_routes += ['docs/api/'+x for x in ['annotated','classes','namespaces','files','modules','pages','hierarchy','inherits']]
    prev['sig'] = sig
    return {'changed': True, **res, 'deleted': len(deleted_cids), 'changed_routes': changed_routes, 'seconds': round(time.perf_counter()-t0, 3)}

def sync_assets(website_src: Path, docs_root: Path, assets_src: Path, manifest: dict):
    """Copy assets only when source content changes; never re-read unchanged large PDFs."""
    t0 = time.perf_counter(); prev = manifest.setdefault('assets', {})
    pairs = []
    for d in ['style','images','LogoImages']:
        base = website_src/d
        if base.exists():
            for p in base.rglob('*'):
                if p.is_file(): pairs.append((p, PUBLIC/d/p.relative_to(base)))
    fav = website_src/'faviconMX.ico'
    if fav.exists(): pairs.append((fav, PUBLIC/'faviconMX.ico'))
    if assets_src.exists():
        for p in sorted(assets_src.glob('*.pdf')):
            pairs.append((p, PUBLIC/'assets'/p.name))
    for src_rel, dst_base in [('DoxygenAwesome/doxygen-awesome.css','doxygen-awesome.css'), ('DoxygenAwesome/LICENSE','DoxygenAwesome-LICENSE')]:
        p = docs_root/src_rel
        if p.exists(): pairs.append((p, PUBLIC/'docs'/'api'/dst_base))
    copied = 0; unchanged = 0; newmap = {}; changed = False
    for src, dst in pairs:
        k = f'{src}->{dst.relative_to(ROOT).as_posix()}'
        st = src.stat(); old = prev.get(k)
        if old and old.get('size') == st.st_size and old.get('mtime') == st.st_mtime_ns and dst.exists() and dst.stat().st_size == st.st_size:
            newmap[k] = old; unchanged += 1; continue
        h = sha256_file(src)
        if dst.exists() and dst.stat().st_size == st.st_size and sha256_file(dst) == h:
            newmap[k] = {'size': st.st_size, 'mtime': st.st_mtime_ns, 'sha': h}; unchanged += 1; continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name('.' + dst.name + f'.tmp{os.getpid()}')
        shutil.copyfile(src, tmp); os.replace(tmp, dst)
        newmap[k] = {'size': st.st_size, 'mtime': st.st_mtime_ns, 'sha': h}; copied += 1; changed = True
    manifest['assets'] = newmap
    return {'copied': copied, 'unchanged': unchanged, 'seconds': round(time.perf_counter()-t0, 3), 'changed': changed}

def route_entry(rec, rel):
    if 'id' in rec and 'kind' in rec:
        prefix = rec.get('api_prefix','docs/api'); cid = rec['id']; cidr = 'index' if cid == 'indexpage' else cid
        url = '/' + prefix + '/' + cidr + '.html'; title = rec.get('name') or cid
        members = [m.get('name','') for sec in rec.get('sections',[]) for m in sec.get('members',[])]
        brief = re.sub(r'\s+',' ', re.sub(r'<[^>]+>',' ', rec.get('brief','') or '')).strip()
        return {'u': url, 't': title, 'h': members[:60], 'x': (brief + ' ' + ' '.join(members[:200]))[:4000]}
    if 'index_type' in rec:
        return {'u': '/' + rel[:-5] + '.html', 't': rec.get('title',''), 'h': [], 'x': ' '.join(i.get('name','') for i in rec.get('items',[]))[:4000]}
    if 'body' in rec and 'title' in rec:
        relno = rel[:-5]; body = rec.get('body','') or ''
        text = re.sub(r'\s+',' ', re.sub(r'<[^>]+>',' ', body)).strip()
        heads = [re.sub(r'\s+',' ', re.sub(r'<[^>]+>',' ', h)).strip() for h in re.findall(r'<h[23][^>]*>(.*?)</h[23]>', body, flags=re.S)]
        url = '/' + (relno + '.html' if relno != 'index' else 'index.html')
        return {'u': url, 't': rec.get('title', relno), 'h': heads[:40], 'x': text[:15000]}
    return None

def search_stage(manifest: dict, changed_routes=None):
    t0=time.perf_counter(); cache_path=GEN/'search-cache.json'
    if changed_routes is not None and (PUBLIC/'search-index.json').exists() and cache_path.exists():
        if not changed_routes:
            return {'docs':manifest.get('search',{}).get('docs',0),'parsed':0,'changed':False,'skipped':True,'seconds':round(time.perf_counter()-t0,4)}
        cache=read_json(cache_path,{}) or {}; entries=cache.get('entries',{}); parsed=0
        for route in changed_routes:
            rel=route+'.json'; p=GEN/'routes'/rel
            if not p.exists(): entries.pop(rel,None); continue
            rec=read_json(p,{}) or {}; ent=route_entry(rec,rel); parsed+=1
            if ent: entries[rel]=ent
    else:
        entries={}; parsed=0
        for p in sorted((GEN/'routes').rglob('*.json')):
            rel=p.relative_to(GEN/'routes').as_posix(); rec=read_json(p,{}) or {}
            parsed+=1; ent=route_entry(rec,rel)
            if ent: entries[rel]=ent
    docs=sorted(entries.values(), key=lambda x:x['u']) if False else sorted(entries.values(), key=lambda x:x['u'])
    seen=set(); out=[]
    for e in docs:
        if e['u'] in seen: continue
        seen.add(e['u']); out.append(e)
    write_json_if_changed(cache_path, {'entries':entries}, compact=True)
    write_text_if_changed(PUBLIC/'search-index.json', json.dumps({'version':1,'docs':out},ensure_ascii=False,separators=(',',':')))
    manifest['search']={'docs':len(out)}
    return {'docs':len(out),'parsed':parsed,'changed':True,'seconds':round(time.perf_counter()-t0,3)}

def track_stage(manifest: dict):
    t0 = time.perf_counter()
    tracked = []
    if (GEN/'guides.json').exists():
        for name, meta in json.loads((GEN/'guides.json').read_text()).items():
            tracked.append({'name': name, 'title': meta['title'], 'template': 'templates/guide.html'})
    if (GEN/'docs.json').exists():
        for route in json.loads((GEN/'docs.json').read_text()):
            fp = GEN/'routes'/(route+'.json')
            meta = json.loads(fp.read_text()) if fp.exists() else {}
            tracked.append({'name': route, 'title': meta.get('title', route), 'template': 'templates/guide.html'})
    if (GEN/'api-tracked.json').exists():
        tracked += json.loads((GEN/'api-tracked.json').read_text())
    seen = set(); final = []
    for t in tracked:
        if t['name'] in seen: continue
        seen.add(t['name']); final.append(t)
    changed = write_json_if_changed(ROOT/'.nift'/'tracked.json', {'tracked': final})
    return {'tracked': len(final), 'changed': changed, 'seconds': round(time.perf_counter()-t0, 3)}

def prepare(website_src=None, docs_root=None, api_json=None, assets_src=None, stages='all'):
    website_src = Path(website_src or ROOT/'source'/'website')
    docs_root = Path(docs_root or ROOT/'source'/'MaterialX'/'documents')
    api_json = Path(api_json or ROOT/'source'/'api')
    assets_src = Path(assets_src or ROOT/'source'/'website'/'assets')
    manifest = load_manifest(ROOT)
    old_stage_keys = manifest.get('stage_config')
    cfg = {'website_src': str(website_src), 'docs_root': str(docs_root), 'api_json': str(api_json), 'assets_src': str(assets_src)}
    if old_stage_keys != cfg:
        manifest = {}
        manifest['stage_config'] = cfg
    out = {}; changed_routes=[]
    steps = ['guides','docs','api','assets','search','track'] if stages == 'all' else stages.split(',')
    if 'guides' in steps:
        out['guides'] = guides_stage(website_src, manifest, out); changed_routes += out['guides'].get('changed_routes', [])
    if 'docs' in steps:
        out['docs'] = docs_stage(docs_root, manifest); changed_routes += out['docs'].get('changed_routes', [])
    if 'api' in steps:
        out['api'] = api_stage(api_json, manifest); changed_routes += out['api'].get('changed_routes', [])
    if 'assets' in steps: out['assets'] = sync_assets(website_src, docs_root, assets_src, manifest)
    if 'search' in steps:
        cr = changed_routes if any(k in steps for k in ('guides','docs','api')) else None
        out['search'] = search_stage(manifest, cr)
    if 'track' in steps: out['track'] = track_stage(manifest)
    save_manifest(ROOT, manifest)
    out['mode'] = MODE
    return out

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--website-src'); ap.add_argument('--docs-root'); ap.add_argument('--api-json'); ap.add_argument('--assets-src')
    ap.add_argument('--stage', default='all')
    a = ap.parse_args()
    res = prepare(a.website_src, a.docs_root, a.api_json, a.assets_src, a.stage)
    print(json.dumps(res, indent=2))
