"""The text layer (3a): normalisation, attribution, references, coverage and shared readings on hand-made inputs,
and the outputs' invariants when `make text` (or `make ci`) has run. The gold set is tests/test_text_gold.py and
the bench round trip tests/test_bench.py."""
import pytest

from itibar import paths
from itibar.text import align as A
from itibar.text import normalize as N
from itibar.text import versions as V

# ---------------------------------------------------------------- normalisation (D124)


def cmp(text: str) -> list[str]:
    return N.cmp_tokens(N.tokens(text))


@pytest.mark.parametrize("variant", [
    "قال رسول الله ﷺ: إنما الاعمال بالنيات",
    "قَالَ رَسُولُ اللَّهِ صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ : إِنَّمَا الأَعْمَالُ بِالنِّيَّاتِ",
    "قـال رسـول الله (صلى الله عليه وآله وسلم) إنّما الأعمال بالنّيّات .",
    "قال رسول الله صلى الله عليهوسلم إنما الأعمال بالنيات",
    "قال رسول الله صلى الله عليه و سلم إنما الأعمال بالنيات",
    "قال رسول الله صَلَّى اللَّهُعَلَيْهِ وَسَلَّمَ إنما الأعمال بالنيات",
])
def test_marks_blessings_and_letters_never_differ(variant):
    assert cmp(variant) == ["قال", "رسول", "الله", "انما", "الاعمال", "بالنيات"]


def test_letter_variants_unify():
    assert cmp("أَإِآا ة ى") == cmp("اااا ه ي")
    assert cmp("سُئِلَ مَسْؤُول") == ["سءل", "مسءول"]


def test_companion_blessing_and_salam_after_names_only():
    assert cmp("عن أبي هريرة رضي الله عنه قال") == ["عن", "ابي", "هريره", "قال"]
    assert cmp("قال موسى عليه السلام") == ["قال", "موسي"]
    assert cmp("فرد عليه السلام") == ["فرد", "عليه", "السلام"]       # content, not a formula


def test_skeleton_keeps_medial_hamza():
    assert N.skeleton("خلائق") != N.skeleton("خلق")
    assert N.skeleton("شيء") == N.skeleton("شي")


# ---------------------------------------------------------------- attribution (D132)

CTX = {"gaps": set(), "companion": {}, "is_comp": lambda r: r >= 900}


def rec(nass: str, names: list[tuple[str, int]], chains, rid: int = 1, book: int = 1, ms=None, me=None) -> V.Rec:
    ments, pos = [], 0
    for name, r in names:
        i = nass.index(name, pos)
        ments.append((r, i, i + len(name)))
        pos = i + len(name)
    return V.Rec(id=rid, book_id=book, no_inbook=rid, group_id=1, type_no=1, nass=nass, ms=ms, me=me,
                 mentions=ments, chains=chains, ayas=[])


# Muslim's pattern: the same teacher heads both chains; the text after «قالا»
TAHWIL = ("حدثنا أبو بكر بن أبي شيبة ، حدثنا وكيع ح وحدثنا أبو بكر بن أبي شيبة ، {des}حدثنا عبد الله بن نمير ، "
          "قالا : حدثنا الأعمش ، عن أبي وائل ، عن عبد الله ، قال : قال رسول الله ﷺ : سباب المسلم فسوق وقتاله كفر")
NAMES = [("أبو بكر بن أبي شيبة", 10), ("وكيع", 11), ("أبو بكر بن أبي شيبة", 10), ("عبد الله بن نمير", 12),
         ("الأعمش", 13), ("أبي وائل", 14), ("عبد الله", 950)]
CHAINS = [(101, (1, 10, 11, 13, 14, 950)), (102, (1, 10, 12, 13, 14, 950))]


def test_designation_goes_to_the_chain_whose_mention_it_follows():
    v = V.split(rec(TAHWIL.format(des="واللفظ له ، "), NAMES, CHAINS), CTX)[0]
    assert v["attrib_basis"] == "designated"
    assert v["attrib_chains"] == [102]
    assert v["designated_rawi"] == 10
    assert v["tok_cmp"][:3] == ["سباب", "المسلم", "فسوق"]


