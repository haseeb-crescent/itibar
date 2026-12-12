"""Keyed Parquet publication, with exact Arrow IPC comparisons of stored values."""
from __future__ import annotations

import gzip
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from itibar import paths


def ipc_bytes(table, schema):
    """Canonical IPC buffers for a table with a fixed schema and row order."""
    # Physical buffers behind null values and sliced arrays are unspecified.
    canonical = pa.Table.from_pylist(table.to_pylist(), schema=schema)
    sink = pa.BufferOutputStream()
    with pa.ipc.new_stream(sink, schema) as writer:
        writer.write_table(canonical)
    return sink.getvalue()


def repack(source, target, key):
    """Stable sort, retaining the input row order within a key."""
    original = pq.read_table(source)
    values = original[key]
    # Some older outputs encode nullable identifiers as doubles. Retain the
    # stored schema while checking that every populated key is an exact integer.
    pa.compute.cast(values, pa.int64(), safe=True)
    minimum = pc.min(values).as_py()
    if minimum is not None and minimum < 0:
        raise ValueError(f"{source}: expected a nonnegative key in {key}")
    keys = values.to_numpy(zero_copy_only=False)
    order = pc.sort_indices(original.select([key]), sort_keys=[(key, "ascending")])
    sorted_keys = keys[order.to_numpy()]
    ordered = original.take(order).combine_chunks()
    # Null-key evidence stays in the dataset without a page lookup.
    changes = np.flatnonzero(sorted_keys[1:] != sorted_keys[:-1]) + 1
    if values.null_count:
        valid = len(keys) - values.null_count
        changes = changes[changes < valid]
        if valid:
            changes = np.append(changes, valid)
    boundaries = [0, *changes.tolist(), len(keys)] if len(keys) else [0]
    target.parent.mkdir(parents=True, exist_ok=True)
    indexed = [int(sorted_keys[start]) for start in boundaries[:-1] if start < len(keys) - values.null_count]
    sizes = set(np.diff(boundaries))
    with pq.ParquetWriter(target, original.schema, compression="snappy", write_statistics=False) as writer:
        if len(sizes) == 1:
            writer.write_table(ordered, row_group_size=int(next(iter(sizes))))
        else:
            for start, end in zip(boundaries, boundaries[1:]):
                writer.write_table(ordered.slice(start, end - start), row_group_size=end - start)
    packed = pq.ParquetFile(target)
    groups = packed.metadata.num_row_groups
    if packed.schema_arrow != original.schema or packed.metadata.num_rows != len(original) or groups != len(boundaries) - 1:
        raise ValueError(f"{target}: Parquet schema, row count, or row-group count changed")
    for first in range(0, groups, 64):
        last = min(first + 64, groups)
        after = packed.read_row_groups(list(range(first, last)))
        start = boundaries[first]
        before = ordered.slice(start, boundaries[last] - start)
        if not ipc_bytes(before, original.schema).equals(ipc_bytes(after, original.schema)):
            raise ValueError(f"{target}: Arrow IPC bytes differ near row group {first}")
    return indexed


def index(target, keys):
    sidecar = target.with_suffix(".index")
    descriptor = target.with_suffix(".index.json")
    parquet = pq.ParquetFile(target)
    with tempfile.TemporaryDirectory() as tmp:
        sample = Path(tmp) / "schema.parquet"
        pq.write_table(parquet.schema_arrow.empty_table(), sample, compression="snappy", write_statistics=False)
        metadata = json.loads(subprocess.check_output([
            "node", str(paths.ROOT / "src/itibar/site/index_parquet.mjs"), str(sample)
        ]))
    blocks = []
    row_start = 0
    with sidecar.open("wb") as stream:
        for start in range(0, len(keys), 32):
            group = []
            for ordinal, key in enumerate(keys[start:start + 32], start):
                rows = parquet.metadata.row_group(ordinal)
                chunks = []
                for column in range(rows.num_columns):
                    chunk = rows.column(column)
                    dictionary = chunk.dictionary_page_offset
                    data = chunk.data_page_offset
                    chunks.append([data if dictionary is None else dictionary, data,
                                   chunk.total_compressed_size, chunk.num_values, int(dictionary is not None)])
                start_byte = min(chunk[0] for chunk in chunks)
                end_byte = max(chunk[0] + chunk[2] for chunk in chunks)
                group.append([key, row_start, rows.num_rows, start_byte, end_byte, chunks])
                row_start += rows.num_rows
            begin = stream.tell()
            stream.write(gzip.compress(json.dumps(group, separators=(",", ":")).encode(), compresslevel=2, mtime=0))
            blocks.append([group[0][0], group[-1][0], begin, stream.tell()])
    metadata.update(byteLength=target.stat().st_size, blocks=blocks)
    descriptor.write_text(json.dumps(metadata, separators=(",", ":")), encoding="utf-8")
    return sidecar, descriptor
