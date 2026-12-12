// The config pins the dataset. Each lookup reads one small index block and
// one contiguous Parquet row group, with no footer scan or HEAD request.
import { parquetReadObjects } from "./vendor/hyparquet.mjs";

const root = document.body.dataset.root;
const requests = new Map();

function cached(key, fetcher) {
  if (!requests.has(key)) {
    requests.set(key, fetcher().catch(error => { requests.delete(key); throw error; }));
  }
  return requests.get(key);
}

async function json(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Dataset metadata: HTTP ${response.status}`);
  return response.json();
}

export function dataset() {
  return cached("config", async () => {
    const config = await json(`${root}assets/dataset.json`);
    const base = config.local ? `${root}dataset/`
      : `https://huggingface.co/datasets/${config.dataset}/resolve/${config.revision}/`;
    return { ...config, base, ...(await json(`${base}site/runtime.json`)) };
  });
}


export function addedSections() {
  return cached("added-sections", async () => {
    const config = await dataset();
    if (config.local) return null;
    const account = `https://huggingface.co/datasets/${config.dataset}/resolve/`;
    try {
      const catalog = await json(`${account}main/site/sections.json`);
      if (catalog.format !== 1 || catalog.base !== config.revision || !/^[0-9a-f]{40}$/.test(catalog.revision)) return null;
      return { ...catalog, base: `${account}${catalog.revision}/` };
    } catch {
      return null;
    }
  });
}

export async function sourceFile(name) {
  const base = await dataset();
  const catalog = Object.hasOwn(base.files, name) ? base : await addedSections();
  if (!catalog || !Object.hasOwn(catalog.files, name)) return null;
  if (!/^[\w./-]+$/.test(name) || name.includes("..") || name.startsWith("/")) return null;
  const metadata = catalog.files[name];
  if (metadata !== name.replace(/\.parquet$/, ".index.json")) return null;
  return { base: catalog.base, metadata };
}

async function readRange(url, start, end) {
  const response = await fetch(url, { headers: { Range: `bytes=${start}-${end - 1}` } });
  const contentRange = response.headers.get("Content-Range");
  if (response.status !== 206 || (contentRange && !contentRange.startsWith(`bytes ${start}-${end - 1}/`))) {
    await response.body?.cancel();
    throw new Error(`Expected HTTP 206 for ${url}`);
  }
  const bytes = await response.arrayBuffer();
  if (bytes.byteLength !== end - start) throw new Error("Incomplete dataset byte range");
  return bytes;
}

function findBlock(blocks, key) {
  let low = 0, high = blocks.length;
  while (low < high) {
    const middle = (low + high) >>> 1;
    if (blocks[middle][1] < key) low = middle + 1;
    else high = middle;
  }
  const block = blocks[low];
  return block?.[0] <= key ? block : null;
}

export function lookup(name, key) {
  return cached(`${name}:${key}`, async () => {
    if (!Number.isSafeInteger(key) || key < 0) return [];
    const file = await sourceFile(name);
    if (!file) return [];
    const { base, metadata } = file;
    const descriptor = await cached(base + metadata, () => json(base + metadata));
    const block = findBlock(descriptor.blocks, key);
    if (!block) return [];
    const [, , blockStart, blockEnd] = block;
    const index = `${base}${name.replace(/\.parquet$/, ".index")}`;
    const bytes = await readRange(index, blockStart, blockEnd);
    const decompressed = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    const groups = await new Response(decompressed).json();
    const group = groups.find(row => row[0] === key);
    if (!group) return [];
    const [, , count, start, end, fields] = group;
    const range = await readRange(`${base}${name}`, start, end);
    const columns = fields.map(([offset, data, length, values, dictionary], i) => {
      const [path_in_schema, type, codec, encodings] = descriptor.columns[i];
      return { meta_data: { path_in_schema, type, codec, encodings, data_page_offset: BigInt(data),
        ...(dictionary ? { dictionary_page_offset: BigInt(offset) } : {}),
        total_compressed_size: BigInt(length), num_values: BigInt(values) } };
    });
    const num_rows = BigInt(count);
    return parquetReadObjects({
      file: {
        byteLength: descriptor.byteLength,
        slice(lo, hi) {
          if (lo < start || hi > end) throw new Error("Read outside the requested row group");
          return range.slice(lo - start, hi - start);
        },
      },
      metadata: { version: 2, num_rows, schema: descriptor.schema, row_groups: [{ num_rows, columns }] },
      rowStart: 0,
      rowEnd: count,
    });
  });
}

export async function reader(name, key) {
  const [row] = await lookup(`site/${name}.parquet`, key);
  return row && JSON.parse(row.payload);
}

export function rowLink(name, key, row) {
  const query = new URLSearchParams({ file: name, key });
  if (row !== undefined) query.set("row", row);
  return `${root}evidence/?${query}`;
}


export async function navigationAsset(path) {
  const { base } = await dataset();
  const keys = await cached("navigation-keys", () => json(`${base}site/navigation-keys.json`));
  if (!Object.hasOwn(keys, path)) throw new Error(`Unknown navigation shard ${path}`);
  return reader("navigation-reader", keys[path]);
}