def test_designation_name_heads_need_their_second_word():
    """«واللفظ لعبد» (Muslim 50) is ʿAbd b. Ḥumayd, not a later «عبد الله» or «عبد الرحمن» (D132)."""
    nass = ("حدثني عمرو الناقد وأبو بكر بن النضر وعبد بن حميد واللفظ لعبد قالوا حدثنا يعقوب عن جعفر بن عبد الله "
            "عن عبد الرحمن بن المسور عن عبد الله بن مسعود")
    names = ["عمرو الناقد", "وأبو بكر بن النضر", "وعبد بن حميد", "يعقوب", "جعفر بن عبد الله",
             "عبد الرحمن بن المسور", "عبد الله بن مسعود"]
    ments = []
    for k, nm in enumerate(names):
        a = nass.index(nm, ments[-1][2] if ments else 0)
        ments.append((k + 1, a, a + len(nm)))
    got = V._resolve_designation("لعبد", ments, list(range(len(ments))), len(nass), nass)
    assert [ments[i][0] for i in got] == [3]
    got = V._resolve_designation("لأبي بكر", ments, list(range(len(ments))), len(nass), nass)
    assert [ments[i][0] for i in got] == [2]


def test_no_designation_meeting_narrator_and_last_chain_alternative():
    v = V.split(rec(TAHWIL.format(des=""), NAMES, CHAINS), CTX)[0]
    assert v["attrib_basis"] == "meeting"
    assert v["attrib_chains"] == []
    assert v["meeting_rawi"] == 10                 # Abū Bakr gave Muslim both routes: the text passed through him
    assert v["alt_chains"] == [102]                # «the last chain owns the text», stored for 3b


def test_single_chain_owns_its_text():
    nass = "حدثنا قتيبة ، حدثنا الليث ، عن نافع ، عن ابن عمر ، أن رسول الله ﷺ قال : لا يبع بعضكم على بيع بعض"
    v = V.split(rec(nass, [("قتيبة", 20), ("الليث", 21), ("نافع", 22), ("ابن عمر", 951)],
                    [(201, (2, 20, 21, 22, 951))]), CTX)[0]
    assert (v["attrib_basis"], v["attrib_chains"], v["kind"]) == ("single", [201], "full")
    assert v["companions"] == ["951"]


def test_meeting_rules():
    assert V._meeting([(0, 1, 2, 9, 10), (0, 3, 4, 9, 10)], set()) == 9
    assert V._meeting([(0, 5, 1, 9, 10), (0, 5, 3, 9, 10)], set()) == 5          # one teacher gives both routes
    assert V._meeting([(0, 2, 6, 7, 1, 9), (0, 3, 6, 8, 1, 9)], set()) == 6       # lines part and rejoin (Muslim 403)
    assert V._meeting([(0, 5, 1, 10), (0, 5, 3, 11)], set()) == 5                # two companions: lowest common
    assert V._meeting([(0, 1, 7, 9, 10), (0, 3, 9, 10)], {7}) == 9                # an unidentified narrator is skipped


# ---------------------------------------------------------------- references (D127)

def test_same_as_resolves_to_the_text_in_its_record():
    nass = ("حدثنا قتيبة ، حدثنا الليث ، عن نافع ، عن ابن عمر ، أن رسول الله ﷺ قال : لا يبع بعضكم على بيع بعض "
            ". وحدثنا محمد بن رمح ، أخبرنا الليث ، عن نافع ، عن ابن عمر ، بمثله")
    r = rec(nass, [("قتيبة", 20), ("الليث", 21), ("نافع", 22), ("ابن عمر", 951), ("محمد بن رمح", 23),
                   ("الليث", 21), ("نافع", 22), ("ابن عمر", 951)],
            [(201, (2, 20, 21, 22, 951)), (202, (2, 23, 21, 22, 951))],
            ms=nass.index("أن رسول"), me=nass.index(" . وحدثنا"))
    vs = V.split(r, CTX)
    assert [v["kind"] for v in vs] == ["full", "same_as"]
    V.resolve(vs)
    assert vs[1]["ref_target"] == vs[0]["version_id"] and vs[1]["ref_resolved"]
    assert vs[1]["attrib_chains"] == [202]


def test_similar_to_resolves_to_the_preceding_hadith_in_the_book():
    a = {"version_id": 100, "hadith_id": 1, "block": 0, "book_id": 7, "no_inbook": 1, "group_id": 5, "kind": "full",
         "ref_family": None, "tok_cmp": ["لا", "يبع"], "chains": [1]}
    b = {"version_id": 200, "hadith_id": 2, "block": 0, "book_id": 7, "no_inbook": 2, "group_id": 5,
         "kind": "similar_to", "ref_family": "similar", "tok_cmp": [], "chains": [2]}
    stats = V.resolve([a, b])
    assert b["ref_target"] == 100 and b["ref_how"] == "previous" and stats == {"previous": 1}


