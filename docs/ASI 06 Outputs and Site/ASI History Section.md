---
type: "project-page"
project: "African Stability Index"
section: "06 Outputs and Site"
status: "built"
created: "2026-12-07"
updated: "2026-12-07"
sources: ["the owner, 2026-12-07: checked facts now, prose later", "COLDAT v3, doi:10.7910/DVN/T9SDEW (CC0)", "Wikidata (CC0)", "edition 1's events, tag edition-1 (leads only)"]
---

# ASI History Section

> [!abstract] Goal
> Give each of the 54 states a short History at the foot of its country panel, holding only facts a published
> dataset gives: its European colonial rule, its independence, and the dated events that a source confirms.

## Why it exists

Edition 1 showed each state's colonial history, key resources and notable events, from researched prose that was never
checked; it was archived at P3, and the Context Brief (P102) left its replacement for later. The owner asked on
2026-12-07 for the history to come back, and chose **checked facts now, prose later**. Every line shown is a dataset's;
anything a source does not confirm is held back, with its reason, and never published. The written histories follow
the [ASI Context Brief](<../ASI 08 Status and Roadmap/ASI Context Brief.md>) later.

## The rules

1. **Colonial rule** is COLDAT v3's colonies table (Becker 2019, CC0): each European power COLDAT records for the state,
   with the average of its sources' start and end years, and their latest dates on hover. COLDAT covers eight
   European empires (Belgium, Britain, France, Germany, Italy, the Netherlands, Portugal, Spain) and nothing else.
   `registry/history.yaml` names each state's COLDAT row; six differ from the project's names.
2. **Independence** is Wikidata's inception date for the state (P571, best rank), published only when there is exactly
   one, at a year or finer, **and its year is a year COLDAT records that state's European rule ending** (the average or
   the latest). Both sources must agree. An earlier ±1-year tolerance let Tanzania's 1964 union through as its
   independence; the year must now match exactly.
3. **Events** start from edition 1's 146 events that cite a Wikipedia article (`registry/history.yaml`, year and article;
   edition 1's own wording is never published). Each article is mapped to its Wikidata item through Wikipedia's API
   (no Wikipedia text is kept). An event is shown, under **Wikidata's label**, only when the item has a date in that
   year (a point in time, an inception, or a span that includes it) and lies in the state or one of its predecessors
   on Wikidata, **and is not the state itself** (a lead citing Senegal's own article passed the other checks, its
   inception being 1960, and was shown as an event named "Senegal" until this rule). One item is shown once however
   many leads cite it.
4. **Resources:** what is extracted today is already mapped in the Infrastructure section (USGS's mines and mineral
   facilities, by commodity), and the History points there. Edition 1's colonial-era resources cited only books, so
   they wait for the prose pass.

## What it shows (2026-12-07)

| Part | Shown | Held back |
| --- | --- | --- |
| Colonial rule | 51 states (Britain 24, France 22, Portugal 7, Germany 7, Belgium 3, Italy 3, Spain 2, the Netherlands 1) | Ethiopia, Liberia and South Sudan have no row with a European power in COLDAT |
| Independence | 41 states | 13: Angola, Egypt, Eritrea, Libya, Morocco, Namibia, Nigeria, Sierra Leone, South Africa and Tanzania, where Wikidata's inception year is not one COLDAT gives for the end of rule (mostly another founding, such as Morocco's 789 or Nigeria's 1963 republic; Libya's 1951 is one year off COLDAT's), and the three above |
| Events | 66 events in 43 states | 80: 59 cite an article whose item has no date (most are general or biographical articles), 10 whose date is another year, 8 outside the state, 3 the state's own article |

South Sudan is the clearest gap: COLDAT gives it no row of European rule, though it was ruled as part of Sudan. Showing
a predecessor's rule needs a ruling (see the open questions).

## Inputs and outputs

- **In:** `registry/history.yaml`; COLDAT v3 (`sources.toml` `[coldat]`); Wikidata's SPARQL service and Wikipedia's API
  (`[wikidata-history]`)
- **Out:** `web/public/data/history.json` (19 kB, fetched only when a reader opens a History);
  `data/history/evidence/` (every byte fetched, each file's SHA-256 in `sources.lock`); `data/history/held.json`
- **Code:** `11_history.py` (the stage), `asi/history.py` (three components: `ColonialRule`, `Independence`,
  `ConfirmedEvents`), `web/src/panels/History.tsx`
- **Checks:** `tests/test_history.py` (each rule on invented data with the case it must refuse); `verify/history.py`
  (gating) re-derives every fact from the evidence with the standard library and YAML alone, refuses evidence whose
  hash is not the lock's, and refuses any field no source gave

## Where it stands

Built: on the site in the Stability, Economy, Finance and Infrastructure panels, after the section's analyses (P56).

## Open questions

- South Sudan (and any state whose colonial rule was as part of another): show the predecessor's COLDAT rule,
  labelled "as part of Sudan", by a declared mapping in `registry/history.yaml`?
- The 79 held events: re-cite them to dated Wikidata items (a researcher's pass), or let them wait for the prose?
- The prose pass: which two states form the pilot (the Context Brief's open question)?

## Related

[ASI Country Panel](<ASI Country Panel.md>) · [ASI Context Brief](<../ASI 08 Status and Roadmap/ASI Context Brief.md>) · [ASI Infrastructure Section](<ASI Infrastructure Section.md>) · [ASI 01 Goals and Rulings](<../ASI 01 Goals and Rulings/ASI 01 Goals and Rulings.md>)
