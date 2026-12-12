import { arabic, el, link } from "./dom.js";
import { rowLink } from "./dataset.js";

const root = document.body.dataset.root;
const formatted = number => Number(number).toLocaleString("en");
const list = (items, label) => {
  const panel = el("details");
  const ul = el("ul");
  for (const item of items) {
    const row = el("li");
    row.append(item);
    ul.append(row);
  }
  panel.append(el("summary", label), ul);
  return panel;
};

function citation(text) {
  const match = /^\[([^\]]+)\]\((https:\/\/shamela\.ws\/book\/\d+\/\d+)\)$/.exec(text || "");
  if (!match) return arabic(text ?? "");
  const anchor = link(match[2], match[1]);
  anchor.lang = "ar"; anchor.dir = "rtl";
  return anchor;
}

function receipt(definition, key, text, row = 0) {
  return link(rowLink(definition.file, key, row), text);
}

const differences = {
  same: "Reference reading", spelling: "Spelling", omission: "Omission",
  addition: "Addition", substitution: "Different words", transposition: "Different order",
  function_word: "Connecting word", morphology: "Word form", lexical: "Word choice",
  reorder: "Different order", gap: "Gap in the text",
};

function wording(target, [data], definition, key) {
  if (!data) {
    target.append(el("p", "The alignment records no differing readings for this report."));
    return;
  }
  const opening = el("p", "The corpus records ");
  opening.append(receipt(definition, key, formatted(data.record.kappa_all ?? 0)), " independent lines with everyone counted. ");
  if (data.fit?.branches?.length) {
    opening.append("The wording sorts by its chains at the branches of ",
      ...data.fit.branches.filter((row, index, all) => row.name && all.findIndex(candidate => candidate.name === row.name) === index)
        .map((row, index) => { const part = el("span"); part.append(index ? ", " : "", arabic(row.name)); return part; }),
      ". ", receipt(definition, key, "Read the node evidence"), ".");
  } else {
    opening.append(data.fit?.tested
      ? "The wording test found no branch where the readings sorted by their chains."
      : "The branch test gives no comparison for these chains.");
  }
  target.append(opening);
  if (!data.readings.length) {
    target.append(el("p", "No differing readings were aligned."));
    return;
  }
  const table = el("table", "", "reading-sites");
  const head = table.createTHead().insertRow();
  for (const title of ["Place", "Reading", "Recorded chains", "Difference", "Weight in the test"]) {
    const cell = el("th", title); cell.scope = "col"; head.append(cell);
  }
  const body = table.createTBody();
  const places = new Map();
  const pageSize = 40;
  const controls = el("div", "", "evidence-pagination");
  let offset = 0;
  for (const row of data.readings) {
    if (!places.has(row.site_id)) places.set(row.site_id, places.size + 1);
  }
  function draw() {
    body.replaceChildren();
    for (const row of data.readings.slice(offset, offset + pageSize)) {
      const tr = body.insertRow();
      tr.insertCell().append(receipt(definition, key, String(places.get(row.site_id))));
      const text = tr.insertCell();
      text.append(row.reading_raw ? arabic(row.reading_raw) : el("span", "No words here"));
      if (row.gloss) text.append(el("p", row.gloss), el("small", "Machine translation"));
      const chains = tr.insertCell();
      if (row.chains?.length) {
        chains.append(list(row.chains.map(id => link(`#chain-${id}`, `Chain ${id}`)), `${formatted(row.chains.length)} chains`));
      } else chains.append("No recorded chain tied to this reading");
      const entry = data.entries.find(candidate => candidate.site_id === row.site_id && candidate.reading_id === row.reading_id && candidate.name);
      if (entry) {
        const p = el("p", "Located at the branch of ");
        p.append(arabic(entry.name));
        chains.append(p);
      }
      tr.insertCell().textContent = differences[row.cls] || (row.cls || "Unclassified").replaceAll("_", " ");
      const weight = tr.insertCell();
      if (row.class_w == null) weight.textContent = "No separate weight recorded";
      else {
        const label = row.multiplier == null ? `Class weight ${row.class_w}`
          : `${Number(row.multiplier).toLocaleString("en", { maximumFractionDigits: 2 })}× typical weight`;
        weight.append(receipt(definition, key, label), el("small", ` · recurs in ${formatted(row.recurrence)} meaning groups`));
      }
    }
    const prev = el("button", "Previous readings");
    const next = el("button", "Next readings");
    prev.disabled = offset === 0; next.disabled = offset + pageSize >= data.readings.length;
    prev.onclick = () => { offset -= pageSize; draw(); };
    next.onclick = () => { offset += pageSize; draw(); };
    controls.replaceChildren(prev, ` ${formatted(offset + 1)}–${formatted(Math.min(offset + pageSize, data.readings.length))} `, next);
  }
  draw();
  const scroll = el("div", "", "table-scroll");
  scroll.tabIndex = 0; scroll.setAttribute("aria-label", "Table of differing readings");
  scroll.append(table);
  target.append(scroll, controls);
}

const confidence = {
  high: "High confidence. This link meets the study’s threshold for a settled identity.",
  medium: "Moderate confidence. The evidence supports a possible link and leaves the identity open.",
  low: "Low confidence. The proposed link remains open.",
  ambiguous: "The evidence leaves several possible identities.",
  unresolved: "The link to the corpus could not be resolved.",
};