# ---------------------------------------------------------------- book copies (D133)

def test_book_copy_goes_to_the_instance_the_route_carries(tmp_path, monkeypatch):
    import pyarrow as pa
    import pyarrow.parquet as pq
    from itibar import grades
    gap = next(k for k, v in grades.load().placeholders.items() if v["role"] == "gap")
    (tmp_path / "network").mkdir()
    # later chains 1-3 run through the earlier compiler 50 (book 9) at position 1
    pq.write_table(pa.table({"sanad_id": [1, 2, 3], "passage_pos": [1.0, 1.0, 1.0], "passage_rawi": [50.0] * 3,
                             "passage_book": [9.0] * 3}), tmp_path / "network" / "chains.parquet")
    monkeypatch.setattr(paths, "OUT_DIR", tmp_path)
    chains = {1: (40, 50, 60, 61, 62, 63), 2: (40, 50, 60, 70, 71, 72), 3: (40, 50, 80, 81, 82),
              11: (50, 60, 61, 62, 63), 12: (50, 60, 64, 65, 66), 13: (50, 60, 70, gap), 14: (50, 80, gap)}
    words = "لا ينكح المحرم ولا ينكح ولا يخطب".split()
    story = "ارسل الي ابان فانكر ذلك وقال سمعت عثمان يقول".split() + words
    mawquf = "كان يقول لا ينكح المحرم ولا يخطب علي نفسه".split()

    def v(vid, book, chain, toks):
        return {"version_id": vid, "book_id": book, "group_id": 5, "tok_cmp": toks, "chains": [chain],
                "attrib_chains": [chain]}
    later = [v(100, 3, 1, words), v(200, 3, 2, "تلك الايام التي نهانا عنها".split()), v(300, 3, 3, words)]
    earlier = [v(11, 9, 11, story), v(12, 9, 12, mawquf), v(13, 9, 13, "تلك الايام التي نهانا عنها رسول الله".split()),
               v(14, 9, 14, "قال مالك هي ايام التشريق".split())]
    V.book_copies(later + earlier, chains)
    # the whole chain matches: linked although its words hold a story around the saying (al-Muntaqa 440)
    assert (later[0]["copy_of"], later[0]["copy_chain"]) == (11, "full")
    # a break in the earlier book's chain stands for the narrator it leaves out (a mursal instance)
    assert (later[1]["copy_of"], later[1]["copy_chain"]) == (13, "partial")
    # part of the route in common but none of the words: another report of the same teacher, no copy
    assert later[2]["copy_of"] is None


# ---------------------------------------------------------------- coverage and shared readings (D137-D138)

def seq(vid: int, text: str, cut_end: bool = False) -> A.Seq:
    words = text.split()
    start, pos = [], 0
    for w in words:
        start.append(pos)
        pos += len(w) + 1
    end = [s + len(w) for s, w in zip(start, words)]
    return A.Seq(vid, words, ["quoted"] * len(words), start, end, text, 0, [frozenset()] * len(words),
                 [len(words) - 1] if cut_end else [], [], cut_end, "partial" if cut_end else "full")


FULL = "انما الاعمال بالنيات وانما لكل امري ما نوي فمن كانت هجرته الي الله ورسوله فهجرته الي الله ورسوله"


def sites_of(seqs):
    rows = A.align_cluster(("c1-1", seqs, [], {}))[0]
    out = {}
    for r in rows:
        out.setdefault(r[0], {})[r[3]] = {"coverage": r[4], "reading": r[5], "cmp": r[6], "cls": r[8]}
    return out


def test_identical_readings_are_one_reading():
    s = [seq(1, FULL), seq(2, FULL.replace("امري", "رجل")), seq(3, FULL.replace("امري", "رجل")), seq(4, FULL)]
    sites = sites_of(s)
    assert len(sites) == 1
    (site,) = sites.values()
    assert site[2]["reading"] == site[3]["reading"] != site[1]["reading"] == site[4]["reading"]
    assert site[2]["cmp"] == "رجل" and site[2]["cls"] == "substitution"


