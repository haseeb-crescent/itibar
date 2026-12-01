"""When each chain was first written down, and where it stops being oral (docs/prompts/network.md §1-2).

A book's year is its compiler's death year: the latest moment a chain it records can have come into being, never a
date of origin. `catalogue()` dates every book (config/books.yaml, else `books.author_death_year`, else the
compiler's `rawis` record; a book nobody can date is undated, with the reason, and left out) and identifies its
compiler among the narrators; `out/books.parquet` is the result.

`Timeline.first_written(chain)` is the year a chain enters the written record: its book's year, or, for an addition
(a pos-0 narrator who died well after the book's year), that narrator's death year.

`Timeline.passage(chain, group_books)` finds the point from which a chain transmits a book: the uppermost narrator
on it who compiled an earlier corpus book holding the report. Above him the chain is oral; from him down it is his
book being handed on. `oral_chain()` is the chain cut there, ending in his book."""

from __future__ import annotations

from dataclasses import dataclass, field, replace

import pandas as pd

from itibar import config, data, load, paths
from itibar.load import Chain, Corpus

PASSAGE_RULES = ("report", "same_link", "compiler", "none")
DATINGS = ("cited", "source", "recension")


def cfg() -> dict:
    return config.load("structure")["network"]


def cited() -> dict[str, dict]:
    """config/books.yaml, each section keyed by book id."""
    d = config.load("books")
    return {sec: {int(b): e for e in (d.get(sec) or []) for b in e["books"]}
            for sec in ("cited", "compilers", "recensions", "quoting")}


def catalogue(con=None, dating: str | None = None) -> pd.DataFrame:
    """One row per book: its compiler, the year, how it was dated, and its size."""
    con = con or data.views()
    dating = dating or cfg()["dating"]
    if dating not in DATINGS:
        raise ValueError(f"network.dating: {dating!r} is not one of {DATINGS}")
    tol = int(cfg()["compiler_year_tolerance"])
    min_share = float(config.load("structure")["bundle"]["compiler_min_share"])
    c = cited()
    b = con.sql("""
        WITH ch AS (SELECT h.book_id, count(*) AS chains, count(DISTINCT h.group_id) AS reports
                    FROM hadiths h JOIN sanads s ON s.hadith_id = h.id WHERE h.group_id IS NOT NULL GROUP BY 1)
        SELECT b.id AS book_id, b.name, b.author_no, b.author_name, b.author_death_year AS recorded_year,
               b.tasnif_no, b.tasnif AS genre, coalesce(ch.reports, 0) AS reports, coalesce(ch.chains, 0) AS chains,
               bc.top_pos0_rawi, bc.top_pos0_share, bc.compiler_rawi_id, bc.transmitter_rawi_id
        FROM books b JOIN book_compilers bc ON bc.book_id = b.id LEFT JOIN ch ON ch.book_id = b.id
        ORDER BY b.id""").df()
    death = {int(i): int(d) for i, d in con.sql(
        "SELECT id, death_year FROM rawis WHERE death_year IS NOT NULL").fetchall()}
    rows = []
    for r in b.itertuples(index=False):
        bid = int(r.book_id)
        rec = None if pd.isna(r.recorded_year) else int(r.recorded_year)
        own = int(r.top_pos0_rawi) if not pd.isna(r.top_pos0_rawi) and r.top_pos0_share >= min_share else None
        author = None if pd.isna(r.compiler_rawi_id) else int(r.compiler_rawi_id)
        cand = own if own is not None else author
        year, basis, kind, quotes, note, compiler = rec, "author_death_year", None, [], None, r.author_name
        e = c["cited"].get(bid) if dating != "source" else None
        if e is not None:
            year, kind, quotes, note = e["year"], e["kind"], list(e["quotes"]), e.get("note")
            basis = "undated" if e["kind"] == "undated" else e.get("basis", "cited")
            compiler = e.get("compiler", r.author_name)
        elif year is None and cand is not None and cand in death:
            year, basis = death[cand], "rawis"
        elif year is None:
            basis, note = "undated", "no year for the book, its author or its compiler"
        if dating == "recension" and bid in c["recensions"] and year is not None:
            rc = c["recensions"][bid]
            year = int(rc["year"]) if "year" in rc else max(year, death.get(int(rc["rawi"]), year))
            basis, note = "recension", rc["note"]
        # who, among the narrators, is the compiler (for recognising a later chain through him)
        if e is not None and "compiler_rawi" in e:
            rawi, how = e["compiler_rawi"], ("cited" if e["compiler_rawi"] is not None else None)
        elif bid in c["compilers"]:
            rawi, how = int(c["compilers"][bid]["rawi"]), "named"
        elif year is not None and cand is not None and cand in death and abs(death[cand] - year) <= tol:
            rawi, how = cand, "year_match"
        else:
            rawi, how = None, None
        rows.append({
            "book_id": bid, "name": r.name, "author_no": int(r.author_no), "author_name": r.author_name,
            "compiler": compiler, "year": year, "dated_by": basis, "correction": kind,
            "undated_reason": note if basis == "undated" else None, "recorded_year": rec,
            "compiler_rawi": rawi, "compiler_identified_by": how,
            "compiler_rawis_year": death.get(rawi) if rawi is not None else (death.get(cand) if cand else None),
            "genre": r.genre, "tasnif_no": int(r.tasnif_no), "reports": int(r.reports), "chains": int(r.chains),
            "quoting": (c["quoting"].get(bid) or {}).get("kind"), "quotes": quotes, "note": note,
            "transmitter_rawi": None if pd.isna(r.transmitter_rawi_id) else int(r.transmitter_rawi_id),
        })
    df = pd.DataFrame(rows)
    for col in ("year", "recorded_year", "compiler_rawi", "compiler_rawis_year", "transmitter_rawi"):
        df[col] = df[col].astype("Int64")
    return df


