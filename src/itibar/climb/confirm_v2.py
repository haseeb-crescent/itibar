"""Separate confirmation packet generation from scoring. Refuse a second score."""

from pathlib import Path
import json
import sys
import subprocess
from itibar.climb.bakeoff import SAVE, OUT, digest
from itibar.climb.blind import read, write
from itibar.climb.carriers_v2 import carriers
from itibar.climb.pack_v2 import cases, export, Index
from itibar.climb.read_v2 import committed
from itibar.climb.results_v2 import a_results, b_results, save
from itibar.climb.search_v2 import targets
from itibar.climb import study_a, study_b


def frozen():
    for k, v in json.loads(committed(SAVE / "freeze.json")).items():
        if k.endswith("/read_v2.py"):
            # D244 permits only the stderr transport fix, pinned independently.
            if digest(Path(k).read_text()) != "636e3a0c52a0616e7011b1562c30f1999ababe99f3882a8bdb60c61e780b6a2e":
                raise ValueError(k)
            continue
        if digest(Path(k).read_text()) != v:
            raise ValueError(k)


def prepare():
    frozen()
    committed(SAVE / "a-dev-analysis.json")
    if (SAVE / "a-held-manifest.jsonl").exists():
        raise FileExistsError("packets already committed or awaiting commit")
    targets("held")
    setting = json.loads(committed(SAVE / "retrieval.json"))[0]
    subprocess.run(
        [
            "nice",
            "-n",
            "19",
            str(OUT / "embed/bin/python"),
            "src/itibar/climb/encode_v2.py",
            "held",
            setting["model"],
        ],
        check=True,
    )
    export("a-held", cases(Index(), setting["model"], setting["floor"], "held"))


def score(task):
    frozen()
    assert task in ("a-held", "b-sealed")
    from itibar.climb.read_v2 import jobs

    for n, _ in enumerate(jobs(task)):
        for family in ("claude", "openai"):
            path = SAVE / f"{task}-{family}-{n:04}.jsonl"
            assert path.read_text() == committed(path)
    (OUT / f"{task}.score").touch(exist_ok=False)
    if task == "a-held":
        write(SAVE / "carriers-held.jsonl", list(carriers("held_out")))
        save(task, a_results(task))
        study_a.analyse("held")
    else:
        save(task, b_results(task, "sealed"))
        study_b.analyse(task)


if __name__ == "__main__":
    if sys.argv[1] == "prepare":
        prepare()
    else:
        score(sys.argv[1])
