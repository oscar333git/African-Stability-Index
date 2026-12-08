"""
verify/history.py — every fact in the History block is its source's, re-derived from the bytes it came from.

`11_history.py` keeps the exact response behind each fact in `data/history/evidence/`. This layer holds every one of
those files to the hash `sources.lock` recorded when it was fetched, then re-derives each state's colonial rule,
independence and confirmed events by its own code (the standard library's csv and json, not pandas or athena-kit's
helpers) from those files and `registry/history.yaml`, and compares them with `web/public/data/history.json`. A fact
edited by hand, a rule changed in one place only, or an evidence file that is not what was fetched fails here.

Imports nothing from asi, not even constants: the registry file names the states.

Run standalone:  python verify/history.py
"""

import csv
import hashlib
import io
import json
import sys as _sys
from pathlib import Path as _Path

import yaml

_REPO = _Path(__file__).resolve().parent.parent
HISTORY = _REPO / "data" / "history"
SITE = _REPO / "web" / "public" / "data" / "history.json"
CHECKS: list[dict] = []

# COLDAT's column stems and the labels the site uses, typed again here on purpose
LABELS = {"belgium": "Belgium", "britain": "Britain", "france": "France", "germany": "Germany", "italy": "Italy",
          "netherlands": "the Netherlands", "portugal": "Portugal", "spain": "Spain"}


def record(name: str, status: str, summary: str, details=()) -> None:
    CHECKS.append({"name": name, "status": status})
    print(f"[{status}] history | {name} -- {summary}")
    for line in list(details)[:5]:
        print(f"         {line}")
    if len(details) > 5:
        print(f"         ... and {len(details) - 5} more")


def last(uri: str) -> str:
    return uri[uri.rfind("/") + 1:]


def year_of(stamp: str):
    s = stamp[1:] if stamp.startswith("+") else stamp
    return None if s.startswith("-") else int(s[:s.index("-")])


def rows(raw: bytes) -> list[dict]:
    return [{k: v["value"] for k, v in b.items()} for b in json.loads(raw)["results"]["bindings"]]


def colonial(raw: bytes, names: dict) -> dict:
    table = {r["country"]: r for r in csv.DictReader(io.StringIO(raw.decode("utf-8")), delimiter="\t")}
    out = {}
    for iso3, name in names.items():
        r = table[name]
        held = [{"power": label, "start": int(r[f"colstart.{p}_mean"]), "end": int(r[f"colend.{p}_mean"]),
                 "start_latest": int(r[f"colstart.{p}_max"]), "end_latest": int(r[f"colend.{p}_max"])}
                for p, label in LABELS.items() if r[f"col.{p}"] == "1"]
        held.sort(key=lambda h: (h["start"], h["power"]))
        out[iso3] = held
    return out


def independence(raw: bytes, rule: dict) -> dict:
    found: dict[str, set] = {}
    for r in rows(raw):
        found.setdefault(r["iso3"], set())
        if "inception" in r:
            found[r["iso3"]].add((r["inception"], int(r["precision"])))
    out = {}
    for iso3, dates in found.items():
        out[iso3] = None
        if len(dates) != 1:
            continue
        stamp, precision = dates.pop()
        y = year_of(stamp)
        if precision not in (9, 10, 11) or y is None:
            continue
        powers = [h["power"] for h in rule.get(iso3, []) if h["end"] == y or h["end_latest"] == y]
        if powers:
            day = stamp.lstrip("+")[:10]
            date = {9: day[:4], 10: day[:7], 11: day}[precision]
            out[iso3] = {"date": date, "precision": {9: "year", 10: "month", 11: "day"}[precision], "from": powers}
    return out


