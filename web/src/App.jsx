import { useState } from "react";
import data from "./audit.json";
import { STATUS, cellValue, citation, formatRequired, formatValue } from "./format.js";

const findingKey = (doc, rule) => `${doc}|${rule}`;
const byKey = new Map(data.findings.map((f) => [findingKey(f.doc, f.rule), f]));
const rules = data.rules;
const documents = data.documents;

export default function App() {
  const firstDeviation = data.findings.find((f) => f.status === "deviation");
  const [selected, setSelected] = useState(firstDeviation ? findingKey(firstDeviation.doc, firstDeviation.rule) : null);
  const finding = selected && byKey.get(selected);

  return (
    <div className="page">
      <header className="masthead">
        <p className="eyebrow">ConfigTrace · IRDAI compliance audit</p>
        <h1>Do publicly posted Arogya Sanjeevani wordings still carry the 2020 terms?</h1>
        <p className="lede">
          IRDAI's 2024 rules cut waiting periods from 48 to 36 months and the moratorium from eight years to
          five. Insurers had to update by 30 Sep 2024 under the same UIN. Every document below is posted on an
          insurer's website and was read clause by clause: the model only quotes, each quote is checked word for
          word against the PDF, and the value is compared with the rule in code.
        </p>
      </header>

      <Summary />

      <section className="board">
        <Matrix selected={selected} onSelect={setSelected} />
        {finding && <Detail finding={finding} />}
      </section>

      <Method />
      <PlantedEval />
      <footer className="foot">
        Audited {data.generated}. Findings describe documents reachable on insurers' websites. They do not show
        which wording governs a policy sold today, or how any insurer settles claims. Sources: IRDAI and each
        insurer's own website.
      </footer>
    </div>
  );
}

function Summary() {
  const audited = new Set(data.findings.map((f) => f.doc));
  const withDeviation = new Set(data.findings.filter((f) => f.status === "deviation").map((f) => f.doc));
  const recall = data.evals.retrieval?.recall_at_k?.["6"];
  const planted = data.evals.planted?.results;
  const detected = planted?.filter((r) => r.status === "deviation").length;

  return (
    <dl className="summary">
      <Stat value={`${withDeviation.size} of ${audited.size}`} label="posted documents carry a replaced or contradictory term" strong />
      <Stat value={data.findings.filter((f) => f.needs_review).length} label="findings sent to a person, each with its quote and page" />
      <Stat value={recall == null ? "–" : `${Math.round(recall * 100)}%`} label="of rule-stating clauses reach the model (search recall, top 6)" />
      <Stat value={planted ? `${detected} / ${planted.length}` : "pending"} label={planted ? "planted wrong values reported as deviations (details below)" : "planted-error test: built, first run not done yet"} />
    </dl>
  );
}

function Stat({ value, label, strong }) {
  return (
    <div className={strong ? "stat stat-strong" : "stat"}>
      <dt>{value}</dt>
      <dd>{label}</dd>
    </div>
  );
}

