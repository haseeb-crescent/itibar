import { reference, arabic, el, link } from "./dom.js";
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

function wording(target, [data], definition, key, cid) {
  if (!data) {
    target.append(el("p", "The alignment records no differing readings for this saying."));
    return;
  }
  const opening = el("p");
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
        chains.append(list(row.chains.map(id => chainLink(id, cid)), `${formatted(row.chains.length)} chains`));
      } else chains.append("No recorded chain tied to this reading");
      const refs = (row.versions || []).map(v => data.citations?.[v]).filter(Boolean);
      if (refs.length) chains.append(list(refs.map(([, no, standard]) => reference(no, standard)), "Book records"));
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
    target.append(el("p", "The audit did not map an occurrence in al-Mizzī’s index to this saying."));
    return;
  }
  const { routes, impact, mapped } = data;
  const intro = el("p", "The audit mapped ");
  intro.append(receipt(definition, key, formatted(mapped.length)), " index occurrences to this saying and compared ",
    receipt(definition, key, formatted(routes.length)), " candidate chains. The occurrence map includes uncertain matches.");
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
  } else target.append(el("p", "This saying was outside the audit’s scratch comparison."));
  for (const route of routes) {
    const content = el("div");
    const claim = el("blockquote"); claim.append(arabic(route.raw_occurrence)); content.append(claim);
    for (const item of route.link_rows) {
      const line = el("p", categories[item.category] || item.category.replaceAll("_", " "));
      line.append(" · Index ", arabic(item.mizzi_name?.written || "—"), " · Corpus ", arabic(item.corpus_name || "—"));
      content.append(line);
    }
    content.append(citation(route.citation), " · ", route.cluster ? chainLink(route.sanad_id, route.cluster) : el("span", `Corpus chain ${route.sanad_id}`));
    const panel = el("details");
    panel.append(el("summary", route.exact ? "Chain agrees" : route.complete ? "Chain comparison" : "Partial chain comparison"), content);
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

function chainLink(id, cid) {
  const url = cid ? `${root}reports/${cid.slice(1).replace("-", "/")}/` : "";
  return link(`${url}#chain-${id}`, `Chain ${id}`);
}

const works = {
  daraqutni_ilal: "al-Dāraquṭnī · al-ʿIlal", daraqutni_tatabbu: "al-Dāraquṭnī · al-Tatabbuʿ",
  ibn_abi_hatim: "Ibn Abī Ḥātim · al-ʿIlal", tirmidhi_kabir: "al-Tirmidhī · al-ʿIlal al-kabīr",
};
const critics = {
  daraqutni: "al-Dāraquṭnī", bukhari: "al-Bukhārī", ahmad: "Aḥmad", ali_ibn_al_madini: "ʿAlī b. al-Madīnī",
  abu_zura: "Abū Zurʿa", abu_hatim: "Abū Ḥātim", ibn_abi_hatim: "Ibn Abī Ḥātim", tirmidhi: "al-Tirmidhī", darimi: "al-Dārimī",
};
const forms = {
  raised: "raised to the Prophet", stopped_companion: "stops at a Companion", stopped_successor: "stops at a Successor",
  connected: "connected chain", disconnected: "broken chain", extra_narrator: "additional narrator", other: "other variation",
};
const positions = {
  exact: "common link", partial: "partial common link", one_off_student: "near the common link, one student away",
  one_off_teacher: "near the common link, one teacher away", above: "elsewhere, above the common link",
  below: "elsewhere, below the common link", elsewhere: "elsewhere in the network", no_common_link: "no common link",
};
const decisions = {
  prefer: "preferred", both: "accepted both forms", reject: "rejected", none: "gave no preference",
  unresolvable: "left the choice unresolved", whole: "addressed the hadith as a whole",
};
const versionName = id => String(id).replace(/^v(\d+)$/, "version $1");
const nameOf = name => critics[name] || name?.replaceAll("_", " ") || "Unnamed critic";

function ilal(target, [cases], definition, key) {
  for (const item of cases) {
    target.append(el("h3", `${works[item.work]} · ${item.case_id}`), citation(item.citation));
    if (item.answerers?.length) target.append(el("p", item.answerers.map(nameOf).join(" and ")));
    const disputes = new Set([...item.versions, ...item.rulings].map(v => v.dispute));
    for (const id of disputes) {
      const versions = item.versions.filter(v => v.dispute === id);
      const pivot = versions.find(v => v.pivot);
      if (disputes.size > 1) target.append(el("h4", id?.replace(/^d(\d+)$/, "Dispute $1") || "Whole case"));
      if (pivot) {
        const line = el("p", "Pivot · ");
        line.append(arabic(pivot.pivot), " · ", positions[pivot.network?.cls_base] || "position unscored");
        target.append(line);
      }
      for (const v of versions) {
        const line = el("p");
        line.append(el("strong", versionName(v.version)), " · ", v.form.map(f => forms[f] || f.replaceAll("_", " ")).join(", "));
        if (v.route.length) line.append(" · from ", arabic(v.route.join(" عن ")));
        if (v.carriers.length) line.append(" · carried by ", arabic(v.carriers.join("، ")));
        if (v.wording) line.append(" · ", arabic(v.wording));
        target.append(line);
        if (v.chains.length) target.append(list(v.chains.map(pair => chainLink(...pair)), `Mapped chains (${v.chains.length})`));
      }
      for (const ruling of item.rulings.filter(r => r.dispute === id)) {
        const line = el("p", `${nameOf(ruling.critic || ruling.by)} ${decisions[ruling.outcome] || "commented on the dispute"}`);
        if (ruling.preferred.length) line.append(ruling.outcome === "both" ? " · " : " ", ruling.preferred.map(versionName).join(", "));
        if (ruling.rejected.length) line.append(ruling.outcome === "reject" ? " " : " and rejected ", ruling.rejected.map(versionName).join(", "));
        line.append(".");
        target.append(line);
        if (ruling.words.length) target.append(list(ruling.words.map(arabic), "The critic’s words"));
      }
    }
  }
}
function climb(target, [samples]) {
  const labels = {"a-dev": "A · development", "a-held": "A · held out", "b-pilot": "B · pilot", "b-sealed": "B · sealed"};
  const found = {no: "no twin", text: "the same core text", ruling: "the same ruling only"};
  for (const r of samples) {
    target.append(el("h3", `Study ${labels[r.task]} · ${r.case || r.id}`));
    if (r.task.startsWith("a-")) {
      target.append(el("p", "The readers looked for the raised and stopped forms in a critic’s dispute."));
      if (!r.sent) {
        target.append(el("p", "This case was outside the reading stage. No agreement score is available."));
        continue;
      }
      target.append(el("p", `Jointly identified versions · Prophetic side ${r.raised.length}, stopped side ${r.stopped.length} ${[...new Set(r.stopped)].join(", ")}.`));
    } else {
      const level = {companion: "Companion", successor: "Successor"}[r.level] || "stopped";
      const search = r.up ? `a Prophetic twin of a ${level} record` : "a Companion or Successor twin of a Prophetic record";
      target.append(el("p", `The readers looked for ${search}. ${r.joint === "no" ? "There was no jointly identified twin" : "Both identified " + found[r.joint]}${r.stops.length ? " (" + r.stops.join(", ") + ")" : ""}.`));
      if (r.either !== r.joint) target.append(el("p", `At least one reader identified ${found[r.either]}.`));
    }
    target.append(el("p", r.same ? "The readers chose the same matches for every candidate." : "The readers did not choose the same matches for every candidate."));
  }
}
function lists(target, [entries]) {
  for (const e of entries) {
    target.append(el("h3", `${e.list === "kattani" ? "al-Kattānī" : "al-Suyūṭī"} · entry ${e.entry}`), arabic(e.wording));
    target.append(el("p", e.author_count ? `Numbered companions in this entry · ${e.author_count}.` : "No separate companion count recorded."));
    if (e.suyuti_count && e.list === "kattani") target.append(el("p", `Count attributed to al-Suyūṭī · ${e.suyuti_count}.`));
    const measure = (unit, all, trusted, people) => el("p", all == null ? `${unit} · no matched bundle.` :
      `${unit} · ${people} companions, ${all} independent lines, ${trusted} with trustworthy narrators only.`);
    target.append(measure("Wording", e.wording_all, e.wording_thiqa, e.wording_companions),
      measure("Meaning", e.pool_kappa_all, e.pool_kappa_thiqa_up, e.pool_companions));
  }
}
const comparisons = {
  aisha_marital_age: "Hishām carries most chains. Counting the chains Little treats as secondary as separate lines places the common link at ʿĀʾisha.",
  man_kadhaba: "All the companions Ibn Ḥajar calls sound appear on the chains. His companion count and the independent lines measure different things.",
  innama_al_amal: "The single early line dominates. The books here record fewer students below Yaḥyā than the classical estimates.",
};
function studies(target, [cases]) {
  for (const [slug, data] of Object.entries(cases)) {
    const line = el("p");
    const counts = Object.entries(data.counts || {}).map(([label, n]) => {
      const [kind, result] = label.split("/");
      const subject = {hub: "leading branch", partial: "partial link", branch: "branch", wording: "wording",
        independent: "independent line", context: "context", date: "date", place: "place"}[kind] || kind;
      const outcome = {open: "left open", present: "found", observed: "observed", unseen: "unseen",
        agree: "matched", different: "differed", bound: "bounded by a book date", residence: "residence only"}[result];
      return outcome ? `${subject} · ${n} ${outcome}` : `${n} ${kind.replaceAll("_", " ")}`;
    });
    line.append(link(`${root}cases/${slug}/`, data.title || data), " · ", comparisons[slug] || counts.join(", "));
    target.append(line);
  }
}
function dated(target, [dates]) {
  const table = el("table");
  const header = table.createTHead().insertRow();
  for (const title of ["By AH", "All", "Trustworthy", "After date check · all / trustworthy"]) header.append(el("th", title));
  const body = table.createTBody();
  for (const [year, all, trusted, a, t] of dates) {
    const row = body.insertRow();
    for (const value of [year, all, trusted, a == null ? "Unchanged" : `${a} / ${t}`]) row.insertCell().textContent = value;
  }
  target.append(el("p", "The date check sets a chain aside if the dates leave no year for a hearing from age five and al-Mizzī does not list the pair."), table);
}

export function renderSection(target, rows, definition, key, cid) {
  const renderer = { wording, identity, audit, ilal, climb, studies, dated, lists }[definition.template];
  if (renderer) {
    renderer(target, rows.map(row => JSON.parse(row.payload)), definition, key, cid);
    target.append(receipt(definition, key, "Check these rows"));
    return;
  }
  declaredTable(target, rows, definition, key);
}
