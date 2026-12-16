"""Paired, resumable translations through the owner's OpenCode Go CLI login."""
import json
import os
import shutil
import sqlite3
import subprocess
import threading
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from itibar import paths, translate as tr

PRIMARY = "deepseek-v4.1-flash"
SECOND = "muse-ember-1.1-free"
ROUTES = (PRIMARY, SECOND)
PROVIDER = "opencode-go"
WORKERS = {PRIMARY: 12, SECOND: 6}


def cli(*args, cwd=None, prompt=None):
    binary = shutil.which("opencode") or paths.ROOT / "out/cli/node_modules/.bin/opencode"
    env = {k: v for k, v in os.environ.items() if k != "OPENCODE_API_KEY"}
    for flag in ("AUTOUPDATE", "CLAUDE_CODE", "EXTERNAL_SKILLS", "DEFAULT_PLUGINS", "LSP_DOWNLOAD"):
        env["OPENCODE_DISABLE_" + flag] = "1"
    env["OPENCODE_EXPERIMENTAL_OUTPUT_TOKEN_MAX"] = "65536"
    if cwd:
        env["OPENCODE_CONFIG"] = str(cwd.resolve() / "opencode.json")
    # The CLI can exit before a large export has drained through a pipe.
    # An anonymous regular file also keeps the transcript out of logs.
    with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as out:
        call = subprocess.run([binary, *args], cwd=cwd, env=env, input=prompt, text=True,
                              stdout=out, stderr=subprocess.PIPE, timeout=1800)
        out.seek(0)
        call.stdout = out.read()
        return call


def catalog():
    models = cli("models", PROVIDER).stdout.splitlines()
    for model in ROUTES:
        if f"{PROVIDER}/{model}" not in models:
            raise RuntimeError(f"Go login or model unavailable: {model}")
    verbose = cli("models", PROVIDER, "--verbose").stdout
    section = verbose.split(f"{PROVIDER}/{PRIMARY}\n", 1)[1].split("\nopencode-go/")[0]
    if json.loads(section)["name"] != "DeepSeek V4.1 Flash 1214":
        raise RuntimeError("Go release changed")
    return models


def require_free_ember():
    verbose = cli("models", PROVIDER, "--verbose").stdout
    section = verbose.split(f"{PROVIDER}/{SECOND}\n", 1)[1].split("\nopencode-go/")[0]
    cost = json.loads(section)["cost"]
    if cost.get("input") != 0 or cost.get("output") != 0:
        raise RuntimeError("Ember is no longer free")


def configure(directory, model):
    cwd = directory / model
    cwd.mkdir(parents=True, exist_ok=True)
    route = f"{PROVIDER}/{model}"
    config = dict(model=route, small_model=route, share="disabled", autoupdate=False,
                  permission={"*": "deny"}, agent={"translate": dict(mode="primary",
                  description="Translate Arabic into English only", permission={"*": "deny"},
                  tools={"*": False}, prompt="Translate only. Follow the supplied instructions. Return JSON only.")})
    (cwd / "opencode.json").write_text(json.dumps(config))
    return cwd


def payload(kind, batch):
    data = "\n".join(json.dumps(dict(key=k, source_sha=tr.sha(s), source=s, context=c),
                                ensure_ascii=False) for k, (s, c) in batch)
    return tr.prompt(kind) + "\n\n" + data


def verify(export, model):
    calls = [m for m in export["messages"] if m["info"]["role"] == "assistant"]
    for msg in calls:
        info = msg["info"]
        served = info.get("modelID")
        if served != model or info.get("providerID") != PROVIDER:
            raise RuntimeError(f"Go model mismatch: requested {PROVIDER}/{model}, served {info.get('providerID')}/{served}")
        if info.get("agent") != "translate" or any(p["type"] == "tool" for p in msg["parts"]):
            raise RuntimeError("Unexpected agent or tool use")
    return calls


def parse(export, model, batch):
    calls = verify(export, model)
    # A provider retry can leave an unfinished, reasoning-only message.
    # Verify every attempt above. Only a complete answer can supply rows.
    if not calls or calls[-1]["info"].get("finish", "stop") != "stop":
        raise ValueError("No completed assistant turn")
    content = "".join(p["text"] for p in calls[-1]["parts"] if p["type"] == "text")
    rows = json.loads(content.strip().removeprefix("```json").removesuffix("```"))["items"]
    if len(rows) != len(batch):
        raise ValueError("Incomplete translation chunk")
    for item, (key, (source, _)) in zip(rows, batch, strict=True):
        if (item["key"] != key or item["source_sha"] != tr.sha(source)
                or not isinstance(item["en"], str) or not item["en"].strip()):
            raise ValueError(f"Invalid translation for {key}")
    return calls[-1]["info"]["modelID"], rows