function identity(target, [data], definition, key) {
  if (!data?.biographies?.length) {
    target.append(el("p", "The identity layer has no linked dictionary entry for this narrator."));
    return;
  }
  for (const bio of data.biographies) {
    const title = el("h3");
    title.append(arabic(bio.full_name));
    target.append(title, el("p", confidence[bio.confidence] || confidence.unresolved));
    const source = el("p");
    source.append(citation(bio.citation), " · ", receipt(definition, key, "Dictionary and corpus record"));
    target.append(source);
    const corpus = data.corpus_metadata;
    if (bio.death_years.length || corpus.death_year) {
      target.append(el("p", `Death dates given in the dictionary: ${bio.death_years.join(", ") || "unrecorded"} AH. The corpus gives ${corpus.death_year ? `${corpus.death_year} AH` : "no date"}.`));
    }
    if (bio.classical_generation || corpus.generation) {
      const line = el("p", "Generation given in the dictionary: ");
      line.append(arabic(bio.classical_generation || "unrecorded"), `. The corpus gives ${corpus.generation ?? "no generation"}.`);
      target.append(line);
    }
    for (const [label, direction] of [["Teachers named in the dictionary", "teacher"], ["Students named in the dictionary", "student"]]) {
      const items = bio.relationships.filter(row => row.direction === direction).map(row => {
        const text = el("span");
        text.append(arabic(row.written), " · ", citation(row.citation));
        return text;
      });
      if (items.length) target.append(list(items, label));
    }
  }
}

const categories = {
  same_person: "Same person in both readings", different_person: "Different named persons",
  compatible_unconfirmed: "Compatible wording, identity unconfirmed",
  missing_in_corpus: "A name in the index has no paired corpus name",
  extra_in_corpus: "A name in the corpus has no paired index name",
  corpus_only: "Corpus name only", index_only: "Index name only",
};

function audit(target, [data], definition, key) {
  if (!data) {
    target.append(el("p", "The audit did not map an occurrence in al-Mizzī’s index to this report."));
    return;
  }
  const { routes, impact, mapped } = data;
  const intro = el("p", "The audit mapped ");
  intro.append(receipt(definition, key, formatted(mapped.length)), " index occurrences to this report and compared ",
    receipt(definition, key, formatted(routes.length)), " candidate routes. The occurrence map includes uncertain matches.");
  target.append(intro);
  if (impact.length) {
    const { before, after } = impact[0];
    const fields = [["edges", "links"], ["kappa", "independent-line counts"], ["cut_vertices", "bottlenecks"], ["common_links", "common links"]];
    const changed = fields.filter(([key]) => JSON.stringify(before[key]) !== JSON.stringify(after[key])).map(([, label]) => label);
    const stayed = fields.filter(([, label]) => !changed.includes(label)).map(([, label]) => label);
    const line = el("p", "In the scratch comparison ");
    line.append(receipt(definition, key, changed.length ? `${changed.join(", ")} changed` : "the measured bundle stayed the same"),
      stayed.length && changed.length ? ` while ${stayed.join(", ")} stayed the same.` : ".");
    target.append(line);
  } else target.append(el("p", "This report was outside the audit’s scratch comparison."));
  for (const route of routes) {
    const content = el("div");
    const claim = el("blockquote"); claim.append(arabic(route.raw_occurrence)); content.append(claim);
    for (const item of route.link_rows) {
      const line = el("p", categories[item.category] || item.category.replaceAll("_", " "));
      line.append(" · Index ", arabic(item.mizzi_name?.written || "—"), " · Corpus ", arabic(item.corpus_name || "—"));
      content.append(line);
    }
    content.append(citation(route.citation), " · ", link(`#chain-${route.sanad_id}`, "Corpus chain"));
    const panel = el("details");
    panel.append(el("summary", route.exact ? "Route agrees" : route.complete ? "Route comparison" : "Partial route comparison"), content);
    target.append(panel);
  }
}

function declaredTable(target, rows, definition, key) {
  const columns = definition.columns || [];
  if (!rows.length) {
    target.append(el("p", "No entries are recorded for this page."));
    return;
  }
  const table = el("table");
  const header = table.createTHead().insertRow();
  for (const column of columns) {
    const cell = el("th", column.title);
    cell.scope = "col"; header.append(cell);
  }
  header.append(el("th", "Evidence"));
  const body = table.createTBody();
  rows.forEach((row, index) => {
    const line = body.insertRow();
    for (const column of columns) {
      const value = row[column.field];
      const text = typeof value === "object" && value !== null ? JSON.stringify(value, (_, item) => typeof item === "bigint" ? item.toString() : item) : String(value ?? "—");
      line.insertCell().append(column.arabic ? arabic(text) : document.createTextNode(text));
    }
    line.insertCell().append(receipt(definition, key, "View row", index));
  });
  target.append(table);
}

export function renderSection(target, rows, definition, key) {
  const renderer = { wording, identity, audit }[definition.template];
  if (renderer) return renderer(target, rows.map(row => JSON.parse(row.payload)), definition, key);
  declaredTable(target, rows, definition, key);
}