def events(reg: dict, files: dict) -> tuple[dict, dict]:
    states = rows(files["wikidata_states.json"])
    state_q = {r["iso3"]: last(r["state"]) for r in states}
    allowed = {iso3: {q} for iso3, q in state_q.items()}
    owner = {q: iso3 for iso3, q in state_q.items()}
    for r in rows(files["wikidata_predecessors.json"]):
        allowed[owner[last(r["state"])]].add(last(r["pred"]))

    # an article's item: Wikipedia's normalised title, then its redirect, then the page's wikibase_item
    renamed, moved, pages = {}, {}, {}
    for name in sorted(n for n in files if n.startswith("wikipedia_items_")):
        q = json.loads(files[name])["query"]
        renamed.update({x["from"]: x["to"] for x in q.get("normalized", [])})
        moved.update({x["from"]: x["to"] for x in q.get("redirects", [])})
        pages.update({p["title"]: (p.get("pageprops") or {}).get("wikibase_item") for p in q["pages"]})

    def resolve(title: str):
        t = renamed.get(title, title)
        return pages.get(moved.get(t, t))

    label, points, spans, places = {}, {}, {}, {}
    for r in rows(files["wikidata_item_dates.json"]):
        q = last(r["item"])
        if "label" in r:
            label[q] = r["label"]
        for k in ("p585", "p571"):
            if k in r and year_of(r[k]) is not None:
                points.setdefault(q, set()).add(year_of(r[k]))
        if "p580" in r and year_of(r["p580"]) is not None:
            end = year_of(r["p582"]) if "p582" in r and year_of(r["p582"]) is not None else year_of(r["p580"])
            spans.setdefault(q, set()).add((year_of(r["p580"]), end))
    for r in rows(files["wikidata_item_places.json"]):
        places.setdefault(last(r["item"]), set()).add(last(r["country"]))

    confirmed, held = {}, {}
    for iso3, leads in reg["leads"].items():
        seen = set()
        for lead in leads:
            q = resolve(lead["article"])
            y = lead["year"]
            ok = (q is not None and label.get(q) and q not in allowed.get(iso3, set())
                  and (y in points.get(q, ()) or any(a <= y <= b for a, b in spans.get(q, ())))
                  and places.get(q, set()) & allowed.get(iso3, set()))
            if not ok:
                held[iso3] = held.get(iso3, 0) + 1
            elif q not in seen:
                seen.add(q)
                confirmed.setdefault(iso3, []).append({"year": y, "label": label[q], "article": lead["article"],
                                                       "item": q})
        if iso3 in confirmed:
            confirmed[iso3].sort(key=lambda e: (e["year"], e["label"]))
    return confirmed, held


def main() -> int:
    reg = yaml.safe_load((_REPO / "registry" / "history.yaml").read_text(encoding="utf-8"))
    lock = json.loads((_REPO / "sources.lock").read_text(encoding="utf-8"))
    used = json.loads((HISTORY / "evidence.json").read_text(encoding="utf-8"))
    site = json.loads(SITE.read_text(encoding="utf-8"))

    # 1. every evidence file is what was fetched, and nothing unlisted sits beside them
    files, bad = {}, []
    on_disk = {p.name for p in (HISTORY / "evidence").iterdir()}
    for name, url in sorted(used.items()):
        data = (HISTORY / "evidence" / name).read_bytes()
        files[name] = data
        digest = hashlib.sha256(data).hexdigest()
        if lock.get(url) != digest:
            bad.append(f"{name}: sha256 {digest[:12]}, the lock has {str(lock.get(url))[:12]} for {url[:80]}")
    bad += [f"{n}: on disk but not in evidence.json" for n in sorted(on_disk - set(used))]
    record("1 evidence is what was fetched", "FAIL" if bad else "PASS",
           f"{len(used)} files held to sources.lock", bad)

    # 2. the facts, re-derived
    states = set(reg["coldat_names"])
    rule = colonial(files["coldat_colonies.tab"], reg["coldat_names"])
    free = independence(files["wikidata_states.json"], rule)
    confirmed, held = events(reg, files)
    wrong = []
    if set(site["states"]) != states:
        wrong.append(f"states differ: {sorted(set(site['states']) ^ states)}")
    for iso3 in sorted(states & set(site["states"])):
        s = site["states"][iso3]
        for key, mine in (("colonial", rule[iso3]), ("independence", free.get(iso3)),
                          ("events", confirmed.get(iso3, [])), ("held", held.get(iso3, 0))):
            if s.get(key) != mine:
                wrong.append(f"{iso3} {key}: site {json.dumps(s.get(key))[:70]}, re-derived {json.dumps(mine)[:70]}")
    n_events = sum(len(v) for v in confirmed.values())
    record("2 every fact re-derived", "FAIL" if wrong else "PASS",
           f"{sum(1 for v in rule.values() if v)} colonial records, {sum(1 for v in free.values() if v)} "
           f"independence dates, {n_events} events in {len(confirmed)} states", wrong)

    # 3. nothing published that the rules did not produce: no text beyond the sources' own labels
    extra = [f"{iso3}: {sorted(set(s) - {'colonial', 'independence', 'events', 'held'})}"
             for iso3, s in site["states"].items() if set(s) - {"colonial", "independence", "events", "held"}]
    record("3 no unsourced field", "FAIL" if extra else "PASS", "each state carries only the four sourced fields",
           extra)

    failed = sum(c["status"] == "FAIL" for c in CHECKS)
    print(f"history: {len(CHECKS) - failed} PASS  {failed} FAIL")
    return 1 if failed else 0


if __name__ == "__main__":
    _sys.exit(main())
