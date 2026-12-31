# Round 9 — engineering, certification and task caching

Compact durable execution evidence for Round 9 is in `benchmarks/round9-results.json` and `verification/round9-*.json`; campaign-wide raw evidence is in the Operation Imagineering campaign `evidence/round9/` directory.

## Round 9 changes and results
- Fixed `scripts/complete_pipeline.py` Doxygen configuration to disable HTML generation and Graphviz; complete pipeline runs in **~4.6–4.9 s** including publication (target <5 s met with upstream PDF assets).
- Fresh verification: 351 pages, 324 API compounds / 3,322 members/signatures / 2,029 docs probes, 0 API issues, 4/4 API negative controls; site verification 0 issues and 5/5 site negative controls after fixing verifier wrapper selection; PDF asset links resolved from pinned upstream website assets.
- Structural API mutations (add/rename/delete/inheritance) matched clean rebuilds and restored baselines; incremental/mutation suite 9/9; task caching with corruption recovery verified.

## Task runner (Nift v4.25.0)
`stage-external-inputs` (where required) runs uncached and content-hashes every external source tree, toolchain identity and environment value into `.task-inputs.json`, which is a declared input of the cached `publish` task. External edits with preserved mtimes therefore invalidate publication; reverting restores the prior cache hit. Cache schema version is recorded in `verification/task-cache-schema.json`. Where no external inputs exist, local authored sources, scripts, templates, schema file and toolchains are declared directly.

Tested: clean execution, unchanged up-to-date, deleted-output restoration, local-state loss restoration, preserved-mtime input change and revert, corrupt cache object detection (`cache verify` fails) with `cache-corrupt` fallback execution and correct output, relocated worktree cache reuse, and (for selected small variants) cross-machine restoration on a second Linux host with matching toolchain identity. Cache stores remain local under `.nift/task-cache/`; no external mutable deployment state is cached.
