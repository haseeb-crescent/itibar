"""Download public early Imami, Isma'ili, Zaydi, and Ibadi texts from OpenITI on GitHub.

Downloads go strictly to hunt/local/external/ (git-ignored).
Records exact commit SHAs, raw URLs, byte sizes, and OpenITI licence in hunt/firewall/SOURCES.md.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import urllib.request

from hunt.firewall.lib.vault import EXT_DIR, FIREWALL_DIR

# Curated catalog of early cross-sectarian texts in public OpenITI GitHub repositories
OPENITI_TEXTS = [
    # --- Imami (Twelver Shi'i) ---
    {
        "key": "kafi",
        "community": "Imami",
        "author": "al-Kulayni",
        "death_ah": 329,
        "title": "al-Kafi",
        "repo": "OpenITI/0350AH",
        "path": "data/0329IbnYacqubKulayni/0329IbnYacqubKulayni.Kafi/0329IbnYacqubKulayni.Kafi.Shia001122Vols-ara1.mARkdown",
        "holdout": True,
    },
    {
        "key": "faqih",
        "community": "Imami",
        "author": "Ibn Babawayh al-Saduq",
        "death_ah": 381,
        "title": "Man la yahduruhu al-faqih",
        "repo": "OpenITI/0400AH",
        "path": "data/0381IbnBabawayhSaduq/0381IbnBabawayhSaduq.ManLaYahduruhuFaqih/0381IbnBabawayhSaduq.ManLaYahduruhuFaqih.Shia001149Vols-ara1.mARkdown",
        "holdout": True,
    },
    {
        "key": "basair",
        "community": "Imami",
        "author": "al-Saffar al-Qummi",
        "death_ah": 290,
        "title": "Basair al-darajat",
        "repo": "OpenITI/0300AH",
        "path": "data/0290IbnHasanSaffar/0290IbnHasanSaffar.BasairDarajat/0290IbnHasanSaffar.BasairDarajat.Shia001117-ara1",
        "holdout": True,
    },
    {
        "key": "mahasin",
        "community": "Imami",
        "author": "Ahmad al-Barqi",
        "death_ah": 274,
        "title": "al-Mahasin",
        "repo": "OpenITI/0275AH",
        "path": "data/0274AhmadBarqi/0274AhmadBarqi.Mahasin/0274AhmadBarqi.Mahasin.Shia001115Vols-ara1",
        "holdout": True,
    },
    {
        "key": "qurb",
        "community": "Imami",
        "author": "al-Himyari",
        "death_ah": 300,
        "title": "Qurb al-isnad",
        "repo": "OpenITI/0300AH",
        "path": "data/0300IbnJacfarHimyari/0300IbnJacfarHimyari.QurbIsnad/0300IbnJacfarHimyari.QurbIsnad.Shia001119-ara1",
        "holdout": True,
    },
    {
        "key": "sulaym",
        "community": "Imami_Early",
        "author": "Sulaym b. Qays (attributed)",
        "death_ah": 85,
        "title": "Kitab Sulaym b. Qays",
        "repo": "OpenITI/0100AH",
        "path": "data/0085SulaymIbnQaysHilali/0085SulaymIbnQaysHilali.KitabSulaym/0085SulaymIbnQaysHilali.KitabSulaym.Shia001265-ara1",
        "holdout": True,
    },
    # --- Isma'ili (Fatimid / Qayrawan) ---
    {
        "key": "idah",
        "community": "Ismaili",
        "author": "al-Qadi al-Nucman",
        "death_ah": 363,
        "title": "Kitab al-Idah (Salat fragment — Rajani 2021 benchmark)",
        "repo": "OpenITI/0375AH",
        "path": "data/0363QadiNucman/0363QadiNucman.Idah/0363QadiNucman.Idah.EShia0027411-ara1.mARkdown",
        "holdout": False,  # Known positive-control calibration benchmark (Rajani 2021)
    },
    {
        "key": "dacaim",
        "community": "Ismaili",
        "author": "al-Qadi al-Nucman",
        "death_ah": 363,
        "title": "Dacaim al-Islam",
        "repo": "OpenITI/0375AH",
        "path": "data/0363QadiNucman/0363QadiNucman.DacaimIslam/0363QadiNucman.DacaimIslam.Shia001131Vols-ara1.mARkdown",
        "holdout": True,
    },
    # --- Zaydi ---
    {
        "key": "amali_ahmad",
        "community": "Zaydi",
        "author": "Ahmad b. Cisa b. Zayd",
        "death_ah": 247,
        "title": "al-Amali (Culum Al Muhammad)",
        "repo": "OpenITI/0250AH",
        "path": "data/0247AhmadIbnCisa/0247AhmadIbnCisa.Amali/0247AhmadIbnCisa.Amali.Zaydiyya0000049-ara1",
        "holdout": True,
    },
    {
        "key": "ahkam_hadi",
        "community": "Zaydi",
        "author": "al-Hadi ila al-Haqq",
        "death_ah": 298,
        "title": "Kitab al-Ahkam",
        "repo": "OpenITI/0300AH",
        "path": "data/0298HadiIlaHaqqYahya/0298HadiIlaHaqqYahya.Ahkam/0298HadiIlaHaqqYahya.Ahkam.Zaydiyya0000064-ara1",
        "holdout": True,
    },
    # --- Ibadi ---
    {
        "key": "mudawwana_ghanim",
        "community": "Ibadi",
        "author": "Abu Ghanim al-Khurasani",
        "death_ah": 200,
        "title": "al-Mudawwana al-Sughra",
        "repo": "OpenITI/0200AH",
        "path": "data/0200AbuGhanimKhurasani/0200AbuGhanimKhurasani.MudawwanaSughra/0200AbuGhanimKhurasani.MudawwanaSughra.ShamIbadiyya0000772-ara1",
        "holdout": True,
    },
    {
        "key": "jamic_ibn_baraka",
        "community": "Ibadi",
        "author": "Ibn Baraka al-Bahlawi",
        "death_ah": 362,
        "title": "Kitab al-Jamic",
        "repo": "OpenITI/0375AH",
        "path": "data/0362IbnBaraka/0362IbnBaraka.Jamic/0362IbnBaraka.Jamic.ShamIbadiyya0000204-ara1",
        "holdout": True,
    },
    {
        "key": "mudawwana_ghanim_kubra",
        "community": "Ibadi",
        "author": "Abu Ghanim al-Khurasani",
        "death_ah": 200,
        "title": "al-Mudawwana al-Kubra",
        "repo": "OpenITI/0200AH",
        "path": "data/0200AbuGhanimKhurasani/0200AbuGhanimKhurasani.MudawwanaKubra/0200AbuGhanimKhurasani.MudawwanaKubra.Kraken2108092202141-ara1",
        "holdout": True,
    },
    # --- Phase 2 Unseen Expansion Texts (strict 50% section-locked holdout) ---
    {
        "key": "tahdhib",
        "community": "Imami",
        "author": "al-Shaykh al-Tusi",
        "death_ah": 460,
        "title": "Tahdhib al-ahkam",
        "repo": "OpenITI/0475AH",
        "path": "data/0460ShaykhTusi/0460ShaykhTusi.TahdhibAhkam/0460ShaykhTusi.TahdhibAhkam.Shia001161Vols-ara1.completed",
        "holdout": True,
    },
    {
        "key": "istibsar",
        "community": "Imami",
        "author": "al-Shaykh al-Tusi",
        "death_ah": 460,
        "title": "al-Istibsar",
        "repo": "OpenITI/0475AH",
        "path": "data/0460ShaykhTusi/0460ShaykhTusi.Istibsar/0460ShaykhTusi.Istibsar.Shia001157Vols-ara1.completed",
        "holdout": True,
    },
    {
        "key": "sharh_akhbar",
        "community": "Ismaili",
        "author": "al-Qadi al-Nucman",
        "death_ah": 363,
        "title": "Sharh al-Akhbar",
        "repo": "OpenITI/0375AH",
        "path": "data/0363QadiNucman/0363QadiNucman.SharhAkhbar/0363QadiNucman.SharhAkhbar.Shia001278Vols-ara1.completed",
        "holdout": True,
    },
    {
        "key": "khisal",
        "community": "Imami",
        "author": "Ibn Babawayh al-Saduq",
        "death_ah": 381,
        "title": "al-Khisal",
        "repo": "OpenITI/0400AH",
        "path": "data/0381IbnBabawayhSaduq/0381IbnBabawayhSaduq.Khisal/0381IbnBabawayhSaduq.Khisal.Shia001137-ara1.completed",
        "holdout": True,
    },
    {
        "key": "amali_saduq",
        "community": "Imami",
        "author": "Ibn Babawayh al-Saduq",
        "death_ah": 381,
        "title": "al-Amali",
        "repo": "OpenITI/0400AH",
        "path": "data/0381IbnBabawayhSaduq/0381IbnBabawayhSaduq.Amali/0381IbnBabawayhSaduq.Amali.Shia001134-ara1.completed",
        "holdout": True,
    },
    # --- Reference Quran text for mandatory-text masking ---
    {
        "key": "quran_tanzil",
        "community": "Reference_Quran",
        "author": "Tanzil Project / OpenITI",
        "death_ah": 1,
        "title": "al-Quran al-Karim (for mandatory-quote masking only)",
        "repo": "OpenITI/0025AH",
        "path": "data/0001Quran/0001Quran.Mushaf/0001Quran.Mushaf.Tanzil001-ara1.mARkdown",
        "holdout": False,
    },
]


def fetch_url(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "itibar-firewall-research/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def main() -> None:
    EXT_DIR.mkdir(parents=True, exist_ok=True)
    # Query latest master SHA for each distinct OpenITI repo
    repo_shas: dict[str, str] = {}
    for repo in sorted({t["repo"] for t in OPENITI_TEXTS}):
        meta = json.loads(fetch_url(f"https://api.github.com/repos/{repo}/commits/master").decode("utf-8"))
        repo_shas[repo] = meta["sha"]
        print(f"Repo {repo} master SHA: {meta['sha'][:12]}")

    records = []
    for item in OPENITI_TEXTS:
        sha = repo_shas[item["repo"]]
        raw_url = f"https://raw.githubusercontent.com/{item['repo']}/{sha}/{item['path']}"
        dest = EXT_DIR / f"{item['key']}.txt"
        if not dest.exists():
            print(f"Downloading {item['key']} from {raw_url} ...")
            data = fetch_url(raw_url)
            dest.write_bytes(data)
        else:
            data = dest.read_bytes()
        h = hashlib.sha256(data).hexdigest()
        print(f"  -> {dest.name}: {len(data):,} bytes, sha256={h[:12]}")
        records.append({**item, "commit_sha": sha, "url": raw_url, "bytes": len(data), "sha256": h})

    (EXT_DIR / "manifest.json").write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")

    # Write SOURCES.md (tracked in git)
    lines = [
        "# Downloaded External Texts — Provenance & Licence",
        "",
        "All external texts were downloaded from public [OpenITI](https://github.com/OpenITI) GitHub repositories into `hunt/local/external/` (git-ignored).",
        "OpenITI corpus texts are released under the **OpenITI Open-Access Research Licence / CC BY-NC-SA 4.0** (public classical Arabic heritage texts in OpenITI mARkdown format; see `https://openiti.org/` and `https://github.com/OpenITI/RELEASE`).",
        "",
        "| Key | Community | Author (d. AH) | Work | Holdout Split | Bytes | OpenITI Repo & Pinned URL |",
        "|---|---|---|---|---|---:|---|",
    ]
    for r in records:
        split_note = "50% section-locked" if r["holdout"] else "Calibration benchmark (Rajani 2021)"
        lines.append(
            f"| `{r['key']}` | {r['community']} | {r['author']} ({r['death_ah']}) | *{r['title']}* | {split_note} | {r['bytes']:,} | [{r['repo']}@{r['commit_sha'][:8]}]({r['url']}) |"
        )
    lines.append("")
    (FIREWALL_DIR / "SOURCES.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {FIREWALL_DIR / 'SOURCES.md'}")


if __name__ == "__main__":
    main()