def test_a_cut_version_is_cut_never_an_omission():
    cut = " ".join(FULL.split()[:7])
    s = [seq(1, FULL), seq(2, FULL.replace("هجرته الي الله ورسوله فهجرته", "هجرته لدنيا فهجرته")),
         seq(3, FULL), seq(4, cut, cut_end=True)]
    sites = sites_of(s)
    late = [st for st in sites.values() if st[2]["cmp"] != st[1]["cmp"]]
    assert late and all(st[4]["coverage"] == "cut" for st in late)
    assert not any(st[4]["coverage"] == "covered" and st[4]["cls"] == "omission" for st in sites.values())


def test_a_fragment_is_a_fragment_never_an_omission():
    frag = " ".join(FULL.split()[7:])
    s = [seq(1, FULL), seq(2, FULL.replace("بالنيات", "بالنيه")), seq(3, FULL), seq(4, frag)]
    sites = sites_of(s)
    (site,) = sites.values()
    assert site[4]["coverage"] == "fragment"
    assert site[2]["cls"] == "same_root" or site[2]["cmp"] == "بالنيه"


def test_a_word_several_versions_add_is_one_column_beside_other_additions():
    base = FULL.split()
    def add(words):
        return " ".join(base[:3] + words + base[3:])
    s = [seq(1, FULL), seq(2, FULL), seq(3, add(["كلها"])), seq(4, add(["كلها"])), seq(5, add(["كلها", "عندي"])),
         seq(6, add(["عندي"]))]
    sites = sites_of(s)
    shared = [st for st in sites.values() if st[3]["cmp"] == "كلها"]
    assert len(shared) == 1
    st = shared[0]
    assert st[3]["reading"] == st[4]["reading"] == st[5]["reading"]        # the three that add it, one reading
    assert st[1]["reading"] == st[2]["reading"] == st[6]["reading"] != st[3]["reading"]


def test_vowels_never_make_a_site():
    voc = "إِنَّمَا الأَعْمَالُ بِالنِّيَّاتِ"
    a = seq(1, " ".join(cmp(voc)) + " " + " ".join(FULL.split()[3:]))
    b = seq(2, FULL)
    assert sites_of([a, b]) == {}


# ---------------------------------------------------------------- the outputs (when they exist)

def _out(name):
    p = paths.OUT_DIR / name
    if not p.exists():
        pytest.skip(f"no {p} (run `make text`)")
    return p


def test_outputs_invariants():
    import duckdb
    t, u, s = _out("texts.parquet"), _out("units.parquet"), _out("sites.parquet")
    con = duckdb.connect()
    n_bad_attrib = con.execute(f"""SELECT count(*) FROM read_parquet('{t}')
        WHERE (attrib_basis = 'single' AND len(chains) != 1)
           OR (attrib_basis = 'designated' AND len(attrib_chains) = 0)
           OR (attrib_basis = 'meeting' AND (meeting_rawi IS NULL OR len(attrib_chains) > 0))""").fetchone()[0]
    assert n_bad_attrib == 0
    # every reference that resolves points at a version with words
    n_bad_ref = con.execute(f"""SELECT count(*) FROM read_parquet('{t}') a JOIN read_parquet('{t}') b
        ON a.ref_target = b.version_id WHERE len(b.tok_cmp) = 0""").fetchone()[0]
    assert n_bad_ref == 0
    # one row per site and version; reading ids dense from 0 among covered rows
    dup = con.execute(f"""SELECT count(*) FROM (SELECT site_id, version_id, coverage FROM read_parquet('{s}')
        WHERE coverage != 'asserted' GROUP BY ALL HAVING count(*) > 1)""").fetchone()[0]
    assert dup == 0
    bad = con.execute(f"""SELECT count(*) FROM (SELECT site_id, max(reading_id) m, count(DISTINCT reading_id) n
        FROM read_parquet('{s}') WHERE coverage = 'covered' GROUP BY 1) WHERE m + 1 != n""").fetchone()[0]
    assert bad == 0
    # a reading is the same words wherever it appears in a site
    mixed = con.execute(f"""SELECT count(*) FROM (SELECT site_id, reading_id FROM read_parquet('{s}')
        WHERE coverage = 'covered' GROUP BY 1, 2 HAVING count(DISTINCT reading_cmp) > 1)""").fetchone()[0]
    assert mixed == 0
    # every version of a meaning group with at least min_words frame and quoted words is in units (shorter ones
    # join only through a reference, D134), in one cluster; units hold nothing else
    miss = con.execute(f"""SELECT count(*) FROM read_parquet('{t}') WHERE group_id IS NOT NULL
        AND len(list_filter(tok_seg, lambda x: x IN ('frame', 'quoted'))) >= 3
        AND version_id NOT IN (SELECT version_id FROM read_parquet('{u}'))""").fetchone()[0]
    assert miss == 0
    extra = con.execute(f"""SELECT count(*) FROM read_parquet('{u}')
        WHERE version_id NOT IN (SELECT version_id FROM read_parquet('{t}'))""").fetchone()[0]
    assert extra == 0
    split = con.execute(f"""SELECT count(*) FROM (SELECT version_id FROM read_parquet('{u}') GROUP BY 1
        HAVING count(DISTINCT cluster_id) > 1)""").fetchone()[0]
    assert split == 0


