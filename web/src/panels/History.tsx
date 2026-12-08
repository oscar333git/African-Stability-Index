// A country's History (the owner, 2026-12-07: checked facts now, prose later). After the section's analyses, as P56
// asks, and closed until a reader opens it: its file is fetched only then. Every fact is a published dataset's
// (11_history.py): colonial rule from COLDAT, independence where Wikidata and COLDAT agree, and the events Wikidata
// confirms among edition 1's research, under Wikidata's own names. Nothing here is written by the project.

import { useState } from "react";
import { loadOnce, type HistoryDoc } from "../data";

interface Props {
  iso3: string;
  onInfrastructure?: () => void;  // today's mines and mineral facilities are in the Infrastructure section
}

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
  "November", "December"];

function when(date: string, precision: "year" | "month" | "day"): string {
  const [y, m, d] = date.split("-");
  if (precision === "year") return y;
  if (precision === "month") return `${MONTHS[Number(m) - 1]} ${y}`;
  return `${Number(d)} ${MONTHS[Number(m) - 1]} ${y}`;
}

function list(xs: string[]): string {
  return xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`;
}

export default function History({ iso3, onInfrastructure }: Props) {
  const [doc, setDoc] = useState<HistoryDoc | null>(null);
  const [failed, setFailed] = useState(false);
  const open = () => {
    if (!doc) loadOnce<HistoryDoc>("data/history.json").then(setDoc, () => setFailed(true));
  };
  const s = doc?.states[iso3];
  return (
    <details className="history" onToggle={(e) => { if ((e.target as HTMLDetailsElement).open) open(); }}>
      <summary>History</summary>
      {failed && <p className="muted small">The history could not be loaded.</p>}
      {!doc && !failed && <p className="muted small">Loading…</p>}
      {s && (
        <>
          <h3>European colonial rule</h3>
          {s.colonial.length ? (
            <ul className="history-list">
              {s.colonial.map((c) => (
                <li key={c.power} title={`The latest dates in COLDAT's sources: ${c.start_latest} to ${c.end_latest}`}>
                  {c.power}, {c.start} to {c.end}
                </li>
              ))}
            </ul>
          ) : <p className="small">COLDAT records no European colonial rule here.</p>}
          {s.independence && (
            <p className="small">
              Independent from {list(s.independence.from)}{s.independence.precision === "day" ? " on " : " in "}
              {when(s.independence.date, s.independence.precision)}.
            </p>
          )}
          <h3>Events</h3>
          {s.events.length ? (
            <ul className="history-list">
              {s.events.map((e) => (
                <li key={e.item}>
                  <span className="history-year">{e.year}</span>{" "}
                  <a href={`https://en.wikipedia.org/wiki/${encodeURIComponent(e.article.replace(/ /g, "_"))}`}
                    target="_blank" rel="noreferrer">{e.label}</a>
                </li>
              ))}
            </ul>
          ) : <p className="small muted">No event confirmed yet.</p>}
          {s.held > 0 && (
            <p className="muted small">
              {s.held === 1 ? "One more event" : `${s.held} more events`} from the earlier research
              {s.held === 1 ? " waits" : " wait"} to be checked against a source.
            </p>
          )}
          <h3>Resources</h3>
          <p className="small">
            What is mined and extracted today is mapped in{" "}
            {onInfrastructure
              ? <button className="linkish" onClick={onInfrastructure}>Infrastructure</button>
              : "Infrastructure"}, from the USGS's mines and mineral facilities.
          </p>
          <p className="muted small">
            Colonial rule: the average of COLDAT's sources' years (hover for their latest dates); European empires
            only. Independence: shown where Wikidata's date is a year COLDAT records that rule ending. Events: the
            earlier research's dated events that Wikidata confirms in this state and year, under Wikidata's
            names. Sources:{" "}
            {doc!.sources.map((src, i) => (
              <span key={src.name}>{i > 0 && "; "}<a href={src.link} target="_blank" rel="noreferrer">{src.name}</a>
                {" "}({src.licence})</span>
            ))}.
          </p>
        </>
      )}
    </details>
  );
}
