#!/usr/bin/env python3
"""Complete preparation for the MaterialX Nift migration.

Stages: documentation Markdown conversion, Doxygen JSON API contexts, static
assets, search index and Nift tracking. Doxygen remains the C++ API extractor;
Nift owns the published HTML and dependency graph.
"""
from __future__ import annotations
import argparse, json, os, re, shutil, time, datetime, html
from pathlib import Path
from urllib.parse import urljoin
import markdown, yaml
from bs4 import BeautifulSoup
from pygments.formatters import HtmlFormatter
from pygments import highlight
from pygments.lexers import get_lexer_by_name

ROOT = Path(__file__).resolve().parents[1]
MODE = json.loads((ROOT/'mode.json').read_text()).get('mode','faithful') if (ROOT/'mode.json').exists() else 'faithful'
PUBLIC = ROOT/'public'; GEN = ROOT/'generated'; CONTENT = ROOT/'content'
API_PREFIX='docs/api'
SITE_TITLE='MaterialX'
VERSION='1.39.6'

def write_if_changed(path: Path, data: bytes) -> bool:
    if path.exists():
        try:
            if path.read_bytes() == data: return False
        except OSError: pass
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f'.{path.name}.tmp{os.getpid()}'); tmp.write_bytes(data); os.replace(tmp, path); return True

def write_text(path: Path, text: str) -> bool:
    return write_if_changed(path, text.encode('utf-8'))

def clean(s): return re.sub(r'\s+', ' ', s or '').strip()

def slugify(value, separator='-'):
    value = value.lower().strip()
    value = re.sub(r'[^\w\s-]', '', value)
    value = re.sub(r'[\s]+', separator, value)
    return re.sub(r'-+', separator, value).strip(separator) or 'section'

# ---------------- guides (upstream website source) ----------------
def display_date(v):
    if isinstance(v, str): v = datetime.date.fromisoformat(v)
    return f"{v.strftime('%B')} {v.day}, {v.year}"

def prepare_guides(website_src: Path):
    t0=time.perf_counter()
    ws = website_src/'src' if (website_src/'src').exists() else website_src
    data_dir = ws/'_data'
    version = json.loads((data_dir/'materialx.json').read_text())['version']
    announcements = yaml.safe_load((data_dir/'announcements.yaml').read_text()) or []
    events = yaml.safe_load((data_dir/'events.yaml').read_text()) or []
    ann=[]; ev=[]
    for i,item in enumerate(announcements):
        d = item.get('date'); ds = display_date(d) if isinstance(d,(str,datetime.date)) else ''
        if item.get('version'):
            rel=f'<a href="https://github.com/AcademySoftwareFoundation/MaterialX/releases/tag/v{html.escape(str(item["version"]))}">MaterialX Version {html.escape(str(item["version"]))} release page</a>'
            if i==0:
                ann.append(f'<em>{ds}:</em><br><strong>MaterialX Library v{html.escape(str(item["version"]))} has been released</strong>. {item.get("summary","")} Please see the {rel} on the MaterialX GitHub for further details, and visit the <a href="https://github.com/AcademySoftwareFoundation/MaterialX">MaterialX GitHub repository</a> to download the latest library source code, documentation and examples.')
            else:
                ann.append(f'<em>{ds}:</em> MaterialX Library v{html.escape(str(item["version"]))} has been released. {item.get("summary","")} Please see the {rel} on the MaterialX GitHub for further details.')
        else:
            ann.append(f'<em>{ds}:</em> {item.get("text","")}')
    for item in events:
        d=item.get('date'); ds=display_date(d) if isinstance(d,(str,datetime.date)) else ''
        s=f'<em>{ds} - </em><a href="{html.escape(str(item.get("host_url","")))}">{html.escape(str(item.get("host","")))}</a> {html.escape(str(item.get("session","")))}<br><strong>{html.escape(str(item.get("title","")))}</strong>'
        if item.get('talk'): s += f', "{html.escape(str(item["talk"]))}"'
        if item.get('slides'): s += f'<br>(<a href="{html.escape(str(item["slides"]))}">Slide Deck PDF</a>)'
        if item.get('video'): s += f'&nbsp;(<a href="{html.escape(str(item["video"]))}">Presentation Video</a>)'
        ev.append(s)
    tracked=[]; routes={}
    for p in sorted(ws.glob('*.html')):
        raw=p.read_text(encoding='utf-8')
        m=re.match(r'^---\s*\n(.*?)\n---\s*\n', raw, re.S)
        meta=yaml.safe_load(m.group(1)) if m else {}
        body=raw[m.end():] if m else raw
        if p.name=='index.html':
            body=re.sub(r'<section id="Announcements">.*?</section>', '<section id="Announcements"><h2>Announcements</h2><div><p>' + '<br><br>'.join(ann) + '</p></div></section>', body, flags=re.S)
            body=re.sub(r'<section id="Events">.*?</section>', '<section id="Events"><h2>Events</h2><div><p>' + '<br><br>'.join(ev) + '</p></div></section>', body, flags=re.S)
            body=body.replace('{{ materialx.version }}', version)
            body=re.sub(r'\{\{.*?\}\}', '', body)
        name=p.stem
        title=meta.get('title') or name
        heading=meta.get('heading') or ''
        rec={'name':name,'title':title,'heading':heading,'version':version,'toc':[],'body':body.strip(),
             'canonical':f'https://materialx.org/{p.name}','description':'MaterialX documentation'}
        write_text(GEN/'routes'/(name+'.json'), json.dumps(rec, ensure_ascii=False, separators=(',',':')))
        tracked.append({'name':name,'title':title,'template':'templates/guide.html' if MODE=='faithful' else 'templates/guide.html'})
        routes[name]=rec
    write_text(GEN/'guides.json', json.dumps({k:{'title':v['title']} for k,v in routes.items()}, indent=1))
    return {'pages':len(routes),'seconds':round(time.perf_counter()-t0,3)}

