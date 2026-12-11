"""Extract the existing reader's inputs for use without the upstream database."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import PurePosixPath

import pyarrow as pa
import pyarrow.parquet as pq
from markupsafe import Markup

from itibar.site.repack import index


def pack(value):
    if isinstance(value, Markup):
        return {"_html": str(value)}
    if isinstance(value, dict):
        return {key: pack(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [pack(item) for item in value]
    return value


def unpack(value):
    if isinstance(value, dict):
        if set(value) == {"_html"}:
            return Markup(value["_html"])
        return {key: unpack(item) for key, item in value.items()}
    if isinstance(value, list):
        return [unpack(item) for item in value]
    return value


def payload(value):
    return json.dumps(pack(value), ensure_ascii=False, separators=(",", ":"), allow_nan=False, default=str)


class Presentation:
    def __init__(self, directory):
        self.directory = directory / "site"
        self.directory.mkdir(parents=True, exist_ok=True)
        self.writers = {}
        self.keys = defaultdict(list)
        self.shells = []

    def shell(self, route, title, **context):
        self.shells.append({"route": route, "title": title, "context": payload(context)})

    def evidence(self, name, key, value, key_column="group_id"):
        if value is None:
            return
        if name not in self.writers:
            schema = pa.schema([(key_column, pa.int32()), ("payload", pa.string())])
            self.writers[name] = pq.ParquetWriter(self.directory / (name + ".parquet"), schema,
                                                   compression="snappy", write_statistics=False)
        keys = self.keys[name]
        if keys and key <= keys[-1]:
            raise ValueError(f"{name} keys must be strictly increasing")
        keys.append(key)
        row = {key_column: key, "payload": payload(value)}
        writer = self.writers[name]
        writer.write_table(pa.Table.from_pylist([row], schema=writer.schema))

    def close(self):
        for name, writer in self.writers.items():
            writer.close()

    def finish(self, root):
        self.close()
        for name, keys in self.keys.items():
            index(self.directory / (name + ".parquet"), keys)
        pq.write_table(pa.Table.from_pylist(self.shells), self.directory / "shells.parquet", compression="zstd")
        # Browse and search are materialized navigation, with no report evidence.
        pq.write_table(pa.Table.from_pylist([
            {"path": path.relative_to(root).as_posix(), "content": path.read_bytes()}
            for path in sorted(root.rglob("*")) if path.is_file() and path.relative_to(root)
            not in {PurePosixPath("downloads/index.html"), PurePosixPath(".nojekyll")}
            and (path.relative_to(root).parts[0] != "assets" or path.name in {"books.json", "glossary.json"})
        ]), self.directory / "navigation.parquet", compression="zstd")
