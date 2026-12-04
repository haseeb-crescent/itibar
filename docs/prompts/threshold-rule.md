# itibar: apply the narrator filter to chains, not to the merged graph

## Context

itibar (github.com/haseeb-crescent/itibar) is an open-source, corpus-scale study of hadith chains of transmission. For each report it merges all recorded chains into one graph, from the Prophet ﷺ down to the books, and counts κ: the number of independent lines (the minimum number of narrators you would have to remove to cut every route). κ is computed for all narrators and again at three trust thresholds (`above_matruk`, `saduq_up`, `thiqa_up`), using the classical critics' ratings. The thresholded counts are the project's main measure of how well a report is supported by narrators the critics trusted. They appear on every report page of the site, in the trusted-narrator tree drawings, in the cut vertices and common links at each threshold, in the critics' tables, and in the paper.

## The task

Make every trust threshold apply to chains: when a narrator fails a threshold, the links above him in his chain are dropped with him, because they reach us only through him.

## Why

Today a threshold deletes failing narrators from the merged graph and keeps every link between the narrators who are left, including links that only a deleted narrator testified to. The merged graph then joins those orphaned links to other chains and produces routes that no source records.

Report 319 (إنما الأعمال بالنيات) shows it. Its only trusted line is the Prophet → ʿUmar → ʿAlqama → al-Taymī → Yaḥyā b. Saʿīd. The route through Abū Saʿīd → ʿAṭāʾ → Zayd b. Aslam → Mālik is known only from ʿAbd al-Majīd b. Abī Rawwād (level 5). Abū Ḥātim called it «باطل ليس له أصل». At `thiqa_up` the filter removes ʿAbd al-Majīd but keeps "Mālik heard it from Zayd", and the graph joins that link to Mālik's own students, who carry a different route. The result is κ = 2 where the classical answer, and the right one, is 1. DECISIONS D110 documents this case; the network PR added an `attested` variant for its own tests only.

It is not limited to 319. On the 360 reports in the fixture, the current rule overstates κ at `thiqa_up` for 55 of them (15%), and at `saduq_up` for 57. That includes 45 of the 79 reports with more than 50 chains, and in 10 reports a single trusted line shows as two or more. Group 2 goes from 36 to 22. The grading layer already hit the same root cause: 19.4% of PR 4's upgrades rested on spliced routes, and D56 fixed it by requiring a witness to be one recorded chain. κ never got that fix.

## The rule

At each threshold, each chain contributes only the part below its lowest failing narrator, i.e. the failing narrator nearest the book. A chain with no failing narrator contributes in full. Whether a narrator fails is decided exactly as now: book roles are exempt, gaps fail, an unnamed person fails unless he is the accepted unnamed companion at the top, and otherwise the narrator's level is compared with the threshold. The merged graph for that threshold is built from these parts, and everything that threshold produces is computed from that graph: κ, its routes and cut set, cut vertices, common links, the κ_lower hypotheses, and the drawn trusted tree. `all` is unchanged.

The alternative is to drop whole chains, which is the network's `attested` variant and D56's rule for witnesses. On the fixture it gives the same κ as this rule except in 2–6 reports per threshold. It is stricter than the reasoning requires, because the links below a failing narrator are other people's testimony. Record it in DECISIONS as the alternative and print both counts in the audit.

## What changes and what does not

- Changes: every thresholded output in `structure.analyse` and anything built on it: records columns, routes, cut vertices, common links, `corroborate`'s floor graph (check it stays consistent with D56), `chapters`, `critics_report`, gold expectations, list comparisons, and the site's report pages and trusted-tree view. For report 319 the site should show one trusted line through ʿUmar, matching its scoped sentence. Bump `structure.version`.
- Does not change: κ_all and `number_class`, which is computed on κ_all (D60). The network report's committed definitions and scores are preregistered, so leave them as they are. Note that its `attested` variant, which is nearly this rule, changes none of its 39 scores.

## Done means

- The rule is implemented once and used everywhere thresholds are applied.
- There is a test with a synthetic splice: a weak narrator who is the only witness to a link between two trusted narrators. The test must fail under the old rule.
- 319 in the fixture gives κ = 1 at `saduq_up` and `thiqa_up`.
- A DECISIONS entry gives the alternatives.
- A section in `reports/audit.md` covers the full corpus before and after:
  - at each threshold, how many reports' κ falls and by how much, split by report size;
  - how many reports drop to a single trusted line;
  - the largest drops;
  - every published number in the README, reports or site text that moves.
- The site size is checked against the cap (D105).
- `make ci` passes. Open a PR. Commits are authored as Haseeb Chaudhry <haseeb@crescentintel.com>, with no Co-Authored-By or session trailers.