# ---------------- repository docs (specification + developer guides) ----------------
def prepare_docs(docs_root: Path, only=None):
    t0=time.perf_counter()
    tracked=[]; out_pages={}; anchor_routes={}; all_routes=[]
    for sub,label,route_base in [('Specification','Specification','documents/Specification'),('DeveloperGuide','Developer Guide','documents/DeveloperGuide')]:
        d0=docs_root/sub
        if not d0.exists(): continue
        for f0 in sorted(d0.glob('*.md')):
            route0=f'{route_base}/'+('index' if f0.stem=='README' else f0.stem)
            raw0=f0.read_text(encoding='utf-8')
            anch=set(re.findall(r'<a[^>]+(?:id|name)="([^"]+)"', raw0))
            for hm in re.finditer(r'^#{1,6}\s+(.+)$', raw0, re.M):
                anch.add(slugify(re.sub(r'[`*_]','',hm.group(1)).strip()))
            anchor_routes[route0]=anch
    for sub,label,route_base in [('Specification','Specification','documents/Specification'),('DeveloperGuide','Developer Guide','documents/DeveloperGuide')]:
        d=docs_root/sub
        if not d.exists(): continue
        for p in sorted(d.glob('*.md')):
            route_all=f'{route_base}/'+('index' if p.stem=='README' else p.stem)
            all_routes.append(route_all)
            if only is not None and p.resolve() not in only:
                continue
            raw=p.read_text(encoding='utf-8')
            # preserve math; Python-Markdown escapes HTML code properly
            md=markdown.Markdown(extensions=['extra','sane_lists','toc','fenced_code','codehilite'], extension_configs={
                'toc':{'slugify': lambda v,sep: slugify(v,sep)},
                'codehilite':{'guess_lang':False,'css_class':'highlight'}})
            body=md.convert(raw)
            soup=BeautifulSoup(body,'html.parser')
            # rewrite relative markdown links to local rendered doc routes
            import posixpath
            for a in soup.find_all('a', href=True):
                href=a['href']
                if href.startswith(('http:','https:','#','mailto:')): continue
                frag=''
                base_href=href
                if '#' in href:
                    base_href, frag = href.split('#',1)
                    frag='#'+frag
                if base_href.startswith('/'):
                    rebase=base_href
                else:
                    # source markdown path relative to 'documents' corpus root
                    src_rel=p.relative_to(docs_root).as_posix()
                    rebase='documents/'+posixpath.normpath(posixpath.join(posixpath.dirname(src_rel), base_href))
                    if rebase.startswith('../'): rebase=rebase[3:]
                if rebase.endswith(('.md','.mdx')):
                    route=rebase[:-3]
                    if route.endswith('/README') or route=='README':
                        route=route[:-5]+'index' if route.endswith('/README') else 'index'
                    a['href']='/'+route+'.html'+frag
                else:
                    # non-markdown repository asset/source reference -> pinned GitHub link
                    url='https://github.com/AcademySoftwareFoundation/MaterialX/blob/670d0928feb760bdc7c52f86690aa0837afe35cd/'+rebase+frag
                    a['href']=url
            for img in soup.find_all('img', src=True):
                src=img['src']
                if src.startswith(('http:','https:','data:','/')): continue
                rel=(p.parent/src).resolve()
                try:
                    r=rel.relative_to(docs_root.resolve()).as_posix()
                    img['src']='/documents/'+r
                except ValueError: pass
            # repair cross-document anchors that upstream links to the wrong specification page
            for a in soup.find_all('a', href=True):
                href=a['href']
                if href.startswith('/documents/') and '#' in href:
                    path,frag=href.split('#',1)
                    route0=path.lstrip('/')
                    if route0.endswith('.html'): route0=route0[:-5]
                    if frag not in anchor_routes.get(route0,set()):
                        fixed=False
                        for r2,anch2 in anchor_routes.items():
                            if frag in anch2:
                                a['href']='/'+r2+'.html#'+frag; fixed=True; break
                        if not fixed:
                            nf=re.sub(r'[^a-z0-9]','',frag.lower())
                            for r2,anch2 in anchor_routes.items():
                                for af in anch2:
                                    if re.sub(r'[^a-z0-9]','',af.lower())==nf:
                                        a['href']='/'+r2+'.html#'+af; fixed=True; break
                                if fixed: break
            html_body=''.join(str(x) for x in soup.contents)
            name=p.stem
            route=f'{route_base}/{name}'
            if name=='README': route=f'{route_base}/index'
            h1=soup.find(['h1','h2'])
            title=clean(h1.get_text(' ',strip=True)) if h1 else name
            toc=[{'id':h.get('id'),'text':clean(h.get_text(' ',strip=True)),'depth':int(h.name[1])} for h in soup.find_all(['h2','h3']) if h.get('id')]
            rec={'name':route.replace('/','_'),'title':title,'heading':'','body':html_body,'toc':toc,'doc_family':label,
                 'canonical':f'https://materialx.org/{route}.html','description':f'MaterialX {label}: {title}'}
            write_text(GEN/'routes'/(route+'.json'), json.dumps(rec, ensure_ascii=False, separators=(',',':')))
            tracked.append({'name':route,'title':title,'template':'templates/guide.html'})
            out_pages[route]={'title':title,'body':html_body}
            # copy referenced local media
            for img in soup.find_all('img', src=True):
                src=img['src']
                if src.startswith('/documents/'):
                    relpath=src[len('/documents/'):]
                    srcfile=docs_root/relpath
                    if srcfile.is_file():
                        write_if_changed(PUBLIC/'documents'/relpath, srcfile.read_bytes())
            for a in soup.find_all('a', href=True):
                if a['href'].endswith('.html') and a['href'].startswith('/documents/'):
                    pass
    write_text(GEN/'docs.json', json.dumps(all_routes, indent=1))
    return {'docs_pages':len(out_pages),'seconds':round(time.perf_counter()-t0,3)}

