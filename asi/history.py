"""The History block's facts (the owner's decision of 2026-12-07: checked facts now, prose later).

Three kinds of fact, each reproduced from a published dataset rather than written:
- European colonial rule: COLDAT, the Colonial Dates Dataset (Becker, v3, 2023, CC0). For each power it records, the
  average of its sources' start and end years, and the latest year any of them gives.
- Independence: Wikidata's best-ranked inception (P571, CC0), shown only where it agrees with COLDAT (Independence).
- Events: edition 1's dated events that cite an English Wikipedia article (`registry/history.yaml`). They were
  model-researched and never checked, so they are leads: one is published only when Wikidata confirms its year and its
  state, and then under Wikidata's own label. The rule is in ConfirmedEvents.

Pure: `11_history.py` fetches every input through the project's locked fetcher and hands it over; nothing here reads
or writes a file. `verify/history.py` re-derives every published fact from the same bytes with its own code.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

import pandas as pd

from athena.component import Component

# COLDAT's colonial powers, in its own column order, with the names the site shows
POWERS = {"belgium": "Belgium", "britain": "Britain", "france": "France", "germany": "Germany", "italy": "Italy",
          "netherlands": "the Netherlands", "portugal": "Portugal", "spain": "Spain"}
PRECISION = {9: "year", 10: "month", 11: "day"}  # Wikidata's time precision codes


def qid(uri: str) -> str:
    """Q-number from a Wikidata entity URI."""
    return uri.rsplit("/", 1)[-1]


def year(stamp: str) -> int | None:
    """The year of a Wikidata time value; None for a date before the common era."""
    s = stamp.lstrip("+")
    return None if s.startswith("-") else int(s.split("-", 1)[0])


class ColonialRule(Component):
    """Each member state's European colonial rule as COLDAT records it, earliest power first."""

    section = "06 Outputs and Site"

    @dataclass(frozen=True)
    class Input:
        table: bytes                # COLDAT_colonies.tab as fetched (tab-separated, one row per state)
        names: dict                 # iso3 -> COLDAT's name for the state

    @dataclass(frozen=True)
    class Output:
        rule: dict                  # iso3 -> [{power, start, end, start_latest, end_latest}]; [] when none recorded

    def run(self, inp: Input) -> Output:
        t = pd.read_csv(io.BytesIO(inp.table), sep="\t", dtype=str, keep_default_na=False).set_index("country")
        missing = sorted(n for n in inp.names.values() if n not in t.index)
        if missing:
            raise ValueError(f"COLDAT has no row named {missing}")
        out: dict[str, list] = {}
        for iso3, name in sorted(inp.names.items()):
            r = t.loc[name]
            held = []
            for p, label in POWERS.items():
                if r[f"col.{p}"] != "1":
                    continue
                held.append({"power": label, "start": int(r[f"colstart.{p}_mean"]), "end": int(r[f"colend.{p}_mean"]),
                             "start_latest": int(r[f"colstart.{p}_max"]), "end_latest": int(r[f"colend.{p}_max"])})
            out[iso3] = sorted(held, key=lambda h: (h["start"], h["power"]))
        return self.Output(out)


