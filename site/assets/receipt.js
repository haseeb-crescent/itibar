import { el, link } from "./dom.js";
import { lookup, sourceFile } from "./dataset.js";

const status = document.querySelector("#evidence-status");
const holder = document.querySelector("#evidence-rows");
const params = new URLSearchParams(location.search);
const file = params.get("file") || "";
const key = Number(params.get("key"));
const index = params.has("row") ? Number(params.get("row")) : null;

async function show() {
  const source = await sourceFile(file);
  if (!params.has("key") || !source) {
    status.textContent = "Choose an evidence link from a report, narrator, or finding.";
    return;
  }
  const rows = await lookup(file, key);
  const displayed = index === null ? rows : rows.slice(index, index + 1);
  status.textContent = displayed.length ? `${displayed.length} of ${rows.length} stored rows for this key.` : "The dataset has no row at this link.";
  status.append(" ", link(`${source.base}${file}`, "Download the source Parquet"));
  const code = el("pre");
  code.textContent = JSON.stringify(displayed.map(row => row.payload ? { ...row, payload: JSON.parse(row.payload) } : row),
    (_, value) => typeof value === "bigint" ? value.toString() : value, 2);
  holder.append(code);
}
show().catch(() => { status.textContent = "These rows could not load. You can still download the file from the dataset."; });