def request(model, kind, batch, stop, cwd):
    delay = 90
    while not stop.is_set():
        call = cli("run", "--pure", "--format", "json", "--agent", "translate", "-m",
                   f"{PROVIDER}/{model}", "--variant", "low", "--title", "Itibar translation",
                   cwd=cwd, prompt=payload(kind, batch))
        events = [json.loads(line) for line in call.stdout.splitlines() if line.strip()]
        sessions = {e["sessionID"] for e in events if e.get("sessionID")}
        errors = [e for e in events if e["type"] == "error"]
        exports = []
        for session in sessions:
            export = json.loads(cli("export", session, cwd=cwd).stdout)
            verify(export, model)
            exports.append(export)
        if errors or call.returncode or not sessions:
            detail = (json.dumps(errors) + call.stderr).lower()
            if any(t in detail for t in ("opt-in", "opt in", "payment", "billing", "consent", "purchase", "402 ")):
                raise RuntimeError(f"{model}: opt-in or payment requested")
            if any(t in detail for t in ("429", "rate limit", "rate_limit", "overloaded", "timeout",
                                         "timed out", "bad gateway", "service unavailable", "connection reset")):
                print(model, "rate limited, waiting", delay, flush=True)
                stop.wait(delay)
                delay = min(1800, 2 * delay)
                continue
            raise RuntimeError(f"{model}: OpenCode failed, status {call.returncode}, sessions {sessions}")
        if len(sessions) != 1:
            raise RuntimeError("Unexpected extra OpenCode sessions")
        session, = sessions
        for message in exports[0]["messages"]:
            info = message["info"]
            if info["role"] == "assistant":
                tokens = info.get("tokens", {})
                print(model, session, kind, len(batch), "input", tokens.get("input"), "output", tokens.get("output"),
                      "reasoning", tokens.get("reasoning"), "catalog_cost", info.get("cost"), flush=True)
        return parse(exports[0], model, batch)


def connect(directory):
    directory.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(directory / "readings.db", timeout=60)
    db.execute("""CREATE TABLE IF NOT EXISTS readings (
        model TEXT, kind TEXT, digest TEXT, prompt TEXT, en TEXT, created TEXT,
        PRIMARY KEY(model,kind,digest,prompt))""")
    return db


def save(db, model, kind, prompt, rows):
    with db:
        db.executemany("INSERT INTO readings VALUES (?,?,?,?,?,?)",
                       [(model, kind, r["source_sha"], prompt, r["en"].strip(),
                         date.today().isoformat()) for r in rows])


def recover(directory, session, model, kind):
    """Recover a completed CLI turn after interruption before the database commit."""
    export = json.loads(cli("export", session).stdout)
    calls = verify(export, model)
    if not calls or not calls[-1]["info"].get("finish"):
        return False
    users = [m for m in export["messages"] if m["info"]["role"] == "user"]
    user, = users
    text = "".join(p["text"] for p in user["parts"] if p["type"] == "text")
    lines = text.removeprefix(tr.prompt(kind) + "\n\n").splitlines()
    items = [json.loads(line) for line in lines]
    batch = [(r["key"], (r["source"], r["context"])) for r in items]
    if text != payload(kind, batch) or any(k != tr.sha(s) for k, (s, _) in batch):
        raise ValueError("Cannot recover a different translation prompt")
    served, rows = parse(export, model, batch)
    db = connect(directory)
    try:
        save(db, served, kind, tr.prompt_sha(kind), rows)
    finally:
        db.close()
    return True


def batches(jobs, kind):
    # Bound the input for unusually long narrations even in larger CLI batches.
    size = 50 if kind == "opening" else 20
    batch, chars = [], 0
    for job in jobs:
        length = len(job[1][0])
        if batch and (len(batch) >= size or chars + length > 12000):
            yield batch
            batch, chars = [], 0
        batch.append(job)
        chars += length
    if batch:
        yield batch


def collect(todo, directory):
    from queue import Empty, Queue
    catalog()
    stop = threading.Event()
    db = connect(directory)
    queues = {}
    folders = {}
    for model in ROUTES:
        folders[model] = configure(directory, model)
        jobs = queues[model] = Queue()
        schedule = []
        for kind, work in todo.items():
            prompt = tr.prompt_sha(kind)
            done = {r[0] for r in db.execute("SELECT digest FROM readings WHERE model=? AND kind=? AND prompt=?",
                                            (model, kind, prompt))}
            pending = [(k, v) for k, v in work.items() if k not in done]
            print(model, kind, len(pending), "pending", flush=True)
            chunks = [(kind, prompt, batch) for batch in batches(pending, kind)]
            # Exercise both prompt kinds early, before committing the whole
            # queue to one kind. No change to the per-source decisions.
            schedule[:0] = chunks[:3]
            schedule.extend(chunks[3:])
        for job in schedule:
            jobs.put(job)
    db.close()

    def worker(model, slot):
        db = connect(directory)
        try:
            while not stop.is_set() and not (directory / "pause").exists():
                if queues[model].empty():
                    return
                settings = directory / "workers.json"
                limits = json.loads(settings.read_text()) if settings.exists() else WORKERS
                if slot >= limits.get(model, WORKERS[model]):
                    stop.wait(5)
                    continue
                try:
                    kind, prompt, batch = queues[model].get_nowait()
                except Empty:
                    return
                if tr.prompt_sha(kind) != prompt:
                    raise RuntimeError("Translation prompt changed during collection")
                try:
                    result = request(model, kind, batch, stop, folders[model])
                except (ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
                    if len(batch) == 1:
                        raise
                    # Retry malformed output as smaller chunks, never accept
                    # translations linked to a different Arabic source.
                    mid = len(batch) // 2
                    for part in (batch[:mid], batch[mid:]):
                        queues[model].put((kind, prompt, part))
                    continue
                if result is None:
                    return
                served, rows = result
                save(db, served, kind, prompt, rows)
        except BaseException as exc:
            print(model, "worker stopped:", str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__, flush=True)
            stop.set()
            raise
        finally:
            db.close()

    # Sleeping slots make it possible to tune the pool without abandoning
    # any in-flight sessions. Apply settings between calls only.
    with ThreadPoolExecutor(max_workers=80) as executor:
        futures = [executor.submit(worker, model, i) for i in range(40) for model in ROUTES]
        for future in futures:
            future.result()
    if any(not q.empty() for q in queues.values()):
        raise RuntimeError("Translation run paused")
