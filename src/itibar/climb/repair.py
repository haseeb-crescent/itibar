"""Align offsets within a record and identify explicit respondents without filling gaps."""

import re
from collections import Counter, defaultdict

import pyarrow as pa
import pyarrow.parquet as pq

from itibar.climb.blind import ROOT
from itibar.climb.packets import connection
from itibar.climb.sources import norm


def align(c):
    c.execute("""create or replace temp table alignment as
 with spans as (select t.version_id,e.version_id extra_id,t.hadith_id,
 least(t.seg_end,e.seg_end)-greatest(t.seg_start,e.seg_start) overlap_n,
 e.copy_of,if(len(e.attrib_chains)>0,e.attrib_chains,e.chains) sids
 from texts t join versions_extra e using(hadith_id) join records r on r.id=t.hadith_id
 where r.code in (6,7) and least(t.seg_end,e.seg_end)>greatest(t.seg_start,e.seg_start))
 select * from spans qualify rank() over(partition by version_id order by overlap_n desc)=1
 and count(*) over(partition by version_id,overlap_n)=1""")
    c.sql("from alignment order by version_id").write_parquet(
        str(ROOT / "alignment.parquet")
    )


FRAME = re.compile(
    r"(?:^| )(?:(?:ف?قال )?ف?قلت ل|ف?سالت |ف?سئل |ف?سيل )(.{2,60}?)(?: (?:عن|قال|فقال|ارايت|ما|هل|في|ان|اي|كيف|اين|اذا|الا|كم|الرجل|اتري|من)\b)"
)


def canonical(s):
    s = norm(s)
    return (
        re.sub(r"\b(?:ابا|ابي)\b", "ابو", s).replace("ابن ", "بن ").removesuffix("ا")
        if s
        else ""
    )


def answer(text, last, context):
    match = FRAME.search(norm(text))
    if not match:
        return None
    name = canonical(match[1])
    if not name or len(name.split()) > 6:
        return None
    options = context.get((last, name), Counter())
    person, n = options.most_common(1)[0] if options else (None, 0)
    # Only inherit a respondent ID from repeated unanimous high-confidence adjacency.
    return name, person if n >= 5 and n == sum(options.values()) else None


def speakers(c, family_frame=False):
    context = defaultdict(Counter)
    for (
        a,
        b,
        t,
        n,
    ) in c.sql("""with x as (select unnest(links) l, sanad_id from chains_extra), z as
 (select lag(l) over(partition by sanad_id order by l.pos) prev,l from x)
 select prev.rawi_id,l.rawi_id,l.text,count(*) from z where prev.confidence='high' and l.confidence='high' group by all""").fetchall():
        context[a, canonical(t)][b] += n
    print("Ata context", context[5223, "عطاء"])
    data = []
    scope = "id in (select h from split)" if family_frame else "dev(id)"
    for i, sp, t in c.sql(
        f"select id,speaker,nass from records join h using(id) where code in (6,7) and {scope} order by id"
    ).fetchall():
        result = answer(t, sp, context)
        if result:
            name, new = result
            data.append({"id": i, "previous": sp, "respondent": name, "corrected": new})
    pq.write_table(
        pa.Table.from_pylist(data),
        ROOT / ("family_dialogues.parquet" if family_frame else "dialogues.parquet"),
    )
    print(len(data), sum(x["corrected"] is not None for x in data))


if __name__ == "__main__":
    c = connection()
    align(c)
    speakers(c)


def profile(c):
    """Descriptive surface references in answers. Do not resolve bare names into IDs."""
    from itibar.climb.blind import DEST, write

    patterns = {
        "companions": r"بن عباس|بن عمر|بن مسعود|ابو هريرة|ابي هريرة|عائشة|عمر بن الخطاب|ابو بكر|عثمان بن عفان|علي بن ابي طالب|جابر بن عبد الله|اصحاب رسول الله",
        "quran": r"القران|قال الله|قول الله|كتاب الله|هذه الاية|قوله تعالي",
        "prophet": r"رسول الله|النبي|صلي الله عليه وسلم",
        "anonymous": r"بلغني|بلغنا|يقال|كانوا يقولون|كان يقال|سمعت الناس|حدثني رجل",
        "contemporaries": r"مجاهد|طاوس|عكرمة|سعيد بن جبير|ابن شهاب|عمرو بن دينار",
    }
    data = []
    for (
        i,
        text,
        corrected,
    ) in c.sql(f"""select id,nass,corrected from records join h using(id) join '{ROOT}/dialogues.parquet' using(id)
 where records.book_id=61 and teacher=5223 and previous=5223 and respondent='عطاء'
 and not exists(select 1 from texts where hadith_id=id and copy_of is not null)
 and not exists(select 1 from versions_extra where hadith_id=id and copy_of is not null) order by id""").fetchall():
        s = norm(text)
        rest = s[FRAME.search(s).end(1) :]
        response = re.search(r"\bف?قال\b(.*)", rest)
        if response:
            data.append(
                dict(
                    id=i,
                    settled=corrected == 5625,
                    **{k: bool(re.search(v, response[1])) for k, v in patterns.items()},
                )
            )
    write(DEST / "ata.jsonl", data)
    print(len(data), {k: sum(r[k] for r in data) for k in ["settled", *patterns]})