function Matrix({ selected, onSelect }) {
  return (
    <div className="matrix-wrap">
      <table className="matrix">
        <caption>Each cell is one rule in one document. Select a cell to see the quoted evidence.</caption>
        <thead>
          <tr>
            <th scope="col" className="rule-head">Rule · in force</th>
            {documents.map((d) => (
              <th scope="col" key={d.id}>
                <span className="insurer">{d.insurer}</span>
                <span className="kind">{d.kind}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rules.map((rule) => (
            <tr key={rule.id}>
              <th scope="row">
                <span className="rule-name">{rule.name}</span>
                <span className="rule-required">{formatRequired(rule)}</span>
              </th>
              {documents.map((d) => {
                const key = findingKey(d.id, rule.id);
                const f = byKey.get(key);
                if (!f) return <td key={key} className="cell cell-pending" title="Not audited yet">·</td>;
                return (
                  <td key={key} className={`cell cell-${f.status}${key === selected ? " is-selected" : ""}`}>
                    <button type="button" onClick={() => onSelect(key)} aria-pressed={key === selected}
                      aria-label={`${d.insurer} ${d.kind}, ${rule.name}: ${STATUS[f.status]}, ${formatValue(rule, f.found)}`}>
                      {cellValue(rule, f)}
                    </button>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <ul className="legend">
        {Object.entries(STATUS).map(([status, label]) => (
          <li key={status}><span className={`swatch cell-${status}`} />{label}</li>
        ))}
        <li><span className="swatch cell-pending" />Not audited yet</li>
      </ul>
    </div>
  );
}

function Detail({ finding }) {
  const rule = rules.find((r) => r.id === finding.rule);
  const doc = documents.find((d) => d.id === finding.doc);
  const source = data.sources[rule.source];
  const pdf = (page) => `${encodeURI(doc.url)}#page=${page}`;

  return (
    <aside className="detail" aria-live="polite">
      <p className={`badge badge-${finding.status}`}>{STATUS[finding.status]}</p>
      <h2>{rule.name}</h2>
      <p className="detail-doc">{doc.insurer} · {doc.kind}</p>
      {doc.note && <p className="doc-note">{doc.note}</p>}

      <dl className="compare">
        <div><dt>The wording says</dt><dd>{formatValue(rule, finding.found)}</dd></div>
        <div><dt>IRDAI requires</dt><dd>{formatRequired(rule)}</dd></div>
      </dl>

      {finding.unquoted.length > 0 && (
        <p className="note">
          The cited clause also states {formatValue(rule, finding.unquoted)}, which the model did not quote. Sent to
          review: a clause holding two values contradicts itself.
        </p>
      )}

      <h3>Quoted from the wording</h3>
      {finding.quotes.length === 0 && <p className="muted">No clause in the wording states this term in words the checker can read.</p>}
      {finding.quotes.map((q, i) => (
        <figure key={i} className="quote">
          <blockquote>{q.text}</blockquote>
          <figcaption><a href={pdf(q.pages[0])} target="_blank" rel="noreferrer">{citation(q)}</a></figcaption>
        </figure>
      ))}

      <h3>The rule</h3>
      {rule.quote && (
        <figure className="quote quote-rule">
          <blockquote>{rule.quote}</blockquote>
          <figcaption>
            <a href={source.url} target="_blank" rel="noreferrer">{source.title}</a>{rule.page ? `, p. ${rule.page}` : ""}
          </figcaption>
        </figure>
      )}
      {rule.superseded && (
        <p className="muted">Under the 2020 guidelines this was {formatValue(rule, rule.superseded.value)}.</p>
      )}
      {rule.note && <p className="muted">{rule.note}</p>}
    </aside>
  );
}

function PlantedEval() {
  const run = data.evals.planted;
  if (!run) return null;
  const n = run.results.length;
  const deviations = run.results.filter((r) => r.status === "deviation").length;
  const reviewed = run.results.filter((r) => r.flagged).length;
  const falseAlarms = run.clean_deviations.length;
  const rows = [
    ["Wrong values planted into up-to-date wordings", n],
    ["Reported as a deviation", `${deviations} (recall ${Math.round((deviations / n) * 100)}%)`],
    ["Not a deviation, but sent to a person", reviewed - deviations],
    ["Passed with no review", n - reviewed],
    ["Clean rules reported as a deviation (false alarms)", falseAlarms],
  ];
  return (
    <section className="method">
      <h2>Planted-error test</h2>
      <table className="evals">
        <tbody>
          {rows.map(([label, value]) => (
            <tr key={label}><th scope="row">{label}</th><td>{value}</td></tr>
          ))}
        </tbody>
      </table>
      <p className="evals-note">
        Value swaps in real wordings, replayed from recorded model answers on every push. They test reading and
        comparing, not every way a wording can be wrong. Method and caveats are in the project README.
      </p>
    </section>
  );
}

function Method() {
  const steps = [
    ["Split", "Each PDF is split at its own clause numbers, so findings cite clauses the insurer would recognise."],
    ["Search", "BM25 picks the six clauses most likely to state each rule. Measured, not assumed: recall is in the figures above."],
    ["Quote", "Gemini copies the words that state the term. It is never told the required value, so it can't steer towards it."],
    ["Verify", "Any quote not found word for word in its clause is rejected and asked for again."],
    ["Compare", "Code reads the number out of the quote and compares it with the rule. Values the quote left out are flagged."],
  ];
  return (
    <section className="method">
      <h2>How each cell is decided</h2>
      <ol>
        {steps.map(([title, text]) => (
          <li key={title}><strong>{title}.</strong> {text}</li>
        ))}
      </ol>
    </section>
  );
}
