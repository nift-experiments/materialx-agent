#!/usr/bin/env python3
import json, os, re, shutil, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from bench_common import run_timed, summarize, tree_stats, write_json
EV=Path('/data/evidence/materialx/bench'); EV.mkdir(parents=True,exist_ok=True)
UP=Path('/data/upstream/materialx-v1.39.6'); WEB=Path('/data/upstream/materialx-website')
NF=Path('/data/work/materialx-faithful'); NA=Path('/data/work/materialx-agent')
ARGS=lambda d: f'--website-src /data/upstream/materialx-website --docs-root /data/upstream/materialx/documents --api-json /data/work/api/materialx-v1396 --assets-src /data/upstream/materialx-website/assets'
def clean_up_web():
    shutil.rmtree(WEB/'_site',ignore_errors=True)
def clean_up_build():
    shutil.rmtree(UP/'build-bench',ignore_errors=True)
def build_docs():
    steps=[]; t=run_timed('cmake -S . -B build-bench -G Ninja -DMATERIALX_BUILD_DOCS=ON -DMATERIALX_BUILD_RENDER=OFF -DMATERIALX_BUILD_TESTS=OFF -DMATERIALX_BUILD_PYTHON=OFF',UP); steps.append(('cmake_configure',t['seconds'],t['max_rss_mib']))
    doxy=UP/'build-bench/documents/Doxyfile'
    txt=doxy.read_text()
    if 'CASE_SENSE_NAMES' not in txt:
        txt+='\nCASE_SENSE_NAMES = NO\n'; doxy.write_text(txt)
    t=run_timed('cmake --build build-bench --target MaterialXDocs -j 4',UP); steps.append(('doxygen_generate',t['seconds'],t['max_rss_mib']))
    return steps
def copy_api():
    dst=WEB/'_site/docs/api'; dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.rmtree(dst,ignore_errors=True)
    t0=time.perf_counter(); shutil.copytree(UP/'build-bench/documents/html',dst); return time.perf_counter()-t0
def up_complete():
    clean_up_build(); clean_up_web()
    steps=build_docs()
    c=copy_api(); steps.append(('copy_api_into_site',round(c,3),0))
    t=run_timed('npm run build',WEB); steps.append(('eleventy_site_build',t['seconds'],t['max_rss_mib']))
    return steps
def clean_nift(root):
    for p in [root/'generated',root/'content']:
        if p.exists(): shutil.rmtree(p)
    for x in (root/'.nift').glob('*'):
        if x.name not in ('config.json','tracked.json'):
            if x.is_dir(): shutil.rmtree(x)
            else: x.unlink()
    pub=root/'public'
    for p in pub.glob('*.html'): p.unlink()
    for d in ['docs','documents','images','LogoImages','style']:
        shutil.rmtree(pub/d,ignore_errors=True)
    for f in ['search-index.json','faviconMX.ico']:
        if (pub/f).exists(): (pub/f).unlink()
    # preserve repo-owned assets under public/assets
def nift_prepare(root, stage='all'):
    return run_timed(f'/data/venvs/usd/bin/python scripts/prepare.py {ARGS(root)} --stage {stage}',root)
def nift_build(root, target='--all'):
    return run_timed(f'/root/bin/nift build {target}',root)
