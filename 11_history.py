"""
11_history.py — the History block in each country's panel: European colonial rule, independence from it, and the
dated events Wikidata confirms (the owner's decision of 2026-12-07: checked facts now, prose later).

    python 11_history.py

Inputs, every request through the project's locked fetcher (`asi.sources.fetcher`):
- COLDAT's colonies table (`sources.toml`, key `coldat`), for colonial rule;
- Wikidata (CC0): each member state's Q-number, its best-ranked inception (shown as independence only where it agrees
  with COLDAT), and its predecessors; the Wikidata item
  of each lead's English Wikipedia article (through Wikipedia's API, redirects followed), and each item's label,
  dates and places.

`registry/history.yaml` declares COLDAT's name for each state and edition 1's leads. The rules are in
`asi/history.py`.

Writes:
- `web/public/data/history.json`: what the site shows, loaded when a reader opens a panel's History;
- `data/history/evidence/`: the exact bytes of every response used, with `data/history/evidence.json` naming the
  address each came from, so `verify/history.py` can re-derive every fact offline and hold each file to the lock;
- `data/history/held.json`: every lead held back, with its reason, for the prose pass.
"""

import hashlib
import json
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

import yaml

ROOT = Path(__file__).resolve().parent

from asi.core.countries import COUNTRIES  # noqa: E402
from asi.history import ColonialRule, ConfirmedEvents, Independence, qid, year  # noqa: E402

EDITION = "2026-12-07"  # written into every query, so a new edition is a new address in the lock
REGISTRY = ROOT / "registry" / "history.yaml"
OUTPUT = ROOT / "web" / "public" / "data" / "history.json"
EVIDENCE = ROOT / "data" / "history" / "evidence"
WIKIPEDIA = "https://en.wikipedia.org/w/api.php"
AU = "?state wdt:P298 ?iso3 ; p:P463 ?au . ?au ps:P463 wd:Q7159 . FILTER NOT EXISTS { ?au pq:P582 ?e }"


def get(fetch, url: str, as_json: bool = True, tries: int = 4) -> bytes:
    """A response's bytes; the public services fail now and then under load, so a failure is retried, never cached."""
    import requests
    for attempt in range(tries):
        try:
            data = fetch.get(url)
            if as_json:
                json.loads(data)
            return data
        except (requests.RequestException, json.JSONDecodeError):
            if attempt == tries - 1:
                raise
            time.sleep(10 * (attempt + 1))
    raise AssertionError("unreachable")


def states_query(iso3s: list[str]) -> str:
    values = " ".join(f'"{c}"' for c in iso3s)
    return f"""# ASI history: member states and their inception, edition {EDITION}
SELECT ?iso3 ?state ?inception ?precision WHERE {{
  VALUES ?iso3 {{ {values} }}
  {AU}
  OPTIONAL {{ ?state p:P571 ?st . ?st a wikibase:BestRank ; psv:P571 ?v .
             ?v wikibase:timeValue ?inception ; wikibase:timePrecision ?precision }}
}}"""


def predecessors_query(states: list[str]) -> str:
    values = " ".join(f"wd:{q}" for q in states)
    return f"""# ASI history: each state's predecessors, edition {EDITION}
SELECT ?state ?pred WHERE {{ VALUES ?state {{ {values} }} ?state (wdt:P1365|wdt:P155)+ ?pred . }}"""


def dates_query(items: list[str]) -> str:
    values = " ".join(f"wd:{q}" for q in items)
    return f"""# ASI history: the leads' items, their labels and dates, edition {EDITION}
SELECT ?item ?label ?p585 ?p571 ?p580 ?p582 WHERE {{
  VALUES ?item {{ {values} }}
  OPTIONAL {{ ?item rdfs:label ?label . FILTER(LANG(?label) = "en") }}
  OPTIONAL {{ ?item wdt:P585 ?p585 }} OPTIONAL {{ ?item wdt:P571 ?p571 }}
  OPTIONAL {{ ?item wdt:P580 ?p580 }} OPTIONAL {{ ?item wdt:P582 ?p582 }}
}}"""


def places_query(items: list[str]) -> str:
    values = " ".join(f"wd:{q}" for q in items)
    return f"""# ASI history: the leads' items and their countries, edition {EDITION}
SELECT ?item ?country WHERE {{
  VALUES ?item {{ {values} }}
  {{ ?item wdt:P17 ?country }} UNION {{ ?item (wdt:P276|wdt:P131) ?place . ?place wdt:P17 ?country }}
}}"""


def pageprops_url(titles: list[str]) -> str:
    return WIKIPEDIA + "?" + urlencode({"action": "query", "format": "json", "formatversion": "2", "redirects": "1",
                                        "prop": "pageprops", "ppprop": "wikibase_item", "titles": "|".join(titles)})


def article_items(responses: list[tuple[list[str], dict]]) -> dict:
    """Each article title's Wikidata item, following Wikipedia's normalisation and redirects; None if it has none."""
    out = {}
    for titles, d in responses:
        q = d["query"]
        norm = {n["from"]: n["to"] for n in q.get("normalized", [])}
        red = {n["from"]: n["to"] for n in q.get("redirects", [])}
        page = {p["title"]: p.get("pageprops", {}).get("wikibase_item") for p in q["pages"]}
        for t in titles:
            final = norm.get(t, t)
            out[t] = page.get(red.get(final, final))
    return out


