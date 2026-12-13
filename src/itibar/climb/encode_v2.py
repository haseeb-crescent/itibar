"""Run with taskpolicy -b in the isolated torch environment. No network."""

import hashlib
import os
import sys
from pathlib import Path

MODELS = {
    "BAAI/bge-m3": "5617a9f61b028005a4858fdac845db406aefb181",
    "intfloat/multilingual-e5-large": "3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3",
}
ROOT = Path(os.environ["ITIBAR_OUT_DIR"]) / "climb/v2"


def encode(model, source):
    import numpy as np
    import torch
    from transformers import AutoModel, AutoTokenizer

    torch.set_num_threads(2)
    folder = ROOT / model
    tokenizer = AutoTokenizer.from_pretrained(folder, local_files_only=True)
    encoder = (
        AutoModel.from_pretrained(folder, local_files_only=True, dtype=torch.float16)
        .eval()
        .to("mps")
    )
    data = (ROOT / source).read_bytes()
    target = folder / (
        source + "-" + hashlib.sha256(data + MODELS[model].encode()).hexdigest()[:16]
    )
    lines = data.decode().splitlines()
    index = sorted(range(len(lines)), key=lambda i: len(lines[i]))
    e5 = model.startswith("intfloat")
    prefix = ("passage: " if source == "corpus" else "query: ") if e5 else ""
    progress = target.with_suffix(".offset")
    start = int(progress.read_text()) if progress.exists() else 0
    out = np.lib.format.open_memmap(
        target.with_suffix(".npy"),
        mode="r+" if start else "w+",
        dtype="float16",
        shape=(len(lines), 1024),
    )
    with torch.inference_mode():
        for i in range(start, len(index), 32):
            ids = index[i : i + 32]
            tokens = tokenizer(
                [prefix + lines[j] for j in ids],
                padding=True,
                truncation=True,
                max_length=128,
                return_tensors="pt",
            ).to("mps")
            vec = encoder(**tokens).last_hidden_state
            if e5:
                mask = tokens.attention_mask.unsqueeze(-1)
                pooled = (vec.float() * mask).sum(1) / mask.sum(1)
            else:
                pooled = vec[:, 0].float()
            x = torch.nn.functional.normalize(pooled).cpu().numpy()
            if not np.isfinite(x).all():
                raise ValueError(i)
            out[ids] = x
            if i % 3200 == 0 or i + 32 >= len(lines):
                out.flush()
                progress.write_text(str(i + len(ids)))
                print(model, source, i + len(ids), len(lines), flush=True)


if __name__ == "__main__":
    for name in (sys.argv[2:] or MODELS):
        encode(name, sys.argv[1])
