"""Resumable paired Go calls. No response bodies or authorization headers in logs."""
import json
import os
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from email.utils import parsedate_to_datetime
from time import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

from itibar import translate as tr

PRIMARY = "deepseek-v4.1-flash"
SECOND = "muse-ember-1.1-free"
BASE = "https://opencode.ai/inference/go/openai/v1"
ROUTES = {PRIMARY: ("deepseek/deepseek-v4.1-flash-1214", "chat-completions"),
          SECOND: ("meta/muse-ember-1.1", "responses")}


def catalog():
    with urlopen(Request("https://opencode.ai/zen/go/v1/models", headers={"User-Agent": "itibar/1.0"}), timeout=60) as response:
        models = {row["id"]: row for row in json.load(response)["data"]}
    for model, (release, route) in ROUTES.items():
        row = models.get(model, {})
        if row.get("canonical_id") != release or row.get("api", {}).get(route, {}).get("base_url") != BASE:
            raise RuntimeError(f"Go release or route changed for {model}")
    return list(models)


def payload(model, kind, batch):
    data = "\n".join(json.dumps(dict(key=k, source_sha=tr.sha(s), source=s, context=c),
                                ensure_ascii=False) for k, (s, c) in batch)
    if model == PRIMARY:
        return "/chat/completions", dict(model=model, reasoning_effort="low", messages=[
            dict(role="system", content=tr.prompt(kind)), dict(role="user", content=data)])
    return "/responses", dict(model=model, reasoning={"effort": "low"}, instructions=tr.prompt(kind), input=data)


def parse(response, model, batch):
    served = response.get("model")
    if served != model:
        raise RuntimeError(f"Go model mismatch: requested {model}, served {served!r}")
    if model == PRIMARY:
        content = response["choices"][0]["message"]["content"]
    else:
        content = "".join(part["text"] for row in response["output"] if row["type"] == "message"
                          for part in row["content"] if part["type"] == "output_text")
    rows = json.loads(content.strip().removeprefix("```json").removesuffix("```"))["items"]
    if len(rows) != len(batch):
        raise ValueError("Incomplete translation chunk")
    for item, (key, (source, _)) in zip(rows, batch, strict=True):
        if (item["key"] != key or item["source_sha"] != tr.sha(source)
                or not isinstance(item["en"], str) or not item["en"].strip()):
            raise ValueError(f"Invalid translation for {key}")
    return served, rows


class NoRedirect(HTTPRedirectHandler):
    """Never forward the Go authorization header to a redirect target."""

    def redirect_request(self, *args):
        return None


def request(model, kind, batch, stop):
    endpoint, body = payload(model, kind, batch)
    req = Request(BASE + endpoint, data=json.dumps(body).encode(), headers={
        "User-Agent": "itibar/1.0", "Content-Type": "application/json", "Authorization": "Bearer " + os.environ["OPENCODE_API_KEY"]})
    opener = build_opener(NoRedirect)
    delay = 60
    while not stop.is_set():
        try:
            with opener.open(req, timeout=600) as reply:
                response = json.load(reply)
            if "error" in response and response["error"]:
                raise RuntimeError(f"{model}: Go returned an error, check access or payment requirements")
            return parse(response, model, batch)
        except HTTPError as exc:
            error = exc.read().lower()
            if exc.code == 402 or any(term in error for term in
                    (b"opt-in", b"opt in", b"opt_in", b"payment", b"consent", b"purchase", b"add credits")):
                raise RuntimeError(f"{model}: payment or opt-in requested") from None
            if exc.code not in (429, 500, 502, 503, 504):
                raise RuntimeError(f"{model}: HTTP {exc.code}") from None
            retry = exc.headers.get("Retry-After", "0")
            seconds = int(retry) if retry.isdigit() else parsedate_to_datetime(retry).timestamp() - time()
            delay = max(seconds, delay)
        except (URLError, TimeoutError):
            pass
        print(f"{model}: waiting {delay:.0f}s", flush=True)
        stop.wait(delay)
        delay = min(delay * 2, 900)


def connect(directory):
    directory.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(directory / "readings.db", timeout=60)
    db.execute("""CREATE TABLE IF NOT EXISTS readings (
        model TEXT, kind TEXT, digest TEXT, prompt TEXT, en TEXT, created TEXT,
        PRIMARY KEY(model,kind,digest,prompt))""")
    return db


def collect(todo, directory):
    catalog()
    if not os.environ.get("OPENCODE_API_KEY"):
        raise RuntimeError("OPENCODE_API_KEY is missing")
    stop = threading.Event()
    connect(directory).close()

    def worker(model):
        db = connect(directory)
        try:
            for kind, work in todo.items():
                prompt = tr.prompt_sha(kind)
                done = {r[0] for r in db.execute("SELECT digest FROM readings WHERE model=? AND kind=? AND prompt=?",
                                                (model, kind, prompt))}
                jobs = [(k, v) for k, v in work.items() if k not in done]
                size = tr.CHUNK[kind]
                for i in range(0, len(jobs), size):
                    result = request(model, kind, jobs[i:i + size], stop)
                    if result is None:
                        return
                    served, rows = result
                    with db:
                        db.executemany("INSERT INTO readings VALUES (?,?,?,?,?,?)",
                                       [(served, kind, r["source_sha"], prompt, r["en"].strip(),
                                         date.today().isoformat()) for r in rows])
                    if i % (100 * size) == 0:
                        print(model, kind, i + len(rows), "/", len(jobs), flush=True)
        except BaseException:
            stop.set()
            raise
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(worker, model) for model in ROUTES]
        for future in futures:
            future.result()
