"""Replay the development repair from frozen answers. No reader or historical calls."""

import json

from itibar.climb import packets, receipts, regate, repair, retrieval, sources
from itibar.climb.blind import DEST, ROOT, read, write


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    c = packets.connection()
    packets.audit(c)
    packets.chapters(c)
    repair.align(c)
    repair.speakers(c)
    repair.profile(c)
    c.close()
    sources.main()
    sources.pilots()
    sources.main(True)
    for stem in ("", "_keys"):
        write(ROOT / f"gold{stem}.jsonl", read(ROOT / f"expanded{stem}.jsonl"))
    for name in ("gold", "audit", "chapters", "ruling"):
        result = getattr(receipts, name)()
        assert result == json.loads((DEST / f"{name}_agreement.json").read_text()), name
    retrieval.prepare()
    retrieval.tree()
    retrieval.assign()
    retrieval.measure()
    frozen = read(DEST / "sample.jsonl")
    retrieval.sample()
    assert frozen == read(DEST / "sample.jsonl")
    receipts.calibrate()
    regate.main()
    regate.loss_grid()


if __name__ == "__main__":
    main()
