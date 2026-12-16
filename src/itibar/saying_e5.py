"""D258 paired cosine scores, using climb v2's local E5 weights and query pooling."""
import json
import sys
from pathlib import Path

import numpy as np

from itibar.climb.encode_v2 import ROOT, MODELS

MODEL = "intfloat/multilingual-e5-large"


def scores(pairs):
    import torch
    from transformers import AutoModel, AutoTokenizer

    assert MODEL in MODELS
    torch.set_num_threads(2)
    folder = ROOT / MODEL
    tokenizer = AutoTokenizer.from_pretrained(folder, local_files_only=True)
    encoder = AutoModel.from_pretrained(folder, local_files_only=True, dtype=torch.float16).eval().to("mps")
    prefix = tokenizer.encode("query: ", add_special_tokens=False)
    capacity = 512 - len(prefix) - tokenizer.num_special_tokens_to_add()
    # Keep every clause. Sort windows by length within bounded blocks.
    for start in range(0, len(pairs), 1024):
        texts = [s for pair in pairs[start:start + 1024] for s in pair]
        windows = []
        for i, ids in enumerate(tokenizer(texts, add_special_tokens=False, verbose=False)["input_ids"]):
            for j in range(0, len(ids), capacity):
                chunk = ids[j:j + capacity]
                windows.append((len(chunk), i, [tokenizer.cls_token_id, *prefix, *chunk, tokenizer.sep_token_id]))
        windows.sort()
        vectors = np.zeros((len(texts), 1024), dtype=np.float32)
        with torch.inference_mode():
            for j in range(0, len(windows), 16):
                batch = windows[j:j + 16]
                tokens = tokenizer.pad({"input_ids": [w[2] for w in batch]}, padding=True,
                                       return_tensors="pt").to("mps")
                mask = tokens.attention_mask.unsqueeze(-1)
                hidden = encoder(**tokens).last_hidden_state
                pooled = (hidden.float() * mask).sum(1) / mask.sum(1)
                for (size, i, _), v in zip(batch, torch.nn.functional.normalize(pooled).cpu().numpy()):
                    vectors[i] += size * v
        vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
        if not np.isfinite(vectors).all():
            raise ValueError("Invalid E5 output")
        print("E5 pairs", start + len(texts) // 2, "/", len(pairs), flush=True)
        yield from (vectors[::2] * vectors[1::2]).sum(axis=1).clip(-1, 1).tolist()


if __name__ == "__main__":
    source, target = map(Path, sys.argv[1:])
    target.write_text(json.dumps(list(scores(json.loads(source.read_text())))))