# ---------------- assets ----------------
def publish_assets(website_src: Path, docs_root: Path, assets_src: Path | None):
    t0=time.perf_counter(); stats={'copied':0,'unchanged':0,'bytes':0}
    def cp(src,dest):
        if not src.exists(): return
        data=src.read_bytes()
        if write_if_changed(dest,data): stats['copied']+=1; stats['bytes']+=len(data)
        else: stats['unchanged']+=1
    for d in ['style','images','LogoImages']:
        base=website_src/d
        if base.exists():
            for p in base.rglob('*'):
                if p.is_file(): cp(p, PUBLIC/d/p.relative_to(base))
    cp(website_src/'faviconMX.ico', PUBLIC/'faviconMX.ico')
    if assets_src and assets_src.exists():
        for p in assets_src.glob('*.pdf'):
            cp(p, PUBLIC/'assets'/p.name)
    # Doxygen awesome css from upstream docs
    for f in ['DoxygenAwesome/doxygen-awesome.css','DoxygenAwesome/LICENSE']:
        p=docs_root/f
        if p.is_file(): cp(p, PUBLIC/'docs/api'/('doxygen-awesome.css' if f.endswith('css') else 'DoxygenAwesome-LICENSE'))
    return {**stats,'seconds':round(time.perf_counter()-t0,3)}