@dataclass(frozen=True)
class Passage:
    """The point from which a chain transmits a book: `pos` (0 = nearest the chain's own book), the compiler there,
    his earliest book holding the report, and whether that book has the report from the same teacher."""
    pos: int
    rawi: int
    book_id: int
    same_link: bool
    has_report: bool


@dataclass
class Timeline:
    year: dict[int, int]                       # book id -> year (dated books only)
    undated: dict[int, str]                    # book id -> reason
    author: dict[int, int]                     # book id -> author_no
    compiler: dict[int, int]                   # book id -> compiler's rawi id, where identified
    books_of: dict[int, list[int]]             # compiler rawi id -> his dated books
    transmitter: dict[int, int]                # book id -> PR 5 book transmitter
    death: dict[int, int] = field(default_factory=dict)
    quoting: frozenset[int] = frozenset()
    gap: int = 5

    @staticmethod
    def build(corpus: Corpus, con=None, dating: str | None = None, cat: pd.DataFrame | None = None) -> Timeline:
        cat = catalogue(con, dating) if cat is None else cat
        year = {int(r.book_id): int(r.year) for r in cat.itertuples() if not pd.isna(r.year)}
        comp = {int(r.book_id): int(r.compiler_rawi) for r in cat.itertuples() if not pd.isna(r.compiler_rawi)}
        books_of: dict[int, list[int]] = {}
        for bid, rid in sorted(comp.items()):
            if bid in year:
                books_of.setdefault(rid, []).append(bid)
        nar = corpus.narrators
        return Timeline(
            year=year,
            undated={int(r.book_id): (r.undated_reason or "undated") for r in cat.itertuples() if pd.isna(r.year)},
            author={int(r.book_id): int(r.author_no) for r in cat.itertuples()},
            compiler=comp, books_of=books_of,
            transmitter={int(r.book_id): int(r.transmitter_rawi) for r in cat.itertuples()
                         if not pd.isna(r.transmitter_rawi)},
            death={int(i): int(d) for i, d in enumerate(nar.death) if d >= 0},
            quoting=frozenset(int(r.book_id) for r in cat.itertuples() if isinstance(r.quoting, str)),   # NaN is truthy
            gap=int(cfg()["addition_min_gap"]),
        )

    def first_written(self, ch: Chain) -> tuple[int | None, str]:
        """(year, basis): `book`, `addition`, or (None, the undated reason)."""
        y = self.year.get(ch.book_id)
        if y is None:
            return None, self.undated.get(ch.book_id, "undated")
        r0 = ch.rawis[0]
        d0 = self.death.get(r0)
        if d0 is not None and d0 > y + self.gap and r0 != self.compiler.get(ch.book_id) \
                and r0 != self.transmitter.get(ch.book_id):
            return d0, "addition"
        return y, "book"

    def passage(self, ch: Chain, links: dict[int, set[int]], rule: str = "report",
                written: int | None = None) -> Passage | None:
        """The uppermost compiler on the chain whose earlier corpus book it is transmitting, under `rule`.
        `links`: book id -> the teachers its own chains of this report have its compiler hear it from; the
        books that hold the report are its keys. A book dated no earlier than the chain cannot be its source,
        and a compiler in his own book is its recorder, not a passage."""
        if rule == "none":
            return None
        written = self.first_written(ch)[0] if written is None else written
        if written is None:
            return None
        own = self.author.get(ch.book_id)
        n = len(ch.rawis)
        for p in range(n - 1, -1, -1):
            rid = ch.rawis[p]
            mine = [b for b in self.books_of.get(rid, ()) if self.year[b] < written and self.author[b] != own
                    and b != ch.book_id]
            if not mine or (p == 0 and rid == self.compiler.get(ch.book_id)):
                continue
            holding = [b for b in mine if b in links]
            teacher = ch.rawis[p + 1] if p + 1 < n else None
            same = [b for b in holding if teacher in links[b]]
            pick = {"report": holding, "same_link": same, "compiler": holding or mine}[rule]
            if pick:
                best = min(same or pick, key=lambda b: (self.year[b], b))
                return Passage(p, rid, best, bool(same), bool(holding))
        return None


