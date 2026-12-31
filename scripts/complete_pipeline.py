#!/usr/bin/env python3
"""CMake-equivalent Doxygen XML + API JSON extraction for the pinned MaterialX corpus.

Uses the header list from documents/CMakeLists.txt MATERIALX_DOXYGEN_SOURCE_FOLDERS and
documents/DeveloperGuide/MainPage.md; produces XML-only Doxygen output then normalised API JSON.
"""
from __future__ import annotations
import argparse, json, re, shutil, subprocess, sys, time
from pathlib import Path

FOLDERS = ['MaterialXCore','MaterialXFormat','MaterialXGenShader','MaterialXGenShader/Nodes','MaterialXGenGlsl','MaterialXGenGlsl/Nodes','MaterialXGenSlang','MaterialXGenOsl','MaterialXGenMdl','MaterialXRender','MaterialXRenderHw','MaterialXRenderGlsl','MaterialXRenderOsl']

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--materialx-root',required=True)
    ap.add_argument('--out-api',required=True)
    ap.add_argument('--work-dir',default='/tmp/materialx-doxygen-r8')
    ap.add_argument('--source-url',default='https://github.com/AcademySoftwareFoundation/MaterialX/blob/670d0928feb760bdc7c52f86690aa0837afe35cd')
    ap.add_argument('--extractor',default=str(Path(__file__).resolve().parent/'doxygen_extract.py'))
    a=ap.parse_args(); root=Path(a.materialx_root); work=Path(a.work_dir); t0=time.perf_counter()
    shutil.rmtree(work,ignore_errors=True); work.mkdir(parents=True)
    inputs=[str(root/'documents/DeveloperGuide/MainPage.md')]
    for f in FOLDERS: inputs += sorted(str(p) for p in (root/'source'/f).glob('*.h'))
    s=(root/'documents/Doxyfile.in').read_text()
    s=s.replace('${DOXYGEN_INPUT_STR}',' '.join(inputs)).replace('${DOXYGEN_OUTPUT_DIR}',str(work)).replace('${DOXYGEN_HTML_OUTPUT_DIR}','html')
    s=s.replace('${MATERIALX_MAJOR_VERSION}','1').replace('${MATERIALX_MINOR_VERSION}','39').replace('${MATERIALX_BUILD_VERSION}','6').replace('${PROJECT_SOURCE_DIR}',str(root))
    s=re.sub(r'(?m)^(PROJECT_LOGO|HTML_EXTRA_STYLESHEET)\s*=.*$',r'\1 =',s)
    s=re.sub(r'(?m)^GENERATE_HTML\s*=.*$','GENERATE_HTML = NO',s)
    if not re.search(r'(?m)^GENERATE_HTML\s*=',s): s+='\nGENERATE_HTML = NO\n'
    s=re.sub(r'(?m)^HAVE_DOT\s*=.*$','HAVE_DOT = NO',s)
    if not re.search(r'(?m)^HAVE_DOT\s*=',s): s+='\nHAVE_DOT = NO\n'
    s=re.sub(r'(?m)^GENERATE_XML\s*=.*$','GENERATE_XML = YES',s)
    cfg=work/'Doxyfile'; cfg.write_text(s)
    d0=time.perf_counter(); subprocess.run(['doxygen',str(cfg)],cwd=str(root),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True); dx=time.perf_counter()-d0
    e0=time.perf_counter(); subprocess.run([sys.executable,a.extractor,'--xml',str(work/'doxygen_xml'),'--out',a.out_api,'--source-url',a.source_url],check=True); ex=time.perf_counter()-e0
    print(json.dumps({'ok':True,'doxygen_s':round(dx,3),'extract_s':round(ex,3),'seconds':round(time.perf_counter()-t0,3),'api':str(a.out_api)}))
if __name__=='__main__': main()