# ---------------- search ----------------
def build_search():
    t0=time.perf_counter(); docs=[]; seen=set()
    route_root=GEN/'routes'
    for p in sorted(route_root.rglob('*.json')):
        try: rec=json.loads(p.read_text(encoding='utf-8'))
        except Exception: continue
        # API compounds and index pages
        if 'id' in rec and 'kind' in rec:
            prefix=rec.get('api_prefix','docs/api')
            cid=rec['id']; cidr='index' if cid=='indexpage' else cid; url='/'+prefix+'/'+cidr+'.html'
            if cid in seen: continue
            seen.add(cid)
            title=rec.get('name') or cid
            members=[]
            for sec in rec.get('sections',[]):
                for m in sec.get('members',[]):
                    members.append(m.get('name',''))
            brief=clean(BeautifulSoup(rec.get('brief',''),'html.parser').get_text(' '))
            docs.append({'u':url,'t':title,'h':members[:60],'x':(brief+' '+' '.join(members[:200]))[:4000]})
        elif 'index_type' in rec:
            prefix=rec.get('api_prefix','docs/api'); name=rec.get('index_type')
            # find matching route file name for url by stripping route root
            rel=p.relative_to(route_root).as_posix()[:-5]
            url='/'+rel+'.html'
            docs.append({'u':url,'t':rec.get('title',''),'h':[],'x':' '.join(i.get('name','') for i in rec.get('items',[]))[:4000]})
        elif 'body' in rec and 'title' in rec:
            rel=p.relative_to(route_root).as_posix()[:-5]
            # route names: index -> /index.html, docs paths -> /<name>.html
            soup=BeautifulSoup(rec['body'],'html.parser')
            text=clean(soup.get_text(' ',strip=True))
            heads=[clean(x.get_text(' ',strip=True)) for x in soup.find_all(['h2','h3'])]
            url='/' + (rel+'.html' if rel!='index' else 'index.html')
            if url in seen: continue
            seen.add(url)
            docs.append({'u':url,'t':rec.get('title',rel),'h':heads[:40],'x':text[:15000]})
    data=json.dumps({'version':1,'docs':docs}, ensure_ascii=False, separators=(',',':'))
    write_text(PUBLIC/'search-index.json', data)
    return {'docs':len(docs),'index_bytes':len(data.encode()),'seconds':round(time.perf_counter()-t0,3)}

def merge_tracked(extra_lists):
    tracked=[]
    for lst in extra_lists:
        if isinstance(lst, list):
            tracked.extend(lst)
        elif lst and Path(lst).exists():
            tracked.extend(json.loads(Path(lst).read_text()))
    # dedupe by name
    seen=set(); final=[]
    for t in tracked:
        if t['name'] in seen: continue
        seen.add(t['name']); final.append(t)
    write_text(ROOT/'.nift'/'tracked.json', json.dumps({'tracked':final}, indent=2))
    return len(final)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--website-src', default=str(ROOT/'source'/'website'))
    ap.add_argument('--docs-root', default=str(ROOT/'source'/'MaterialX'/'documents'))
    ap.add_argument('--api-json', default=str(ROOT/'source'/'api'))
    ap.add_argument('--assets-src', default=str(ROOT/'source'/'website'/'assets'))
    ap.add_argument('--stage', default='all', choices=['all','guides','docs','api','assets','search','track'])
    args=ap.parse_args()
    out={}
    if args.stage in ('all','guides'): out['guides']=prepare_guides(Path(args.website_src))
    if args.stage in ('all','docs'): out['docs']=prepare_docs(Path(args.docs_root))
    if args.stage in ('all','api'):
        import subprocess, sys
        t0=time.perf_counter()
        p=subprocess.run([sys.executable, str(ROOT/'scripts'/'api_build.py'), '--api-json', args.api_json, '--prefix', API_PREFIX, '--label', 'MaterialX', '--tracked-out', str(GEN/'api-tracked.json')], capture_output=True, text=True)
        if p.returncode!=0: raise SystemExit(p.stderr[-2000:])
        out['api']=json.loads(p.stdout.strip().splitlines()[-1]); out['api']['seconds']=round(time.perf_counter()-t0,3)
    if args.stage in ('all','assets'): out['assets']=publish_assets(Path(args.website_src), Path(args.docs_root), Path(args.assets_src))
    if args.stage in ('all','search'): out['search']=build_search()
    if args.stage in ('all','track'):
        guide_tracked=[]
        if (GEN/'guides.json').exists():
            for name,meta in json.loads((GEN/'guides.json').read_text()).items():
                guide_tracked.append({'name':name,'title':meta['title'],'template':'templates/guide.html'})
        docs_tracked=[]
        if (GEN/'docs.json').exists():
            for route in json.loads((GEN/'docs.json').read_text()):
                meta=json.loads((GEN/'routes'/(route+'.json')).read_text()) if (GEN/'routes'/(route+'.json')).exists() else {}
                docs_tracked.append({'name':route,'title':meta.get('title',route),'template':'templates/guide.html'})
        out['tracked']=merge_tracked([guide_tracked, docs_tracked, GEN/'api-tracked.json'])
    print(json.dumps({'mode':MODE, **out}, indent=2))

if __name__=='__main__': main()