def report_links(chains: list[Chain], tl: Timeline) -> dict[int, set[int]]:
    """book id -> the teachers its compiler has the report from in the book's own chains. A book whose compiler is
    not among the narrators of its chain (a quoting book) holds the report with no teacher."""
    out: dict[int, set[int]] = {}
    for ch in chains:
        s = out.setdefault(ch.book_id, set())
        c = tl.compiler.get(ch.book_id)
        if c is not None and c in ch.rawis:
            p = ch.rawis.index(c)
            if p + 1 < len(ch.rawis):
                s.add(ch.rawis[p + 1])
    return out


def oral_chain(ch: Chain, pas: Passage | None) -> Chain:
    """The chain above its book point, ending in the compiler's own book; the whole chain when it has none.
    Transmission words are kept for the links that remain."""
    if pas is None:
        return ch
    return replace(ch, rawis=ch.rawis[pas.pos:], book_id=pas.book_id,
                   words={p - pas.pos: w for p, w in ch.words.items() if p > pas.pos})


def oral_corpus(corpus: Corpus, tl: Timeline) -> Corpus:
    """The corpus with each book's compiler as the catalogue identifies him, so a chain cut at a compiler gives
    him the compiler role in his own book. Used for cut chains only; the full bundles keep structure's roles."""
    books = replace(corpus.books, compiler_rawi={**corpus.books.compiler_rawi, **tl.compiler})
    return replace(corpus, books=books)


def write(con=None) -> pd.DataFrame:
    df = catalogue(con)
    paths.OUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_parquet(paths.OUT_DIR / "books.parquet", index=False)
    return df


def main() -> None:
    con = data.views()
    df = write(con)
    print(df["dated_by"].value_counts().to_string())
    print(df["compiler_identified_by"].fillna("not identified").value_counts().to_string())
    load.corpus(con)


if __name__ == "__main__":
    main()
