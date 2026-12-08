---
type: "project-page"
project: "African Stability Index"
section: "08 Status and Roadmap"
status: "live"
created: "2026-12-07"
updated: "2026-12-07"
---

# ASI Structure Evaluation

> [!abstract] Goal
> Look at how the project is laid out and what the site makes a reader download, make the trims that change nothing
> a reader sees, and list the bigger moves with their cost, for the owner to choose from.

## Why it exists

The owner, 2026-12-07: "evaluate project structure, optimize efficiency", with the option "safe trims and a written
evaluation". Every figure below was measured on that date.

## What was trimmed (2026-12-07)

| Trim | Effect |
| --- | --- |
| The links between states deleted, with their stage, registry, module, tests and map layers | 480 lines and 7 files fewer; one less file on every map load (`links.json`) |
| `sections.json` waits until a country is first opened; the 54 names it carried for the map, the country list and the panel's title now come in `meta.json` (+1.1 kB) | 499 kB (75 kB compressed) off the first load |
| `places.json` (cities and towns) waits until "Cities and towns" is switched on, as it is off by default | 220 kB (27 kB compressed) off the first load |
| The History's file (19 kB) loads only when a reader opens a History | nothing added to the first load |
| A dynamic import that could not split anything (`customIndex.ts` → `explore/model.ts`, already in the main bundle) made static | the build's warning gone |
| The test that no file still imports the old results path walked every folder, two virtual environments (39,000 files) and `node_modules` included; it now skips hidden folders and build output. `test_ssot.py` lists and parses the files once per run, not once per constant | that test from 238 s to 3 s; the Python suite from 5 min 19 s to 1 min 16 s |
| `verify/rebuild.py` copied the whole repository (the site, `.git` and a second virtual environment included) to a scratch folder before rerunning three stages that read none of it; it now copies only what they read | `python -m verify.run` from over 10 minutes to 4 min 26 s |

**The first load** was the page, its script and style, the map chunk, `meta`, `stability`, `sections`, `countries`,
`world`, `borders`, `places` and `links`. It is now the same without `sections`, `places` and `links`: about
**100 kB less over the wire and 0.7 MB less to parse**.

**Dead code:** none left. A scan of every top-level function and class in `asi/` and the stages, of every module's
importers, and of the site's exports found nothing unused. The site's `tsconfig.json` already refuses unused locals
and parameters, and git tracks no build output or caches.

**Docs:** [ASI 03 Pipeline](<../ASI 03 Pipeline.md>) was empty; it now holds the stages, the data flow, how to run
them and the sizes.

## What is sound and should stay

- **One numbered script per output**, each reading only what an earlier stage wrote or a locked source. Easy to rerun
  one piece, and `verify/rebuild.py` holds stages 2 and 3 to byte-for-byte reproduction.
- **Verification that imports none of the pipeline's code**, enforced by an AST test. The History's layer follows it.
- **Shared code in athena-kit** (ingest, fetch and lock, templates, components), not copied into the project.
- **The site loads by need:** the Data tab's code (338 kB) only when the tab opens, one small file per measure (the
  Data tab's 20 MB is never fetched whole), the Infrastructure layers and the Wonders on first opening, and
  OpenStreetMap's tiles (29 MB) read in ranges by zoom.

## Bigger moves, for the owner to choose

Ranked by what they save against what they cost. None is made.

| # | Move | Saves | Cost |
| --- | --- | --- | --- |
| 1 | **Keep the vector tiles out of git.** `osm.pmtiles` (29 MB) is one binary that compresses poorly; each rebuild of the Infrastructure layers would add another 29 MB to the history for good. Publish it as a GitHub release asset that `pages.yml` downloads at build time, its SHA-256 in `sources.lock` | ~29 MB per rebuild, and a lighter clone | medium: the deploy workflow and `10_infrastructure.py` |
| 2 | **Split `stability.json` for the map.** 72% of it (300 kB, 52 kB compressed) is every indicator's score for every state, needed only when a reader picks an indicator in the map's menu or opens a country | 52 kB compressed off the first load | medium: `05_web.py`, the menu, the Stability panel and `verify/contract.py` |
| 3 | **Store the panel's observations as Parquet, or rebuild them instead of committing them.** `observations.csv` (17 MB) has 11 versions in the history (108 MB raw) and is rewritten by every panel run | the history's fastest-growing file | medium: `asi/results.py`, the verify layers, the tests |
| 4 | **Derive the site's sources list from `sources.toml`.** `05_web.py` keeps a hand-written list beside the catalogue; a new source (COLDAT, this week) must be added twice | one place to keep credits right | small |
| 5 | **Drop the two UCDP event datasets from the catalogue** (`ucdp-ged`, `ucdp-candidate`): no stage has read them since the links were deleted | a shorter catalogue | small; they can return with a stage that reads them |
| 6 | **One folder for hand-edited registries:** `indicators_list/` beside `registry/` | a clearer map | small code change, many doc paths |
| 7 | **`methodology/` into the docs' sections** (`references.md`, `STATISTICS.md`, `EDITION_2.md` sit outside ASI 00 to ASI 08) | one place for notes | medium churn; the README's documentation rule names these files |
| 8 | **`backtests.py` into `asi/`**, the one root script that is not a stage | a tidier root | small |

## Inputs and outputs

- **In:** the repository on 2026-12-07 (`edition-2`), the production build (`npm run build`), git's object store
- **Out:** the trims above (merged to `edition-2` on 2026-12-07) and the list of bigger moves

## Related

[ASI 03 Pipeline](<../ASI 03 Pipeline.md>) · [ASI Project Plan](<ASI Project Plan.md>) · [ASI History Section](<../ASI 06 Outputs and Site/ASI History Section.md>)