def item_facts(dates: list[dict], places: list[dict]) -> dict:
    """Each item's English label, its years (P585, P571), its spans (P580 to P582) and its countries."""
    facts: dict[str, dict] = {}
    for r in dates:
        f = facts.setdefault(qid(r["item"]), {"label": "", "points": set(), "spans": set(), "places": set()})
        f["label"] = r.get("label", f["label"])
        for k in ("p585", "p571"):
            if k in r and year(r[k]) is not None:
                f["points"].add(year(r[k]))
        if "p580" in r and year(r["p580"]) is not None:
            start = year(r["p580"])
            end = year(r["p582"]) if "p582" in r and year(r["p582"]) is not None else start
            f["spans"].add((start, end))
    for r in places:
        facts.setdefault(qid(r["item"]), {"label": "", "points": set(), "spans": set(), "places": set()})[
            "places"].add(qid(r["country"]))
    return {q: {"label": f["label"], "points": sorted(f["points"]), "spans": sorted(f["spans"]),
                "places": sorted(f["places"])} for q, f in facts.items()}


def main() -> int:
    from athena import commons

    from asi.sources import fetcher, sources

    reg = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))
    if set(reg["coldat_names"]) != set(COUNTRIES):
        raise ValueError("registry/history.yaml must name every member state for COLDAT, and only those")
    fetch = fetcher()
    used: dict[str, str] = {}  # evidence file -> address

    def keep(name: str, url: str, data: bytes) -> bytes:
        used[name] = url
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        (EVIDENCE / name).write_bytes(data)
        return data

    coldat_url = sources()["coldat"]["url"]
    table = keep("coldat_colonies.tab", coldat_url, get(fetch, coldat_url, as_json=False))
    rule = ColonialRule().run(ColonialRule.Input(table, reg["coldat_names"])).rule

    url = commons.sparql_url(states_query(sorted(COUNTRIES)))
    state_rows = commons.bindings(json.loads(keep("wikidata_states.json", url, get(fetch, url))))
    free = Independence().run(Independence.Input(tuple(state_rows), rule))
    state_q = {r["iso3"]: qid(r["state"]) for r in state_rows}
    if set(state_q) != set(COUNTRIES):
        raise ValueError(f"Wikidata did not return every member state: {sorted(set(COUNTRIES) - set(state_q))}")

    url = commons.sparql_url(predecessors_query(sorted(set(state_q.values()))))
    allowed = {iso3: {q} for iso3, q in state_q.items()}
    by_state = {q: iso3 for iso3, q in state_q.items()}
    for r in commons.bindings(json.loads(keep("wikidata_predecessors.json", url, get(fetch, url)))):
        allowed[by_state[qid(r["state"])]].add(qid(r["pred"]))

    titles = sorted({lead["article"] for leads in reg["leads"].values() for lead in leads})
    responses = []
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]
        url = pageprops_url(chunk)
        responses.append((chunk, json.loads(keep(f"wikipedia_items_{i // 50 + 1}.json", url, get(fetch, url)))))
    items = article_items(responses)
    found = sorted({q for q in items.values() if q})
    url = commons.sparql_url(dates_query(found))
    dates = commons.bindings(json.loads(keep("wikidata_item_dates.json", url, get(fetch, url))))
    url = commons.sparql_url(places_query(found))
    places = commons.bindings(json.loads(keep("wikidata_item_places.json", url, get(fetch, url))))

    out = ConfirmedEvents().run(ConfirmedEvents.Input(
        reg["leads"], items, item_facts(dates, places), {k: sorted(v) for k, v in allowed.items()}))

    doc = {
        "format": "asi.history/1",
        "edition": EDITION,
        "sources": [
            {"name": "COLDAT, the Colonial Dates Dataset v3 (Becker, 2023)", "licence": "CC0 1.0",
             "link": "https://doi.org/10.7910/DVN/T9SDEW"},
            {"name": "Wikidata", "licence": "CC0", "link": "https://www.wikidata.org"},
        ],
        "states": {
            iso3: {"colonial": rule[iso3], "independence": free.independence.get(iso3),
                   "events": out.events.get(iso3, []), "held": len(out.held.get(iso3, []))}
            for iso3 in sorted(COUNTRIES)
        },
    }
    OUTPUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    (EVIDENCE.parent / "evidence.json").write_text(json.dumps(used, indent=1, sort_keys=True) + "\n",
                                                   encoding="utf-8")
    (EVIDENCE.parent / "held.json").write_text(json.dumps(
        {"independence": free.reasons, "events": out.held}, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")

    n_events = sum(len(v) for v in out.events.values())
    n_held = sum(len(v) for v in out.held.values())
    print(f"colonial rule recorded for {sum(1 for v in rule.values() if v)} of {len(rule)} states; "
          f"independence for {sum(1 for v in free.independence.values() if v)}; "
          f"events: {n_events} confirmed in {len(out.events)} states, {n_held} held back")
    print(f"wrote {OUTPUT.relative_to(ROOT)} ({OUTPUT.stat().st_size:,} bytes) and {len(used)} evidence files, "
          f"sha256 of history.json {hashlib.sha256(OUTPUT.read_bytes()).hexdigest()[:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
