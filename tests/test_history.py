"""The History block: its three rules on invented data, each with the case it must refuse, then the verify layer
shown to fail on a hand-edited fact and on evidence that is not what was fetched."""

import json
import shutil

import pytest

from asi.history import ColonialRule, ConfirmedEvents, Independence, year
from verify import history as vh

HEAD = ("country\tcol.belgium\tcol.britain\tcol.france\tcol.germany\tcol.italy\tcol.netherlands\tcol.portugal\t"
        "col.spain\t" + "\t".join(f"{k}.{p}_{m}" for m in ("max", "mean") for k in ("colstart", "colend")
                                  for p in ("belgium", "britain", "france", "germany", "italy", "netherlands",
                                            "portugal", "spain")))


def coldat(*rows: dict) -> bytes:
    """An invented COLDAT table in the publisher's column layout: {name, power: (start, end, start_max, end_max)}."""
    cols = HEAD.split("\t")
    lines = [HEAD]
    for r in rows:
        v = {c: "" for c in cols}
        v["country"] = f'"{r["name"]}"'
        for p in ("belgium", "britain", "france", "germany", "italy", "netherlands", "portugal", "spain"):
            v[f"col.{p}"] = "0"
        for p, (s, e, smax, emax) in r.get("powers", {}).items():
            v[f"col.{p}"] = "1"
            v[f"colstart.{p}_mean"], v[f"colend.{p}_mean"] = str(s), str(e)
            v[f"colstart.{p}_max"], v[f"colend.{p}_max"] = str(smax), str(emax)
        lines.append("\t".join(v[c] for c in cols))
    return ("\n".join(lines) + "\n").encode("utf-8")


TABLE = coldat({"name": "Aland", "powers": {"france": (1890, 1960, 1895, 1960), "germany": (1884, 1914, 1885, 1916)}},
               {"name": "Belo", "powers": {}},
               {"name": "Cora", "powers": {"britain": (1890, 1961, 1890, 1963)}})


# ── colonial rule ─────────────────────────────────────────────────────────────────────────────────────────────────

def test_colonial_rule_reads_every_recorded_power_earliest_first():
    rule = ColonialRule().run(ColonialRule.Input(TABLE, {"AAA": "Aland", "BBB": "Belo"})).rule
    assert [h["power"] for h in rule["AAA"]] == ["Germany", "France"]
    assert rule["AAA"][1] == {"power": "France", "start": 1890, "end": 1960, "start_latest": 1895, "end_latest": 1960}
    assert rule["BBB"] == []


def test_colonial_rule_refuses_a_state_the_dataset_does_not_name():
    with pytest.raises(ValueError, match="no row named"):
        ColonialRule().run(ColonialRule.Input(TABLE, {"AAA": "Aland", "ZZZ": "Zed"}))


# ── independence ──────────────────────────────────────────────────────────────────────────────────────────────────

RULE = ColonialRule().run(ColonialRule.Input(TABLE, {"AAA": "Aland", "BBB": "Belo", "CCC": "Cora"})).rule


def born(iso3: str, stamp: str | None, precision: int = 11) -> dict:
    r = {"iso3": iso3, "state": f"http://www.wikidata.org/entity/Q{iso3}"}
    if stamp:
        r |= {"inception": stamp, "precision": str(precision)}
    return r


def test_independence_needs_the_inception_year_to_be_a_year_european_rule_ended():
    out = Independence().run(Independence.Input((born("AAA", "1960-08-01T00:00:00Z"),), RULE))
    assert out.independence["AAA"] == {"date": "1960-08-01", "precision": "day", "from": ["France"]}


def test_independence_refuses_a_year_off_by_one_the_tanzania_case():
    # Cora's rule ended in 1961 (average) or 1963 (latest); a 1964 inception is a later event, not independence
    out = Independence().run(Independence.Input((born("CCC", "1964-04-26T00:00:00Z"),), RULE))
    assert out.independence["CCC"] is None and "not the year" in out.reasons["CCC"]


def test_independence_refuses_two_inceptions_no_rule_and_a_coarse_date():
    out = Independence().run(Independence.Input((
        born("AAA", "1960-08-01T00:00:00Z"), born("AAA", "1958-01-01T00:00:00Z"),
        born("BBB", "1960-01-01T00:00:00Z"), born("CCC", "1961-01-01T00:00:00Z", precision=8)), RULE))
    assert out.independence == {"AAA": None, "BBB": None, "CCC": None}
    assert "2 best-ranked" in out.reasons["AAA"]
    assert out.reasons["BBB"] == "COLDAT records no European rule"
    assert "coarser than a year" in out.reasons["CCC"]


def test_a_year_only_date_is_published_as_a_year():
    out = Independence().run(Independence.Input((born("CCC", "+1961-01-01T00:00:00Z", precision=9),), RULE))
    assert out.independence["CCC"] == {"date": "1961", "precision": "year", "from": ["Britain"]}
    assert year("-0500-01-01T00:00:00Z") is None