# ---------------------------------------------------------------- morphology (D131)

def test_analyzer_runs_from_the_pinned_database_alone(tmp_path):
    """A clean machine: an empty home, no CAMELTOOLS_DATA, no camel_tools catalogue anywhere. The analyzer must work
    from the pinned database and find or fetch nothing in the home directory (CI failed on ~/.camel_tools/catalogue.json)."""
    import os
    import subprocess
    import sys
    from itibar.text import morph as M
    if not (M.db_dir() / "morphology.db").exists():
        pytest.skip("the pinned morphology database is not downloaded (make text fetches it)")
    env = {k: v for k, v in os.environ.items() if k != "CAMELTOOLS_DATA"}
    env.update({"HOME": str(tmp_path), "ITIBAR_CAMEL_DIR": str(M.db_dir().parent),
                "XDG_DATA_HOME": str(tmp_path / "xdg")})
    code = "from itibar.text import morph as M; r = M.analyze('كتب'); print(r['n_analyses'], r['root'])"
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr[-2000:]
    n, root = out.stdout.split()
    assert int(n) > 0 and root == "ك.ت.ب"
    # camel_tools makes an empty ~/.camel_tools on import (unconditionally); nothing may be read or written in it
    home_dir = tmp_path / ".camel_tools"
    assert not home_dir.exists() or not any(home_dir.iterdir())


# ---------------------------------------------------------------- the conventions of D148

QUTAYBA = "حدثنا قتيبة ، حدثنا الليث ، عن نافع ، عن ابن عمر ، أن رسول الله ﷺ قال : "
Q_NAMES = [("قتيبة", 20), ("الليث", 21), ("نافع", 22), ("ابن عمر", 951)]
Q_CHAINS = [(201, (2, 20, 21, 22, 951))]


def _one(text: str, names=Q_NAMES, chains=Q_CHAINS, head: str = QUTAYBA) -> dict:
    import json
    vs = V.split(rec(head + text, names, chains), CTX)
    V.resolve(vs)
    vs[0]["notes"] = [(n["type"], n["text"]) for n in json.loads(vs[0]["notes"] or "[]")]
    return vs[0]


def words(text: str) -> str:
    return " ".join(cmp(text))


def test_added_and_not_said_are_stated_differences():
    v = _one("إنما الأعمال بالنية ، زاد الليث : وإنما لامرئ ما نوى")
    assert v["notes"] == [("addition", words("وإنما لامرئ ما نوى"))]
    assert cmp("لامرئ")[0] not in v["tok_cmp"]
    # narrators the record does not mention, closed by a colon; what they did not say is the difference
    v = _one("فبارك الله عليك . لم يقل ابن عيينة ، ومحمد بن مسلم ، عن عمرو : بارك الله عليك")
    assert v["notes"] == [("omission", words("بارك الله عليك"))]
    # «لم يقل ذلك» and a question after «قلت» are the text's own words
    v = _one("وهو حينئذ منكر ، لم يقل ذلك إلا لينتفي منه")
    assert not v["notes"] and cmp("لينتفي")[0] in v["tok_cmp"]
    v = _one("فليلبسهما ، قلت : لم يقل ليقطعهما ؟ قال : لا")
    assert not v["notes"] and cmp("ليقطعهما")[0] in v["tok_cmp"]


def test_an_addition_inside_the_text_lets_the_text_resume():
    v = _one("أتاني جبريل - زاد الليث : فأخذ بيدي ، وقالا : - فأراني الباب الذي تدخل منه أمتي")
    assert v["notes"] == [("addition", words("فأخذ بيدي"))]
    assert v["tok_cmp"][-3:] == cmp("تدخل منه أمتي") and cmp("بيدي")[0] not in v["tok_cmp"]
    v = _one("كأنه كبش أملح زاد الليث فيوقف بين الجنة والنار واتفقا في باقي الحديث ، فيقال يا أهل الجنة")
    assert [t for _, t in v["notes"]] == [words("فيوقف بين الجنة والنار")]
    assert v["tok_cmp"][-3:] == cmp("يا أهل الجنة")


