# T7: the replication set

Published single-hadith isnād and isnād-cum-matn studies, their structural conclusions encoded before our tools
were run on the hadith (docs/prompts/ilal.md, step 7). Only the structure is compared: the common link or hub, the
branches judged independent, where the wording changed, and the dating. Verdicts on authenticity are never compared.

| study | access | status |
|---|---|---|
| Little 2022, ʿĀʾisha's marital age (Oxford DPhil) | open: ORA (abridged) and the author's summary | **encoded** from the summary (`little_2022.yaml`); page references pending |
| Pavlovitch 2011, "The ʿUbāda b. al-Ṣāmit tradition at the crossroads of methodology", JAIS 11: 137-235 | open PDF (JAIS) | waiting: the browser pane cannot read the PDF's text; needs the PDF |
| Görke, Motzki and Schoeler 2012, "First century sources for the life of Muḥammad? A debate", Der Islam 89 | open author's manuscript (Edinburgh) | waiting: needs the PDF; a debate, with ʿUrwa's traditions as cases |
| Motzki 2005, "Dating Muslim traditions: a survey", Arabica 52: 204-253 | not open | waiting: PDF needed (the list of further studies starts here) |
| Motzki on Nāfiʿ and zakāt al-fiṭr (Analysing Muslim Traditions, Brill 2010; Der Islam 1996) | not open | waiting: PDF needed |
| Motzki, "The murder of Ibn Abī l-Ḥuqayq" (The Biography of Muḥammad, Brill 2000) | not open | waiting: PDF needed |
| Schoeler on the ifk and on the first revelation (Charakter und Authentie, 1996; The Biography of Muhammad, 2011) | not open | waiting: PDF needed |
| Görke 2000 on al-Ḥudaybiya; Görke and Schoeler 2008, Das Korpus ʿUrwa | not open | waiting: PDF needed |
| Pavlovitch 2016, kalāla (Brill), and 2012, Islamic Law and Society 19 | not open | waiting: PDF needed |
| Juynboll 2007, Encyclopedia of Canonical Ḥadīth (common-link claims) | not open | waiting: PDF needed |

**PDFs Haseeb must supply** (or approve downloading, for the two open ones): Pavlovitch 2011 (open), Görke, Motzki and
Schoeler 2012 (open), Motzki 2005, Motzki 2010 (the zakāt al-fiṭr and Ibn Abī l-Ḥuqayq chapters), Schoeler 1996 or 2011,
Görke 2000, Görke and Schoeler 2008, Pavlovitch 2016 and 2012, Juynboll 2007, and the full text of Little 2022 for
page references. An encoding is added as `<study>.yaml` and committed before `python -m itibar.ilal.replication` is
run on its hadith.