# ── events ────────────────────────────────────────────────────────────────────────────────────────────────────────

FACTS = {
    "Q1": {"label": "1966 Aland coup", "points": [1966], "spans": [], "places": ["QAAA"]},
    "Q2": {"label": "Aland civil war", "points": [], "spans": [[1991, 2002]], "places": ["QOLD"]},
    "Q3": {"label": "A person", "points": [], "spans": [], "places": ["QAAA"]},
    "Q4": {"label": "Belo election", "points": [2008], "spans": [], "places": ["QBBB"]},
    "Q5": {"label": "", "points": [1970], "spans": [], "places": ["QAAA"]},
    "QAAA": {"label": "Aland", "points": [1960], "spans": [], "places": ["QAAA"]},  # the state's own item
}
ITEMS = {"Coup": "Q1", "Civil war": "Q2", "Person": "Q3", "Election": "Q4", "Unlabelled": "Q5", "Gone": None,
         "Aland": "QAAA"}
ALLOWED = {"AAA": ["QAAA", "QOLD"]}  # QOLD: a predecessor of AAA on Wikidata


def confirm(leads: list[dict]):
    return ConfirmedEvents().run(ConfirmedEvents.Input({"AAA": leads}, ITEMS, FACTS, ALLOWED))


def test_an_event_is_confirmed_by_its_year_and_state_and_shown_under_wikidatas_label():
    out = confirm([{"year": 1966, "article": "Coup", "title": "edition 1's own wording"}])
    assert out.events["AAA"] == [{"year": 1966, "label": "1966 Aland coup", "article": "Coup", "item": "Q1"}]


def test_a_span_includes_its_years_and_a_predecessor_counts_as_the_state():
    out = confirm([{"year": 1995, "article": "Civil war", "title": ""}])
    assert [e["item"] for e in out.events["AAA"]] == ["Q2"]


@pytest.mark.parametrize("lead, reason", [
    ({"year": 1967, "article": "Coup"}, "the item's date is not this year"),
    ({"year": 2008, "article": "Election"}, "the item is not in this state"),
    ({"year": 1980, "article": "Person"}, "the item has no date"),
    ({"year": 1970, "article": "Unlabelled"}, "no English label"),
    # the Senegal case: the country's own article has a date (its inception) and is in the state, yet is no event
    ({"year": 1960, "article": "Aland"}, "the item is the state itself, not an event"),
    ({"year": 1970, "article": "Gone"}, "no Wikidata item"),
    ({"year": 1970, "article": "Not in the map at all"}, "no Wikidata item"),
])
def test_a_lead_is_held_back_with_its_reason(lead, reason):
    out = confirm([lead | {"title": ""}])
    assert "AAA" not in out.events
    assert out.held["AAA"] == [{"year": lead["year"], "article": lead["article"], "reason": reason}]


def test_one_item_is_published_once_however_many_leads_cite_it():
    out = confirm([{"year": 1966, "article": "Coup", "title": "a"}, {"year": 1966, "article": "Coup", "title": "b"}])
    assert len(out.events["AAA"]) == 1


# ── the verify layer, on the project's committed files ────────────────────────────────────────────────────────────

def test_the_committed_history_passes_its_verification(capsys):
    vh.CHECKS.clear()
    assert vh.main() == 0


@pytest.fixture
def copy(tmp_path, monkeypatch):
    """The History files copied aside, with the verify layer pointed at the copies."""
    shutil.copytree(vh.HISTORY, tmp_path / "history")
    shutil.copy(vh.SITE, tmp_path / "history.json")
    monkeypatch.setattr(vh, "HISTORY", tmp_path / "history")
    monkeypatch.setattr(vh, "SITE", tmp_path / "history.json")
    vh.CHECKS.clear()
    return tmp_path


def test_a_fact_edited_by_hand_fails(copy):
    site = json.loads((copy / "history.json").read_text(encoding="utf-8"))
    iso3 = next(k for k, s in site["states"].items() if s["events"])
    site["states"][iso3]["events"][0]["year"] += 1
    (copy / "history.json").write_text(json.dumps(site), encoding="utf-8")
    assert vh.main() == 1
    assert any(c["name"].startswith("2") and c["status"] == "FAIL" for c in vh.CHECKS)


def test_evidence_that_is_not_what_was_fetched_fails(copy):
    tab = copy / "history" / "evidence" / "coldat_colonies.tab"
    tab.write_bytes(tab.read_bytes().replace(b"1957", b"1956", 1))
    assert vh.main() == 1
    assert any(c["name"].startswith("1") and c["status"] == "FAIL" for c in vh.CHECKS)


def test_an_unsourced_field_fails(copy):
    site = json.loads((copy / "history.json").read_text(encoding="utf-8"))
    next(iter(site["states"].values()))["summary"] = "a sentence nobody checked"
    (copy / "history.json").write_text(json.dumps(site), encoding="utf-8")
    assert vh.main() == 1
    assert any(c["name"].startswith("3") and c["status"] == "FAIL" for c in vh.CHECKS)