res={'project':'materialx','host':'g6-dedicated-4 4vCPU/8GiB us-sea','date':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
# Upstream cold complete 3 runs (Doxygen configure+build+copy+Eleventy)
up_cold=[]; up_stages=[]; api_only=[]; guide_only=[]
for i in range(3):
    steps=up_complete(); up_cold.append(sum(s for _,s,_ in steps)); up_stages.append(steps)
    # API-only approximation: Doxygen steps + copy (no Eleventy)
    api_only.append(sum(s for n,s,_ in steps if n!='eleventy_site_build'))
    # guide-only: Eleventy only with copied API present (fresh _site clean rebuild still needs API present for copy); measure pure eleventy
    clean_up_web(); (WEB/'_site/docs').mkdir(parents=True,exist_ok=True)
    shutil.copytree(UP/'build-bench/documents/html',WEB/'_site/docs/api',dirs_exist_ok=True)
    # don't clean site after copying; measure Eleventy build only
    t=run_timed('npm run build',WEB); guide_only.append(t['seconds'])
res['upstream']={'complete_cold':summarize(up_cold),'api_only_extraction':summarize(api_only),'guide_only_eleventy':summarize(guide_only),'last_stages':up_stages[-1],'output':tree_stats(WEB/'_site')}
# upstream doc edit (website source page) and nav edit
src=WEB/'src/Tools.html'; orig=src.read_text(); ed=[]
for i in range(3):
    src.write_text(orig+'\n<!-- bench -->'); shutil.rmtree(WEB/'_site/style',ignore_errors=True); t=run_timed('npm run build',WEB); ed.append(t['seconds'])
src.write_text(orig)
res['upstream']['guide_edit']=summarize(ed)
nav=WEB/'src/_includes/navigation.html'; orign=nav.read_text(); ne=[]
for i in range(3):
    nav.write_text(orign+'\n<!-- bench -->'); t=run_timed('npm run build',WEB); ne.append(t['seconds'])
nav.write_text(orign)
res['upstream']['navigation_edit']=summarize(ne)
# Nift faithful and agent cold/warm 5 reps (stage breakdown)
for label,root in [('faithful',NF),('agent',NA)]:
    cold=[]; warm=[]; prep_times=[]; build_times=[]; breakdown=[]
    for i in range(5):
        clean_nift(root)
        p=nift_prepare(root); b=nift_build(root); cold.append(p['seconds']+b['seconds']); breakdown.append({'prep':p['seconds'],'nift':b['seconds'],'prep_rss':p['max_rss_mib'],'nift_rss':b['max_rss_mib']})
        p2=nift_prepare(root); b2=nift_build(root); warm.append(p2['seconds']+b2['seconds']); prep_times.append(p2['seconds']); build_times.append(b2['seconds'])
    res[label]={'cold':summarize(cold),'warm_nochange':summarize(warm),'prep_nochange':summarize(prep_times),'nift_nochange':summarize(build_times),'cold_breakdown':breakdown,'output':tree_stats(root/'public')}
    # Nift template edit (no prep needed)
    te=[]; tpl=root/'templates/guide.html'; origt=tpl.read_text()
    for i in range(5):
        tpl.write_text(origt+'\n<!-- bench -->'); t=run_timed('/root/bin/nift build --all',root); te.append(t['seconds'])
    tpl.write_text(origt); res[label]['template_edit_nift']=summarize(te)
    # nav/sidebar template edit affects all guide/docs pages
    # targeted single guide and API page
    tg=[]; ta=[]
    for i in range(5):
        tg.append(run_timed('/root/bin/nift build index',root)['seconds'])
        ta.append(run_timed('/root/bin/nift build docs/api/class_type_desc',root)['seconds'])
    res[label]['targeted_guide']=summarize(tg); res[label]['targeted_api_page']=summarize(ta)
    # search index stage
    ss=[]
    for i in range(5):
        ss.append(run_timed(f'/data/venvs/usd/bin/python scripts/prepare.py {ARGS(root)} --stage search',root)['seconds'])
    res[label]['search_index']=summarize(ss)
    # guide edit: modify upstream website source (shared input), run prep all + nift (agent & faithful)
    gs=WEB/'src/Tools.html'; origg=gs.read_text(); ge=[]; gn=[]
    for i in range(3):
        gs.write_text(origg+'\n<!-- bench edit -->'); p=nift_prepare(root); b=nift_build(root); ge.append(p['seconds']+b['seconds']); gn.append(b['seconds'])
    gs.write_text(origg); res[label]['guide_edit_complete']=summarize(ge); res[label]['guide_edit_nift_only']=summarize(gn)
    # API normalisation edit: modify generated API source JSON? Use API json copied? benchmark pipeline extraction separate from Doxygen; measure extractor+api_build+prep api+nift
    # API symbol source change with Doxygen full is expensive; measure XML->JSON increment (re-run extractor on unchanged XML) + api stage + nift
    api_prep=[]; api_nift=[]
    for i in range(3):
        t0=run_timed('/data/venvs/usd/bin/python /data/work/doxygen_extract.py --xml /data/upstream/materialx-v1.39.6/build-docs/documents/doxygen_xml --out /data/work/api/materialx-v1396 --source-url https://github.com/AcademySoftwareFoundation/MaterialX/blob/670d0928feb760bdc7c52f86690aa0837afe35cd',Path('/data/work'))
        p=nift_prepare(root,'api'); api_prep.append(t0['seconds']+p['seconds'])
        # Nift targeted api page
        api_nift.append(run_timed('/root/bin/nift build docs/api/class_type_desc',root)['seconds'])
    res[label]['api_extract_and_prep']=summarize(api_prep); res[label]['api_targeted_nift']=summarize(api_nift)
# initial JS
def initial(root,page='index.html'):
    p=root/page; s=p.read_text(errors='replace'); srcs=re.findall(r'<script[^>]+src="([^"]+)"',s); tot=0; det=[]
    for src in srcs:
        if src.startswith(('http:','https:')): continue
        q=root/src.lstrip('/') if src.startswith('/') else p.parent/src
        if q.exists(): tot+=q.stat().st_size; det.append([src,q.stat().st_size])
    return {'initial_js_bytes':tot,'scripts':det}
res['upstream']['initial_js']=None
for label,root in [('faithful',NF),('agent',NA)]: res[label]['initial_js']=initial(root/'public') if label=='faithful' else initial(root/'public')
# clean rebuild left
for root in [NF,NA]: nift_prepare(root); nift_build(root)
write_json(EV/'results.json',res)
print(json.dumps({k:(v if not isinstance(v,dict) else {kk:vv for kk,vv in v.items() if kk in ('complete_cold','api_only_extraction','guide_only_eleventy','cold','warm_nochange','prep_nochange','nift_nochange','template_edit_nift','targeted_guide','targeted_api_page','search_index','guide_edit_complete','api_extract_and_prep','api_targeted_nift','guide_edit','navigation_edit','initial_js','output','last_stages') and kk!='output' and kk!='last_stages'}) for k,v in res.items() if isinstance(v,dict) and k not in ('host','date')},indent=1))
