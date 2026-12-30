# Baseline

- Upstream project: MaterialX
- Upstream repo/commit: https://github.com/AcademySoftwareFoundation/MaterialX @ `670d0928feb760bdc7c52f86690aa0837afe35cd`
- Version: MaterialX 1.39.6 API release; website source @ db968d53
- Upstream architecture: Eleventy website + Doxygen C++ API + Markdown specifications
- Complete upstream pipeline: Doxygen XML extraction (API) + website source conversion + Markdown specs -> Nift templates -> Nift publication
- Licences: Apache-2.0 library/docs; CC-BY-4.0 website; experiment tooling Apache-2.0
- Verification: see `../verification/` and `../benchmarks/results.json`.
- Baseline was frozen as source revision + lockfiles/tool versions + measured build commands; generated upstream output is kept on the benchmark host only and summarised in `README.md` and evidence files.