class Independence(Component):
    """Each state's independence from European rule, when two sources agree; otherwise none, with the reason.

    Wikidata's inception (P571) is not always independence: it dates Morocco from 789 and Ethiopia from 1995. So a
    date is published only when Wikidata gives exactly one best-ranked inception, at a precision of a year or finer,
    whose year is the year a European rule COLDAT records ended (its average or its latest end year). The powers
    whose rule ended then are named.

    The years must be equal. A tolerance of one year was tried first: it kept Libya (24 December 1951, where COLDAT
    says 1952) but also passed Tanzania's union of 26 April 1964 as independence from Britain. Missing a right date
    costs less than publishing a wrong one.
    """

    section = "06 Outputs and Site"

    @dataclass(frozen=True)
    class Input:
        rows: tuple                 # SPARQL rows as plain strings: iso3, state, and optionally inception, precision
        rule: dict                  # ColonialRule's output: iso3 -> [{power, start, end, start_latest, end_latest}]

    @dataclass(frozen=True)
    class Output:
        independence: dict          # iso3 -> {date, precision, from: [powers]} or None
        reasons: dict               # iso3 -> why none is published

    def run(self, inp: Input) -> Output:
        dates: dict[str, set] = {}
        for r in inp.rows:
            dates.setdefault(r["iso3"], set())
            if "inception" in r:
                dates[r["iso3"]].add((r["inception"], int(r["precision"])))
        out, why = {}, {}
        for iso3, ds in sorted(dates.items()):
            out[iso3] = None
            if len(ds) != 1:
                why[iso3] = "no inception date on Wikidata" if not ds else f"{len(ds)} best-ranked inception dates"
                continue
            stamp, p = next(iter(ds))
            y = year(stamp)
            if p not in PRECISION or y is None:
                why[iso3] = f"Wikidata's inception is coarser than a year (precision {p})"
                continue
            powers = [h["power"] for h in inp.rule.get(iso3, []) if y in (h["end"], h["end_latest"])]
            if not powers:
                why[iso3] = (f"Wikidata's inception ({y}) is not the year any European rule COLDAT records ended"
                             if inp.rule.get(iso3) else "COLDAT records no European rule")
                continue
            day = stamp.lstrip("+")[:10]
            out[iso3] = {"date": day[:4] if p == 9 else day[:7] if p == 10 else day, "precision": PRECISION[p],
                         "from": powers}
        return self.Output(out, why)


class ConfirmedEvents(Component):
    """Edition 1's leads that Wikidata confirms, under Wikidata's label; the rest held back, each with its reason.

    A lead is confirmed when its article's Wikidata item
    1. has an English label;
    2. has a date matching the lead's year: a point in time (P585) or inception (P571) in that year, or a start-to-end
       span (P580 to P582, or the start year alone) that includes it;
    3. is in the state: its country (P17), or the country of its location (P276 or P131), is the state or one of the
       state's predecessors (replaces P1365, follows P155, at any depth);
    4. is not the state itself or one of those predecessors: a lead citing the country's own article (Senegal's, whose
       inception is 1960) would otherwise pass 1 to 3 and be shown as an event named "Senegal".
    One item is published once per state, at its lead's year.
    """

    section = "06 Outputs and Site"

    @dataclass(frozen=True)
    class Input:
        leads: dict                 # iso3 -> [{year, article, title}]
        items: dict                 # article -> Q-number, or None when the article has no item
        facts: dict                 # Q-number -> {label, points: [years], spans: [[start, end]], places: [Q-numbers]}
        allowed: dict               # iso3 -> the state's Q-number and its predecessors'

    @dataclass(frozen=True)
    class Output:
        events: dict                # iso3 -> [{year, label, article, item}], by year
        held: dict                  # iso3 -> [{year, article, reason}]

    def run(self, inp: Input) -> Output:
        events: dict[str, list] = {}
        held: dict[str, list] = {}
        for iso3, leads in sorted(inp.leads.items()):
            seen = set()
            for lead in leads:
                y, article = lead["year"], lead["article"]
                q = inp.items.get(article)
                f = inp.facts.get(q) if q else None
                if f is None:
                    reason = "no Wikidata item"
                elif not f.get("label"):
                    reason = "no English label"
                elif q in inp.allowed.get(iso3, ()):
                    reason = "the item is the state itself, not an event"
                elif not f["points"] and not f["spans"]:
                    reason = "the item has no date"
                elif y not in f["points"] and not any(s <= y <= e for s, e in f["spans"]):
                    reason = "the item's date is not this year"
                elif not set(f["places"]) & set(inp.allowed.get(iso3, ())):
                    reason = "the item is not in this state"
                else:
                    reason = ""
                if reason:
                    held.setdefault(iso3, []).append({"year": y, "article": article, "reason": reason})
                elif q not in seen:
                    seen.add(q)
                    events.setdefault(iso3, []).append({"year": y, "label": f["label"], "article": article,
                                                        "item": q})
            if iso3 in events:
                events[iso3].sort(key=lambda e: (e["year"], e["label"]))
        return self.Output(events, held)
