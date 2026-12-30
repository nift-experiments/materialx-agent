# MaterialX — agent-optimised Nift migration

**Operation Imagineering · unofficial Nift Labs experiment · Nift v4.24.0**  
Not affiliated with, authorised by, sponsored by or endorsed by MaterialX or any related company or foundation.

## Pinned inputs and licences

- Upstream: https://github.com/AcademySoftwareFoundation/MaterialX @ `670d0928feb760bdc7c52f86690aa0837afe35cd` (MaterialX 1.39.6 API release; website source @ db968d53)
- Stack: Eleventy website + Doxygen C++ API + Markdown specifications
- Licences: Apache-2.0 library/docs; CC-BY-4.0 website; experiment tooling Apache-2.0
- See `ATTRIBUTION.md`, `upstream-provenance.json` and `LICENSE` (experiment tooling Apache-2.0).
- Website source: https://github.com/AcademySoftwareFoundation/materialx-website @ `db968d53e8d194da48c89951ad6a588c5b67e750`

## Architecture (agent-optimised · agent-primary maintenance)

The same Doxygen XML and documentation sources are rendered through one lightweight Nift docs layout, compact API templates and dependency-free vanilla search/tabs/theme/copy behaviour. The agent layout uses semantic HTML/CSS and ~4 KB JavaScript, with no Eleventy or DoxygenAwesome JS dependency; guide, specification and API content routes remain identical.

Nift remains a build/publication and dependency layer; upstream compilers/parsers/generators listed above continue to own their domains. No Nift core modifications were made.

## Verified results

- Site verification: **0 issues**; route parity 6 expected / ? produced; content mismatches 0; link audit 7253 links / 74 anchors / 0 issues.
- API verification: **0 issues**; 324/324 compound pages, 3322/3322 members, 3322 signatures, 2029/2029 doc-comment checks; 5571 links/28 anchors; negative controls detected 4/4.
- Site negative controls: detected 5/5 (broken_internal_link, broken_anchor, missing_page, missing_search_entry, missing_documentation_page); clean-after-restore: True.

Full structured reports: `verification/verify-site.json`, `verification/verify-api.json`, `verification/negative-site.json`; raw benchmark samples: `benchmarks/results.json`.

## Measured performance (single Linode g6-dedicated-4, 4 dedicated vCPU / 8 GiB, us-sea, Ubuntu 24.04)

- Upstream complete cold: **17.296 s (n=3; range 17.253–17.571)** (Doxygen configure+generate ~16.4 s, API copy into site, Eleventy guide build ~0.91 s); guide-only Eleventy **0.910 s (n=3; range 0.863–0.923)**; guide edit/nav edit ~0.908 s (n=3; range 0.902–0.942); API-symbol edit complete **3.074 s** (one qualified observation).
- Fair Nift complete cold including direct Doxygen XML extraction (**5.873 s (n=3; range 5.864–6.014)**): Doxygen extraction 1.38 s + XML→JSON 0.72 s + prepare 3.59 s + Nift render 0.32 s. Nift-only no-change **0.323 s (n=5; range 0.313–0.332)**, template edit **0.326 s (n=5; range 0.314–0.332)**, targeted guide/API **8.4 ms / 13.0 ms**, search prepare **1.008 s (n=5; range 0.987–1.022)**. API-symbol edit complete (Doxygen XML+extract+api prep+track+Nift) **3.000 s (n=2; range 2.994–3.006)**.
- Output 351 HTML pages, 413 files, 272.5 MB, JS 3.9 KB, CSS 74.7 KB (PDF release assets are ~272 MB in both; HTML/JS/CSS are the maintained publication surface), initial JS 3.9 KB. Verified 324/324 API compounds, 3,322 members/signatures, 2,029 documentation-comment checks, 5,588 API links, 8,161 site links/283 anchors, 6/6 root pages, 13 additional specification/developer-guide pages, 351 search entries.

Medians with sample counts/range are in `benchmarks/results.json`; expensive upstream pipelines are qualified observations as noted. Benchmark scripts are in `verification/` (copied from campaign scripts) and `scripts/`.

## Reproduce

```sh
# 1. Obtain the pinned upstream source and lockfiles (see investigation/EXTERNAL-INPUTS.md)
# 2. Generate the required upstream stage (Sphinx / Doxygen XML / sbt mdoc / Eleventy source / Next build reference)
# 3. Prepare Nift contexts (paths depend on local checkout)
python3 scripts/prepare.py --help   # project-specific options; see investigation/BASELINE.md
# 4. Publish and verify
nift build --all
python3 verification/verify_sites.py --help
```

The published repository intentionally omits generated pages, dependency trees, lock caches and (for Disney) upstream copyrighted content. Upstream build outputs and source checkouts for OpenUSD/Newton are large and acquired from the pinned revisions; Doxygen extraction is performed by `scripts/doxygen_extract.py` where applicable. Full commands and tool versions are recorded in `investigation/BASELINE.md` and the campaign evidence.

## Known divergences and limitations

- MaterialX API reference follows MaterialX v1.39.6 (the release referenced by materialx-website at its pinned commit); specification/developer-guide Markdown comes from pinned MaterialX main documents. PDF release assets are not committed to the experiment repo and are fetched from the pinned website repository for local builds.
- The main website itself links specifications to GitHub Markdown; this migration additionally renders those specification and developer-guide documents as local routes (13 pages) while preserving source links, math delimiters and media.
- Doxygen source-view, member-list and function-index auxiliary pages are represented by structured Nift pages/indexes rather than reproduced one-for-one; API compounds, members, signatures, inheritance, enums, docs and cross-references are verified against Doxygen XML.
- Upstream broken cross-document anchors in MaterialX.PBRSpec.md (e.g. `#node-displacement`, `#node-surfaceunlit`) are repaired in migration output to the actual anchors in MaterialX.StandardNodes; non-Markdown repository links are pointed at the pinned GitHub commit.

## Maintenance and reproduction notes

- Main migration workbook: `MIGRATION.md`; operational handover: `HANDOVER.md`; agent instructions: `AGENTS.md`.
- Incremental behaviour uses Nift tracked-page/dependency state; generated contexts, outputs, subject caches and large acquired inputs are not committed.
- See `investigation/` for baseline, external inputs, parity contract, known divergences and status.

## Licence

Experiment tooling, templates and newly authored scripts: Apache-2.0. Upstream content remains under its upstream licence/notice; see `ATTRIBUTION.md`.
