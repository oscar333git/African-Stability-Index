---
type: project-section
project: "African Stability Index"
section: "03 Pipeline"
status: live
created: "2026-10-19"
updated: "2026-12-07"
---

# ASI 03 Pipeline

How edition 2 goes from the publishers' bytes to the site's files. The README's stage table holds each stage's full
description; this note shows how they fit together.

## Steps

Twelve numbered stages at the repository root, run in order. Each reads only what an earlier stage wrote, or a source
held to `sources.lock`.

| Stage | Script | Reads | Writes |
| --- | --- | --- | --- |
| 0 | `00_ingest.py <keys>` | the sources in `sources.toml`, each held to its hash in `sources.lock` | whole datasets in `$ATHENA_STORE/datasets` (athena-kit's `athena.ingest`) |
| 1 | `01_inputs.py <datasets>` | the store, and the registry (`indicators_list/`) | `data/inputs.csv` |
| 2 | `02_panel.py` | `data/inputs.csv`, `registry/goalposts.yaml`, `registry/overlap.yaml` | `data/panel/*`: the panel, scores, weights and the bundle |
| 3 | `03_robustness.py` | the panel | `data/panel/robustness.json` |
| 4 | `04_sections.py <datasets>` | the store, `sections.toml` | `web/public/data/sections.json` |
| 5 | `05_web.py` | Natural Earth (locked), the panel, `sections.json` | `web/public/geo/{countries,world,borders,places}.json`, `web/public/data/{stability,method,meta}.json` |
| 6 | `06_backtests.py <datasets>` | the panel and the store | `data/backtests*.json` |
| 7 | `07_wonders.py` | Wikidata and Wikimedia Commons | `web/public/data/wonders.json` |
| 8 | `08_narratives.py` | the panel | `data/panel/narratives.json` |
| 9 | `09_explore.py <datasets>` | the store | `web/public/data/explore/*` (the Data tab) |
| 10 | `10_infrastructure.py` | `registry/layers.yaml`'s sources (locked) | `web/public/geo/infra/*` (GeoJSON and vector tiles) |
| 11 | `11_history.py` | COLDAT, Wikidata, Wikipedia's API (each response kept and locked), `registry/history.yaml` | `web/public/data/history.json`, `data/history/*` |

Stages 2, 3 and 8 are the index; 4, 5, 7, 9, 10 and 11 build the site's files; 6 is the backtests. Stages 7, 10 and 11
fetch from the web themselves, through `athena.fetch`, so every address they read is in `sources.lock` too.

## Data flow

```
publishers ──(00, locked)──> $ATHENA_STORE/datasets ──(01)──> data/inputs.csv ──(02, 03, 08)──> data/panel/
     │                               │                                                  │
     │                               ├──(04)──> sections.json                           ├──(05)──> stability.json, method.json
     │                               ├──(06)──> data/backtests*.json                    │
     │                               └──(09)──> data/explore/*                          │
     ├──(05, 10, locked)──> geo/*, geo/infra/*                                          │
     └──(07, 11, locked)──> wonders.json, history.json                                  │
                                                                                        │
web/public/  <──────────────────────────────────────────────────────────────────────────┘
     └──(npm run build)──> web/dist ──(pages.yml, on every push to edition-2)──> GitHub Pages
```

Verification reads the same files and imports none of the pipeline's code (`verify/`, six layers, five of them
gating). `components.yaml` lists every function and class with its section, inputs, outputs and tests.

## How to run

Python 3.12 with the project installed (`pip install -e .[geo]`) and `ATHENA_STORE` set. On this PC, Smart App
Control blocks pandas and rollup on Windows, so Python and npm run in WSL (Ubuntu 24.04).

```bash
python 00_ingest.py wdi-bulk wgi-bulk ucdp-organized-violence      # only when a source has a new release
python 01_inputs.py wdi-2026-10-08 wgi-2026-09-25 ucdp-cy-26.1
python 02_panel.py && python 03_robustness.py && python 08_narratives.py
python 05_web.py                                                    # and 04, 06, 07, 09, 10, 11 as needed
python -m verify.run                                                # after any change; about four and a half minutes
python -m pytest -q                                                 # about a minute and a quarter
python -m athena.components draft . && python -m athena.components check .
cd web && npm ci && npm test && npm run build
```

A stage rerun on unchanged inputs must leave its outputs byte for byte the same; `verify/rebuild.py` holds stages 2
and 3 to that.

## Size

On 2026-12-07:

- **Code:** 2,615 lines in the twelve stages and `backtests.py`; about 9,500 lines in `asi/`, `verify/` and `tests/`.
- **Committed data:** `data/` 28 MB (the panel 20 MB, of which `observations.csv` is 17 MB; `inputs.csv` 7.5 MB; the
  frozen pull 0.8 MB; the History's evidence 0.3 MB).
- **The site's files:** `web/public/` 56 MB: the Infrastructure layers 34 MB (OpenStreetMap's roads and rail as
  vector tiles, 29 MB, read in ranges, never whole), the Data tab 20 MB (one small file per measure, each fetched
  only when chosen), and the rest about 2 MB.
- **The repository's history:** `.git` 50 MB.