def test_narrator_remarks_are_remarks():
    names = [("قتيبة", 20), ("شبابة", 23), ("نافع", 22), ("ابن عمر", 951)]
    head = "حدثنا قتيبة ، حدثنا شبابة ، عن نافع ، عن ابن عمر ، أن رسول الله ﷺ قال : "
    chains = [(201, (2, 20, 23, 22, 951))]
    v = _one("إذا قلت هذا فقد قضيت صلاتك . شبابة ثقة ، وقد فصل آخر الحديث", names, chains, head)
    assert v["tok_cmp"][-2:] == cmp("قضيت صلاتك")
    v = _one("ويل للأعقاب من النار . وهم أبو قطن عمرو بن الهيثم وشبابة في روايتهما")
    assert v["tok_cmp"][-2:] == cmp("من النار")
    v = _one("فذكرت ذلك له ، قال موسى بن هارون : وهم فيه مروان إنما هو عن حميد")
    assert v["tok_cmp"][-3:] == cmp("فذكرت ذلك له")
    # «رحمة» normalizes like «رحمه»: a sentence of the text is no scholar quoted
    v = _one("وفيهم أهل طاعة الله ؟ قال : نعم ، ثم يصيرون إلى رحمة الله")
    assert v["tok_cmp"][-3:] == cmp("إلى رحمة الله")
    v = _one("فاتقوا النار ، قال الشافعي رحمه الله : وبهذا نأخذ")
    assert v["tok_cmp"][-2:] == cmp("فاتقوا النار")


def test_a_text_before_its_chain_owns_that_chain():
    """Ibn Khuzayma's «… قالت: لا، إلا أن يجيء من مغيبه. حدثناه الدورقي …»: the chain after the text is the text's
    own, and the block it opens has no words of its own (chain_of_text)."""
    nass = ("روى كهمس ، عن عبد الله بن شقيق ، قال : قلت لعائشة : كان رسول الله ﷺ يصلي الضحى ؟ قالت : لا ، إلا أن "
            "يجيء من مغيبه . حدثناه الدورقي ، ثنا عثمان بن عمر ، نا كهمس")
    r = rec(nass, [("كهمس", 30), ("عبد الله بن شقيق", 31), ("عائشة", 952), ("الدورقي", 32), ("عثمان بن عمر", 33),
                   ("كهمس", 30)], [(301, (10, 32, 33, 30, 31, 952))], book=10,
            ms=nass.index("قال : قلت"), me=nass.index(" . حدثناه"))
    vs = V.split(r, CTX)
    V.resolve(vs)
    assert [(v["kind"], v["chains"], v["no_text_reason"]) for v in vs] == [
        ("full", [301], None), ("no_text", [], "chain_of_text")]
    assert vs[0]["tok_cmp"][-3:] == cmp("يجيء من مغيبه")


def test_chains_whose_companions_are_named_in_the_text_carry_it():
    """«… فقال: أمراء الأجناد: عمرو بن العاص، وخالد بن الوليد، كل هؤلاء سمعوه من النبي ﷺ» (Ibn Khuzayma, b10#649)."""
    nass = ("حدثنا إسماعيل ، حدثنا صفوان ، حدثنا أبو صالح ، عن أبي عبد الله ، قال : صلى رسول الله ﷺ بأصحابه ، فقال : "
            "أتموا الركوع والسجود . قال أبو صالح : فقلت لأبي عبد الله : من حدثك بهذا الحديث ؟ فقال : أمراء الأجناد : "
            "عمرو بن العاص ، وخالد بن الوليد ، كل هؤلاء سمعوه من النبي ﷺ")
    r = rec(nass, [("إسماعيل", 40), ("صفوان", 41), ("أبو صالح", 42), ("أبي عبد الله", 43), ("أبو صالح", 42),
                   ("أبي عبد الله", 43), ("عمرو بن العاص", 953), ("خالد بن الوليد", 954)],
            [(401, (10, 40, 41, 42, 43, 953)), (402, (10, 40, 41, 42, 43, 954))], book=10)
    vs = V.split(r, CTX)
    assert [(v["kind"], v["chains"]) for v in vs] == [("full", [401, 402])]
    assert vs[0]["tok_cmp"][:3] == cmp("صلى رسول الله")
