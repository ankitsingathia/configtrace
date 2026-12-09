// Turns rule values into plain English. One formatter per reader in rules.py.
const rupees = (n) => `₹${n.toLocaleString("en-IN")}`;

const FORMAT = {
  months: (v) => `${[].concat(v).join(" / ")} months`,
  days: (v) => `${[].concat(v).join(" / ")} days`,
  copay: (v) => `${v}%`,
  rupees: (v) => rupees(v),
  percent_cap: (v) => `${v.percent}% of sum insured, max ${rupees(v.max_rs)}`,
  bonus: (v) => `${v.per_year_percent}% a year, up to ${v.max_percent}%`,
  age_range: (v) => `${v.min_years} to ${v.max_years} years`,
  deductible: (v) => (v === "none" ? "No deductible" : "Deductible stated"),
};

export function formatValue(rule, value) {
  if (value == null) return "not found";
  const format = FORMAT[rule.read];
  return format ? format(value) : String(value);
}

export function formatRequired(rule) {
  if (rule.check === "not_checked") return "Not judged";
  const value = formatValue(rule, rule.in_force);
  return rule.check === "max" ? `at most ${value}` : value;
}

// The short value shown inside a matrix cell.
export function cellValue(rule, finding) {
  const v = finding.found;
  if (finding.status === "not_checked") return "–";
  if (v == null) return "?";
  if (rule.read === "months") return String(Math.max(...v));
  if (rule.read === "days") return [].concat(v).join("/");
  if (rule.read === "percent_cap") return `${v.percent}%`;
  if (rule.read === "bonus") return `${v.per_year_percent}/${v.max_percent}`;
  if (rule.read === "age_range") return `${v.min_years}–${v.max_years}`;
  if (rule.read === "rupees") return `${v / 1000}k`;
  if (rule.read === "deductible") return v === "none" ? "none" : "yes";
  if (rule.read === "copay") return `${v}%`;
  return String(v);
}

// Clause-split chunks carry the insurer's own clause number; block chunks ("p6-b2") don't.
export function citation(quote) {
  const [from, to] = quote.pages;
  const pages = from === to ? `p. ${from}` : `pp. ${from}–${to}`;
  return /^p\d+-b\d+/.test(quote.clause) ? pages : `clause ${quote.clause.split("~")[0]} · ${pages}`;
}

export const STATUS = {
  deviation: "Deviation",
  unreadable: "Needs a person",
  ok: "Matches",
  not_checked: "Reported only",
};
