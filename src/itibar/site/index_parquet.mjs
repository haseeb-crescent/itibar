// Convert a schema-only Parquet file to the reader's metadata representation.
// Python writes the row-group byte ranges from the actual file with PyArrow.
import { readFile } from "node:fs/promises";
import { parquetMetadata } from "../../../site/assets/vendor/hyparquet.mjs";

const meta = parquetMetadata(await readFile(process.argv[2]));
const columns = meta.row_groups[0]?.columns.map(({ meta_data: column }) =>
  [column.path_in_schema, column.type, column.codec, column.encodings]);
process.stdout.write(JSON.stringify({ schema: meta.schema, columns }));
