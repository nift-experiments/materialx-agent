# Attribution and licence

This is an unofficial Nift Labs experimental migration created for Operation Imagineering. It is not affiliated with, authorised by, sponsored by or endorsed by MaterialX or any related company or foundation.

## Upstream project

- Repository: https://github.com/AcademySoftwareFoundation/MaterialX
- Pinned revision: `670d0928feb760bdc7c52f86690aa0837afe35cd`
- Documentation/release: MaterialX 1.39.6 API release; website source @ db968d53
- Stack: Eleventy website + Doxygen C++ API + Markdown specifications
- Pipeline: Doxygen XML extraction (API) + website source conversion + Markdown specs -> Nift templates -> Nift publication
- Licence summary: Apache-2.0 library/docs; CC-BY-4.0 website; experiment tooling Apache-2.0

## Source and content notices

- API reference source: MaterialX v1.39.6 tag commit 670d0928feb760bdc7c52f86690aa0837afe35cd (Apache-2.0)
- Main website source: materialx-website @ db968d53e8d194da48c89951ad6a588c5b67e750 (CC-BY-4.0; PDF assets excluded and fetched from upstream for local builds)
- Specification and Developer Guide Markdown: MaterialX main-branch documents directory (Apache-2.0); DoxygenAwesome CSS MIT; third-party images retain upstream notices.

## Experiment material

Original migration preparation scripts, Nift templates, client CSS/JS, verification harnesses and benchmark tooling are licensed under Apache-2.0 (`LICENSE`). Upstream documentation, code comments, images, logos and generated API text remain the work of their respective authors and are reproduced only where upstream licensing permits. Where redistribution rights are unclear, upstream content is excluded from the published repository and reconstructed locally from the pinned source.

The migration variant is **agent-optimised**. Measurements and verification are specific to the pinned revisions and the single test host recorded in the evidence files. No upstream maintainers were contacted.
