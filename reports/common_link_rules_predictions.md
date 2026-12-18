# Predictions: what each account expects under Juynboll's own common-link rule

Written and committed on 2026-12-17, after Juynboll's claims were encoded (`labels/ilal/replication/enc.yaml`,
`nafi.yaml` and `juynboll_grades.yaml`) and before any common link was computed under his rule in this project. Not
edited afterwards. The results commit comes later in git history, with `reports/common_link_rules.md`.

## What was already known

A side run by the project's owner, before this work, had already used his rule, with no oral cut and no dating. So
these are **exploratory**, get no prediction, and are only reported:

- the census: how many common links are companions, and when they died;
- where the critics' pivot sits relative to the common link (T1 of the ʿilal tests). The side run also looked once at
  the held-out half of that test;
- the pass share at the companion, split by where his rule puts the common link.

Every result under **our** rule is also published already (`reports/network.md`, `reports/wording.md`,
`reports/wording_round2.md`, `reports/cases/`). The side run showed that his common links die later and sit lower than
ours. That alone moves some of the numbers below in a known direction, and each line says where.

## Definitions

- **His rule** is `juynboll` in `config/common_link.yaml`: at least three students who each have at least two students,
  and nobody above who qualifies. He states it in his *Encyclopedia of Canonical Ḥadīth* (2007), pp. xx–xxii.
- **Scored:** `juynboll` on all books. `juynboll_strict` (three and three) and `juynboll_sources` (his rule on his own
  books) are printed beside it and are not scored. Line 7 is the exception: it is scored on his own books.
- **S** is the skeptical account (Schacht, Juynboll, Cook), **R** real transmission (Motzki, Schoeler, Görke), **C**
  the classical critics. Statistics, units, margins and scoring words are those of `reports/network_predictions.md` §3
  and `reports/wording_predictions.md`: shares 5 points, ratios 0.10, years 25, with a 95% interval over reports. The
  scored unit is the meaning group, and a companion report that disagrees makes the score `mixed`.
- "Against" is the result that counts against the account. Anything in between is `unclear`.

## The predictions

| result | skeptical (S) | real transmission (R) | critics (C) |
|---|---|---|---|
| **2a. Law** (P1): share of common links who died in or after 100 AH, law minus the rest | Materially higher for law. **Against:** no material difference, or lower. | No material difference. **Against:** materially higher for law. | None. |
| **2b. Iraq** (P2): share of common links below the companions who lived in Iraq, law minus the rest, same mix of generations | Materially higher for law. **Against:** no material difference, or lower. | No material difference. **Against:** materially higher for law. | None. |
| **3. Joins** (P5): where later chains attach | Most new oral routes attach above the existing common link or to a new companion (c + d + e). **Against:** a minority. | Most later chains attach at or below it, or pass on an earlier book (a + b). **Against:** a minority. | The share of c + d + e is materially higher in books after 458 AH than in books by 303. **Against:** no material difference, or a fall. |
| **4a. Dives, reliability** (P10): distrusted share of dives minus routes through the common link, same period | Materially higher. **Against:** otherwise. | No material difference. **Against:** materially higher. | Materially higher, and most dives distrusted. **Against:** either part fails. |
| **4b. Dives, date** (P10): median first-written year, dives minus through | Materially later. **Against:** no material difference, or earlier. | None: found routes would be late too. | None. |
| **4c. Dives, books** (P10): dive rate in al-Bazzār's *Musnad* and al-Ṭabarānī's *Muʿjams* over other books of 280–405 AH | None. | None. | Ratio materially above 1. **Against:** otherwise. |
| **5. Additions** (Q5): meaning-changing additions per opportunity, at the common link over below it | Ratio materially above 1, and higher in law than in the rest. He shaped the text. **Against:** either part fails. | No material difference from 1. **Against:** a material difference either way. | Ratio materially below 1. Material enters later. **Against:** otherwise. |
| **7. Replication**: the men Juynboll names, on his own books | His rule names the man he calls the common link more often than our rule does. **Against:** as often, or less. This is the check on our version of his rule. If it fails, the cause is found before any other line is read. | Motzki holds that Juynboll's result for the Ramadan alms comes from leaving out the early collections. With every book, his rule should name Nāfiʿ there, not only Mālik. **Against:** it still names Mālik and not Nāfiʿ. | The critics call Yaḥyā b. Saʿīd the turning point of "Actions are judged by intentions". His rule should name him with every book, not only with Juynboll's. **Against:** it names someone else, or nobody. |

**What moves by construction.**

- *Joins.* A common link that sits lower leaves more room above it, so c rises and b falls whatever happened in
  history. A higher c + d + e than under our rule is therefore not evidence for S by itself. Reports with no common
  link yet (class n) are more common under his rule and are left out, as before.
- *Dives.* A dive is a chain that misses the common link and holds someone above him. A lower common link is easier to
  miss, so dives become more common. Their number is reported and not scored. The comparisons in 4a to 4c are between
  routes under the same rule.
- *Additions.* The expected change under real transmission is the same at every step, so a lower common link does not
  move the ratio by itself.

**How line 7 is measured.** For each entry of `juynboll_grades.yaml` that can be scored, the chains of his unit (one
number in al-Mizzī: a companion and, where he gives one, the follower) are taken from his books, uncut, because he
draws whole chains. A CL is met when the rule's common links include the man. An (S)CL or SCL is met when they do not.
The two studies, the other published studies, and the second-hand grades are tabulated separately. Agreement on the
published studies is exploratory, because their results under our rule are already in `reports/cases/`.

**Halves.** Additions are scored on the held-out half of round 2 of the wording tests, with the development half and
round 1 beside it. The network tests were never split. Nothing new is run on the held-out half of the ʿilal tests.
