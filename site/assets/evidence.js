import { reference, arabic, el, link } from "./dom.js";
import { addedSections, dataset, lookup, reader, rowLink } from "./dataset.js";
import { renderSection } from "./sections.js";
import "./glossary.js";

const page = document.querySelector("[data-dataset-page]");
const root = document.body.dataset.root;
const kind = page.dataset.datasetPage;
const key = Number(page.dataset.group ?? page.dataset.rawi);
const number = value => value == null ? "—" : Number(value).toLocaleString("en");
const count = (n, one, many = `${one}s`) => `${number(n)} ${Number(n) === 1 ? one : many}`;
// The gold table's "total (kept)" cell: kept chains exclude the documented deviations listed under the case.
function scopeChains(cell) {
  const [total, kept = total] = String(cell ?? "").match(/\d+/g) || [];
  if (!total) return "";
  return kept === total ? count(total, "chain")
    : `${number(kept)} of ${count(total, "chain")}, leaving out the documented deviations below`;
}
const paragraph = (text, style) => el("p", text, style);
const list = (nodes, style) => {
  const ul = el("ul", "", style);
  ul.append(...nodes.map(node => {
    const item = el("li");
    item.append(node);
    return item;
  }));
  return ul;
};
const details = (title, content) => {
  const node = el("details");
  node.append(el("summary", title), content);
  return node;
};
const source = (url, title) => /^https:\/\//.test(url || "") ? link(url, title) : el("span", title);
function inline(content) {
  if (!content?._html) return document.createTextNode(content ?? "");
  // Markup here comes from the site's own name/term helpers. Allow only their
  // inline elements and safe relative links when recreating the DOM.
  const parsed = new DOMParser().parseFromString(content._html.replaceAll("@root/", root), "text/html");
  const copy = node => {
    if (node.nodeType === Node.TEXT_NODE) return document.createTextNode(node.textContent);
    const tag = node.nodeName.toLowerCase();
    const out = el(["a", "bdi", "span", "strong", "code"].includes(tag) ? tag : "span");
    for (const attr of ["class", "lang", "dir", "title", "data-term"]) {
      if (node.hasAttribute(attr)) out.setAttribute(attr, node.getAttribute(attr));
    }
    const href = node.getAttribute("href");
    if (tag === "a" && /^(?:\.\.\/|#)/.test(href || "")) out.setAttribute("href", href);
    out.append(...[...node.childNodes].map(copy));
    return out;
  };
  const fragment = document.createDocumentFragment();
  fragment.append(...[...parsed.body.childNodes].map(copy));
  return fragment;
}

function fulltext(target, { representative, book, machine, human }) {
  const parallel = el("div", "", "parallel");
  const quote = el("blockquote", representative.content, "ar-text");
  quote.lang = "ar"; quote.dir = "rtl";
  if (machine) {
    const english = el("div", "", "en-text");
    const label = el("div", "", "provenance");
    const term = link(`${root}glossary/#machine-translation`, "Machine translation");
    term.className = "term";
    label.append(term, " · the Arabic is the text");
    if (/:hand-correction$/.test(machine.producer || "")) {
      const note = details("Details", document.createTextNode("Machine translated, then corrected by hand against the Arabic."));
      note.className = "model-note";
      label.append(" ", note);
    }
    english.append(paragraph(machine.en), label);
    parallel.append(english);
  }
  parallel.append(quote);
  target.append(parallel);
  if (book) {
    const where = paragraph(`The text as ${book.short || book.title} records it: `, "provenance");
    where.append(reference(representative.no_inbook, representative.standard));
    target.append(where);
  }
  if (human?.text) {
    const translation = el("div", "", "human-translation");
    const credit = paragraph("From ", "provenance");
    credit.append(source(human.url, "HadeethEnc.com"), `, reproduced unmodified${human.retrieved ? `; retrieved ${human.retrieved}` : ""}. It may translate a longer or slightly different wording of the saying.`);
    translation.append(paragraph("A human translation", "label"));
    if (human.title) translation.append(el("p", `“${human.title}”`, "human-title"));
    translation.append(el("blockquote", human.text), credit);
    target.append(translation);
  }
}

function glance(target, sentences) {
  for (const sentence of sentences || []) {
    const line = paragraph("");
    line.append(inline(sentence));
    target.append(line);
  }
}

function grade(target, details) {
  if (!details.differ) target.append(paragraph("Ibn Ḥajar’s and Ibn al-Ṣalāḥ’s readings of the rules agree here.", "quiet"));
  const chain = (people, weak) => {
    const strip = el("ol", "", "chain-line");
    for (const person of people) {
      const name = el("li");
      if (weak.includes(person.node)) name.className = "weak";
      name.append(inline(person.html));
      if (person.level) name.append(" ", el("span", person.level.badge, `badge small lv${person.level.n}`));
      if (person.word) name.append(" ", arabic(person.word));
      strip.append(name);
    }
    return strip;
  };
  for (const reading of details.readings) {
    if (details.differ) target.append(el("h3", `${reading.label}’s reading`));
    if (reading.chain) {
      target.append(el("h4", "The highest-rated chain"), chain(reading.chain.people, reading.weak),
        reference(reading.chain.number, reading.chain.standard, reading.chain.book));
    }
    for (const witness of reading.witnesses) {
      target.append(el("h4", witness.kind ? `The second chain — ${witness.kind}` : "The second chain"));
      const description = paragraph("It avoids ");
      description.append(inline(witness.covers), witness.gloss ? `: ${witness.gloss}.` : ".");
      target.append(description);
      if (witness.chain) target.append(chain(witness.chain.people, []));
      else if (witness.group) target.append(link(`${root}reports/${witness.group}/#chain-${witness.sanad}`, "Open the supporting chain"));
    }
  }
}

function rulings(target, items) {
  for (const item of items || []) {
    const ruling = el("div", "", "ruling");
    const quote = el("blockquote");
    quote.append(arabic(item.quote));
    const cite = paragraph(item.source_book, "quiet");
    if (item.link) cite.append(" · ", source(item.link, "Source page"));
    ruling.append(paragraph(`${item.words}. ${item.effect_words}.`), quote, cite);
    target.append(ruling);
  }
}

function rating(target, { rank, level }) {
  const scale = el("div", "", `scale lv${level}`);
  scale.style.setProperty("--lv", level);
  scale.setAttribute("role", "img");
  scale.setAttribute("aria-label", `Level ${level} on a scale from 1 (companion) to 12 (liar)`);
  const ends = paragraph("", "scale-ends");
  ends.append(el("span", "1 · companion"), el("span", "12 · liar"));
  target.append(scale, ends);
  if (rank) {
    const label = paragraph("The label in the dataset: ");
    label.append(arabic(rank));
    target.append(label);
  }
}

function books(target, groups) {
  groups.forEach((group, index) => {
    const items = el("ul", "", "book-list");
    for (const book of group.books) {
      const row = el("li");
      row.id = `book-${book.id}`;
      row.append(el("b", book.title || book.en || ""), " ", arabic(book.ar));
      for (const [no, standard] of book.references || book.numbers.map(n => [n])) {
        row.append(" ", reference(no, standard));
      }
      items.append(row);
    }
    const collection = details(`${group.label} · ${count(group.books.length, "book")}`, items);
    collection.className = "book-group";
    collection.open = index === 0;
    target.append(collection);
  });
}

function classical(target, { cases, critics }) {
  for (const item of cases) {
    const view = el("div", "", "case");
    view.id = item.id;
    for (const cite of item.source || []) {
      const claim = paragraph(`${cite.author}, ${cite.work}. ${cite.claim} `, "case-claim");
      if (cite.url) claim.append(source(cite.url, "Source text"));
      view.append(claim);
    }
    const scope = item.scoped;
    const result = paragraph("What itibar finds. ");
    if (scope["κ all"]) {
      const chains = scopeChains(scope["scope chains (kept)"]);
      result.append(`${count(scope["κ all"], "independent line")} with everyone counted and ${number(scope["κ thiqa+"])} with trustworthy narrators only${item.scope?.companion ? ", counting only the chains through the companion the account names" : ""}${chains ? ` (${chains})` : ""}. `);
    }
    if (item.carriers) {
      const here = page.dataset.lines;
      result.append(`These counts take all ${number(item.carriers.length)} wordings of this hadith together (al-Kattānī’s list, entry ${item.wording_entry}); `
        + (here ? `the ${number(here)} at the top of this page is this wording alone. ` : "the count at the top of this page is this wording alone. "));
    } else result.append("Measured within this saying. ");
    if (item.disagreement) result.append(item.disagreement);
    view.append(result);
    if (item.known_deviations?.length) view.append(details("Documented deviations", list(item.known_deviations.map(row => `${row.reason} (chains ${row.sanad_ids.join(", ")})`))));
    target.append(view);
  }
  if (critics?.shown?.length) {
    target.append(el("h3", "What the critics said"), paragraph("Remarks written beside their chains, quoted in the original Arabic.", "quiet"));
    for (const critic of critics.shown) {
      const quote = el("blockquote");
      quote.append(arabic(critic.quote));
      const citation = paragraph(critic.citation || "", "quiet");
      if (critic.number != null) {
        citation.replaceChildren((critic.citation || "").replace(/, hadith \d+$/, ""), " · ", reference(critic.number, critic.standard));
      }
      if (critic.url) citation.append(" · ", source(critic.url, "Source"));
      const item = el("div", "", "critic");
      const summary = paragraph("");
      summary.append(inline(critic.summary));
      item.append(summary, quote, citation);
      target.append(item);
    }
    if (critics.more) target.append(link(`${root}downloads/`, `${number(critics.more)} more in the verdicts data`));
  }
}

function specialists(target, spec) {
  target.append(paragraph("The numbers behind the sentences above. κ counts independent lines.", "lede"));
  const table = el("table", "", "kappa");
  const head = table.createTHead().insertRow();
  for (const label of ["Narrators counted", "Independent lines (κ)", "Lower bound", "Bottlenecks"]) {
    const th = el("th", label); th.scope = "col"; head.append(th);
  }
  const body = table.createTBody();
  for (const row of spec.rows) {
    const tr = body.insertRow();
    const label = el("th", row.label); label.scope = "row"; tr.append(label);
    for (const n of [row.k, row.lower]) {
      const cell = tr.insertCell(); cell.className = "n"; cell.textContent = number(n);
    }
    const cut = tr.insertCell();
    row.cut.forEach((name, index) => cut.append(index ? ", " : "", inline(name)));
    if (!row.cut.length) cut.textContent = "None";
  }
  target.append(table);
  for (const row of spec.scoped) {
    const sentence = paragraph("The classical account counts only the chains through ");
    sentence.append(inline(row.who), `. Of ${row.total}, ${row.kept} remain after setting aside documented deviations, giving ${row.k} independent lines with everyone and ${row.k_thiqa} with trustworthy narrators only.`);
    target.append(sentence);
  }
  if (spec.zero) target.append(paragraph(`No line. ${spec.zero}.`));
  const facts = el("dl", "", "facts");
  const cls = spec.number_class;
  const classification = el("dd", cls ? `${cls.term} — ${cls.gloss} ` : "Unassigned");
  if (cls) classification.append(arabic(cls.arabic));
  facts.append(el("dt", "Number class"), classification);
  for (const [title, entries] of [["Common link", spec.common],
    ["Common link, Juynboll’s rule", spec.common_juynboll], ["Dates of bottlenecks", spec.cuts]]) {
    if (!entries) continue;      // a release made before D266 has no common link by his rule
    const row = el("dd", entries.length ? "" : "None");
    entries.forEach((item, index) => row.append(index ? "; " : "", inline(item.html), item.died ? ` (${item.died})` : ""));
    facts.append(el("dt", title), row);
  }
  const tools = el("div");
  tools.dataset.specialistTools = "";
  const download = link(rowLink("site/record-reader.parquet", key), "Download this saying’s record (JSON)", "button");
  download.dataset.downloadRecord = "";
  target.append(facts, tools, download);
  document.dispatchEvent(new Event("itibar:specialists"));
}

function roles(target, groups) {
  for (const { label, rows } of groups) {
    const items = ([gid, en, ar]) => link(`${root}reports/${gid}/`, en || ar);
    target.append(el("h3", `${label} (${number(rows.length)})`), list(rows.slice(0, 3).map(items), "report-list"));
    if (rows.length <= 3) continue;
    const remainder = rows.slice(3);
    const content = el("div");
    const pageSize = 75;
    let offset = 0;
    function render() {
      const previous = el("button", "Previous");
      const next = el("button", "Next");
      previous.disabled = offset === 0;
      next.disabled = offset + pageSize >= remainder.length;
      previous.onclick = () => { offset -= pageSize; render(); };
      next.onclick = () => { offset += pageSize; render(); };
      content.replaceChildren(list(remainder.slice(offset, offset + pageSize).map(items), "report-list"),
        previous, ` Page ${offset / pageSize + 1} of ${Math.ceil(remainder.length / pageSize)} `, next);
    }
    render();
    target.append(details("More", content));
  }
}

function people(target, data) {
  target.append(paragraph("Those he most often narrates from, and who most often narrate from him, counted in sayings.", "lede"));
  const columns = el("div", "", "people-cols");
  for (const label of ["Teachers", "Students"]) {
    const field = label.toLowerCase();
    const entries = el("div");
    entries.append(el("h3", `${label} (${number(data[`n_${field}`])})`));
    if (!data[field].length) {
      entries.append(paragraph(field === "teachers" ? "He is the first link in every chain he appears in."
        : "No one narrates from him in these chains. He wrote the sayings down himself.", "quiet"));
    }
    entries.append(list(data[field].map(item => {
        const person = el("span");
        person.append(inline(item.html), ` ${number(item.reports)}`);
        return person;
      }), "people-list"));
    columns.append(entries);
  }
  target.append(columns);
}

function sayings(target, items) {
  target.append(paragraph(items.length ? `${number(items.length)} statements, earliest critic first.` : "The dataset records no critic’s statement about him.", "lede"));
  target.append(list(items.map(item => {
    const row = el("div", "", "saying");
    const quote = el("blockquote");
    quote.append(arabic(item.text));
    row.append(item.critic ? el("span", item.critic) : arabic(item.critic_ar), quote);
    return row;
  }), "sayings"));
}

function status(target, load) {
  let started = false;
  return async () => {
    if (started) return;
    started = true;
    const feedback = paragraph("Loading the evidence…", "quiet");
    feedback.setAttribute("role", "status");
    target.replaceChildren(feedback);
    try {
      const content = await load();
      target.replaceChildren();
      content(target);
      const id = location.hash.slice(1);
      const anchor = document.getElementById(id);
      if (anchor && target.contains(anchor)) {
        const parent = anchor.closest("details");
        if (parent) parent.open = true;
        anchor.scrollIntoView();
      }
    } catch {
      started = false;
      feedback.textContent = "The evidence could not load. ";
      const button = el("button", "Retry");
      button.type = "button";
      button.onclick = statusRetry;
      feedback.append(button, " · ", link(`${root}downloads/`, "Open the dataset"));
      target.replaceChildren(feedback);
    }
  };
  function statusRetry() {
    return status(target, load)();
  }
}

const observer = new IntersectionObserver(entries => {
  for (const entry of entries) {
    if (!entry.isIntersecting) continue;
    observer.unobserve(entry.target);
    loaders.get(entry.target)();
  }
}, { rootMargin: "100px" });
const loaders = new Map();
function mount(target, load) {
  const start = status(target, load);
  const parent = target.closest("[data-evidence-toggle]");
  if (parent) parent.addEventListener("toggle", () => { if (parent.open) start(); });
  else {
    loaders.set(target, start);
    observer.observe(target);
  }
  if (target.closest("section")?.id === "books" && /^#book-\d+$/.test(location.hash)) start();
}

const legacy = { fulltext, glance, grade, books, classical, specialists, roles, people, sayings, rulings, "rating-extra": rating };
for (const target of page.querySelectorAll("[data-evidence]")) {
  const name = target.dataset.evidence;
  mount(target, async () => {
    const data = await reader(`${kind}-reader`, key);
    if (!data) throw new Error("Missing reader row");
    return element => legacy[name](element, data[name]);
  });
}

const sections = page.querySelector("[data-sections]");
const ids = new Set(sections.dataset.sections.split(" "));
const children = JSON.parse(sections.dataset.children || "{}");
async function addDeclarations(definitions, extension = false) {
  for (const definition of definitions || []) {
    const { id, file } = definition;
    if (!/^[a-z][a-z0-9-]*$/.test(id) || document.getElementById(id)) continue;
    if (!extension && !ids.has(id)) continue;
    const rowKey = definition.key === "group_id" ? Number(page.dataset.theme || key) : key;
    if (extension && (definition.key === "cluster_key" && !page.hasAttribute("data-saying")
        || !(await lookup(file, rowKey))?.length)) continue;
    const region = el("section", "", "page-section");
    region.id = id;
    const heading = el("h2", definition.title);
    if (definition.arabic) heading.append(" ", arabic(definition.arabic));
    region.append(heading);
    if (definition.intro) region.append(paragraph(definition.intro));
    const terms = paragraph("", "quiet");
    for (const [term, label] of Object.entries(definition.glossary || {})) {
      terms.append(link(`${root}glossary/#${term}`, label), " ");
    }
    if (terms.childNodes.length) region.append(terms);
    for (const [k, cid] of children[id] || [[rowKey, null]]) {
      const body = el("div");
      if (cid) {
        const path = cid.slice(1).replace("-", "/");
        const panel = details(`Saying ${path}`, body);
        panel.dataset.evidenceToggle = "";
        body.before(link(`${root}reports/${path}/`, "Open saying"));
        region.append(panel);
      } else region.append(body);
      mount(body, async () => {
        const rows = await lookup(file, k);
        return element => renderSection(element, rows, definition, k, cid);
      });
    }
    sections.append(region);
    if (location.hash === "#" + id) region.scrollIntoView();
  }
}
dataset().then(async config => {
  await addDeclarations(config.sections[kind]);
  const more = await addedSections();
  await addDeclarations(more?.sections[kind], true);
}).catch(() => {
  sections.append(paragraph("Additional evidence could not load.", "quiet"), link(`${root}downloads/`, "Open the dataset"));
});
