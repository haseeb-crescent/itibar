"""Project the existing reader onto C bundles. Only URLs use gid/anchor."""
from collections import defaultdict

from itibar import translate
from itibar.saying_english import lookup
from itibar.site.data import Corpus, grouped, query


def route(cid):
    return cid[1:].replace("-", "/", 1)


class SayingCorpus(Corpus):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        c = self.con
        base = self.out / "sayings"
        self.themes = {r["group_id"]: r for r in query(c, f"""
            SELECT group_id, kappa_all, kappa_above_matruk, kappa_saduq_up, kappa_thiqa_up, number_class, matn_no_group,
                   common_links, cl_death_year, cl_death_year_raw, common_links_juynboll, cl_juynboll_death_year,
                   cl_juynboll_death_year_raw, coalesce(unplaced,0) unplaced FROM records JOIN selection USING(group_id)
            LEFT JOIN '{base}/unplaced.parquet' USING(group_id)""")}
        c.execute(f"""CREATE TEMP TABLE selected AS SELECT cluster_key, cluster_id, group_id theme
            FROM '{base}/records.parquet' JOIN selection USING(group_id) WHERE unit='C'""")
        self.urls = {key: route(cid) for key, cid in c.sql("SELECT cluster_key, cluster_id FROM selected").fetchall()}
        self.members = defaultdict(list)
        for key, gid in c.sql("SELECT cluster_key,theme FROM selected").fetchall():
            self.members[gid].append(self.urls[key])
        for name in ("nodes", "edges", "chains"):
            c.execute(f"""CREATE OR REPLACE TEMP VIEW {name} AS
                SELECT * REPLACE(cluster_key AS group_id) FROM '{base}/{name}.parquet' WHERE unit='C'""")
        c.execute("CREATE OR REPLACE TEMP VIEW selected_topics AS SELECT DISTINCT theme group_id FROM selected")
        c.execute("DROP VIEW members")
        c.execute("DROP TABLE selection")
        c.execute("CREATE TEMP TABLE selection AS SELECT cluster_key group_id FROM selected")
        c.execute(f"""CREATE OR REPLACE TEMP VIEW reports AS SELECT r.* REPLACE(cluster_key AS group_id),
            r.group_id theme, nass opening, recorded_grade matn_no_group, NULL recorded_label
            FROM '{base}/records.parquet' r JOIN selected USING(cluster_key,cluster_id) WHERE unit='C'""")
        c.execute(f"""CREATE TEMP TABLE members AS SELECT DISTINCT h.id, cluster_key group_id,
            h.book_id,h.no_inbook,h.taraf_nass FROM hadiths h JOIN '{self.out}/units.parquet' u
            ON u.hadith_id=h.id JOIN selected USING(cluster_id)""")
        self.readings = lookup(self.english)
        self.human = {}
        if (base / "hadeethenc.parquet").exists():
            for r in query(c, f"SELECT * FROM '{base}/hadeethenc.parquet' JOIN selected USING(cluster_id)"):
                self.human[self.urls[r["cluster_key"]]] = r
        for case in self.cases:
            case["group_id"] = route(case["cluster_id"])
        self.gold = grouped(self.cases)
        self.verdicts = {}
        if (base / "verdicts.parquet").exists():
            for r in query(c, f"""SELECT v.*, selected.cluster_key k FROM '{base}/verdicts.parquet' v
                    JOIN selected USING(cluster_id)"""):
                self.verdicts.setdefault(self.urls[r["k"]], []).append(r)
        self.companions = defaultdict(list)
        for key, cp in c.sql(f"""SELECT cluster_key,companion FROM '{base}/records.parquet'
                JOIN selected USING(cluster_key) WHERE unit='R' ORDER BY n_chains DESC, companion""").fetchall():
            if cp != -3:
                en, short, ar = self.person(cp) if cp > 0 else (None, None, None)
                self.companions[self.urls[key]].append(short or en or ar if cp > 0 else "an unnamed companion")

    def en(self, kind, key, source):
        if kind in self.readings:
            return self.readings[kind].get(translate.sha(source)) if source else None
        return super().en(kind, key, source)

    def catalog(self):
        rows = super().catalog()
        sizes = dict(self.con.sql("SELECT group_id,count(*) FROM members GROUP BY 1").fetchall())
        for key, row in rows.items():
            row["members"] = sizes[key]
            url = self.urls[key]
            row["group_id"] = url
            row["title_en"] = row["title_mt"] or self.human.get(url, {}).get("title")
        return {self.urls[k]: r for k, r in rows.items()}

    def topic_tree(self):
        nodes = super().topic_tree()
        for node in nodes:
            node["groups"] = [url for g in node["groups"] for url in self.members[g]]
        return nodes

    def top_topics(self):
        topics = super().top_topics()
        return {url: topics[g] for g, urls in self.members.items() for url in urls}

    def routes(self):
        routes = super().routes()
        for rows in routes.values():
            for row in rows:
                row["group_id"] = self.urls[row["group_id"]]
        return routes

    def census(self):
        census = super().census()
        for rid, rows in self.routes().items():
            if rid in census:
                census[rid].update(groups_on_route=len(rows), groups_common_link=sum(r["common_link"] for r in rows),
                                   groups_common_link_juynboll=sum(r["common_link_juynboll"] for r in rows),
                                   groups_cut_all_roles=sum(r["cut_vertex"] for r in rows))
        return census

    def book_reports(self):
        return {b: [(n, self.urls[k]) for n, k in rows] for b, rows in super().book_reports().items()}

    def variant_openings(self):
        return {self.urls[k]: v for k, v in super().variant_openings().items()}

    def representatives(self, lo, hi):
        return {r["group_id"]: r for r in query(self.con, f"""
            SELECT r.group_id, t.hadith_id,t.book_id,t.no_inbook,t.raw AS content,
                   t.kind text_kind,t.no_text_reason,t.segments text_segments,t.position text_position,
                   h.matn_no text_code,h.matn text_grade,s.id sanad_id,s.matn chain_grade,s.matn_no chain_code,s.hukum
            FROM reports r JOIN chains c ON c.group_id=r.group_id AND c.sanad_id=r.derived_best_sanad_id
            JOIN '{self.out}/texts.parquet' t USING(version_id)
            JOIN hadiths h ON h.id=t.hadith_id JOIN sanads s ON s.id=c.sanad_id
            WHERE r.group_id BETWEEN ? AND ?""", (lo, hi))}

    def batch(self, lo, hi):
        for row, nodes, edges, refs, text, chains in super().batch(lo, hi):
            row["group_id"] = self.urls[row["cluster_key"]]
            row["parent"] = self.themes[row["theme"]]
            for chain in chains:
                chain["group_id"] = row["theme"]
            yield row, nodes, edges, refs, text, chains
