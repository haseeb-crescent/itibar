# Agreement on the final ʿilal labels

All 7,898 cases have a final label. Code copied 4,502 cases (57.0%). Blinded readers adjudicated 3,396 cases (43.0%) in 48 batches using GPT-6.2 Sol at medium reasoning. When this chat reached its reader limit, eight readers’ existing batches were extended. Each reader handled only the additional cases and ran the gate on the enlarged batch. All final rows passed the quote gate.

| Work | Copied | Read | Total |
| --- | ---: | ---: | ---: |
| Ibn Abī Ḥātim, ʿIlal al-ḥadīth | 1,946 | 894 | 2,840 |
| al-Tirmidhī, al-ʿIlal al-kabīr | 442 | 275 | 717 |
| al-Dāraquṭnī, al-ʿIlal al-wārida | 1,994 | 2,134 | 4,128 |
| al-Dāraquṭnī, al-Tatabbuʿ | 120 | 93 | 213 |

Code compared case kind, dispute and verdict counts, first-verdict fields, first pivot, and version forms. It paired versions by carrier and route overlap and compared preferred versions through that pairing. For a pivot, code normalized the spelling and used matching short and long names when the other names in the two labels showed no ambiguity. It retained compatible form tags from either side and merged the specified lists, using A for the remaining fields.

## Family agreement

The first column of results comes from the committed Claude–Codex comparison. Each result gives the number compared, the share of exact matches or mean overlap for list fields marked Jaccard, and Cohen’s κ when the comparison provides it. The agreement command uses different subsets for different measures, so their counts can differ.

| Field | Claude–Codex | Claude–final | Codex–final |
| --- | --- | --- | --- |
| kind | 7,898 · 98.9% · κ 0.730 | 7,898 · 99.3% · κ 0.834 | 7,898 · 99.6% · κ 0.891 |
| answerers (set) | 7,699 · 97.5% | 7,700 · 98.2% | 7,735 · 98.9% |
| topic | 7,699 · 79.7% · κ 0.784 | 7,700 · 89.4% · κ 0.887 | 7,735 · 90.1% · κ 0.895 |
| companion (skeleton) | 7,699 · 93.3% | 7,700 · 96.2% | 7,735 · 96.9% |
| disputes (1, 2, 3+) | 7,699 · 86.6% · κ 0.738 | 7,700 · 88.4% · κ 0.782 | 7,735 · 94.6% · κ 0.899 |
| pivot of d1 (skeleton) | 6,500 · 82.7% | 6,509 · 89.0% | 6,676 · 91.8% |
| form of matched versions (set) | 15,101 · 41.2% | 15,407 · 47.0% | 16,649 · 41.8% |
| outcome of the first verdict on d1 | 6,135 · 93.4% · κ 0.821 | 6,171 · 95.0% · κ 0.868 | 6,460 · 96.7% · κ 0.917 |
| confidence class | 6,135 · 94.9% · κ 0.882 | 6,171 · 96.1% · κ 0.911 | 6,460 · 97.5% · κ 0.944 |
| concerns the words | 6,135 · 98.3% · κ 0.739 | 6,171 · 98.8% · κ 0.815 | 6,460 · 99.4% · κ 0.917 |
| preferred version (both prefer) | 4,635 · 89.2% | 4,647 · 91.5% | 4,811 · 94.9% |
| carriers (mean Jaccard) | 15,101 · 0.790 | 15,407 · 0.870 | 16,649 · 0.890 |
| defects (mean Jaccard) | 6,135 · 0.773 | 6,171 · 0.830 | 6,460 · 0.920 |
| reasons (mean Jaccard) | 6,135 · 0.834 | 6,171 · 0.895 | 6,460 · 0.916 |
| blamed (mean Jaccard) | 6,135 · 0.909 | 6,171 · 0.958 | 6,460 · 0.946 |

## Choices in the cases read

The field count uses the differences shown to readers, with quotes compared on the Arabic skeleton and structural counts counted once. Each differing field was assigned to the side the reader’s output matched, or to a third reading. The counts precede the mechanical application of the supplemental rules. The case count shows cases whose differing fields all came from one side, cases that drew from both sides, and cases with at least one third reading.

| Blinded choice | Differing fields | Cases |
| --- | ---: | ---: |
| A | 21,884 | 199 |
| B | 21,972 | 199 |
| Both A and B | — | 836 |
| Third reading | 6,620 | 2,162 |
| Total | 50,476 | 3,396 |

| Revealed family | Differing fields taken | Share of fields taken from either family | Entire cases taken |
| --- | ---: | ---: | ---: |
| Claude | 16,027 | 36.5% | 108 |
| Codex | 27,829 | 63.5% | 290 |

Readers chose the Codex label in 63.5% of the differing fields they took from one family. Among cases sent to readers, Claude occupied A in 1,750 and Codex occupied A in 1,646. These choices describe how the blinded readers resolved the recorded differences.

### Seed disclosure

The seed is `78ba210346f0558182584b17a4644751c4a40c64e4bffe8983b848abbbb429cf`. Its SHA-256 digest is `0c7980d5eb51529774f8bc079afdf30703fabc1dd1096e6e7af6d7bab9e92886`, committed in D207 before the batches were prepared. Compute HMAC-SHA-256 with the seed’s ASCII hex characters as the key and the case ID as the message. An even first byte puts Claude in A. An odd first byte puts Codex in A.

## Readings where the contract was silent

| Reading | Copied cases | Read cases | Total |
| --- | ---: | ---: | ---: |
| Read the form from the quoted chain and remove `other` where a specific form fits | 3,499 | 3,117 | 6,616 |
| Use the last shared narrator for an unnamed pivot and give nested disputes a separate ID and parent link | 2,214 | 2,629 | 4,843 |
| Treat «والله أعلم» alone as no verdict and preserve the confidence of judgments it follows | 12 | 208 | 220 |
| Reserve declines for the three expressions in the contract | 7 | 2 | 9 |
| Record abrogation alone as a reason with no judgment on transmission | 2 | 1 | 3 |
| When routes rejoin, use the last shared narrator before the divergence being judged | 0 | 54 | 54 |
| Use the main report in the singular hadith field and retain separable judgments on bundled reports | 0 | 112 | 112 |
| Retain the text defect and judgment when the case describes the condemned passage only | 0 | 6 | 6 |
| Use the note to preserve transmitters who are parallel at one link in a linear route | 0 | 348 | 348 |
| Retain an explicitly adjudicated version whose chain is absent, with its carriers and route empty | 0 | 22 | 22 |
| Use no implied pivot when inverted names and the surrounding chain establish no stable common narrator | 0 | 1 | 1 |
| Treat an expression identifying the familiar route as descriptive unless the critic separately judges it | 2 | 15 | 17 |
| Record unresolved preferences expressed outside the contract’s three declines phrases without a preferred route | 0 | 5 | 5 |

A case can count under more than one reading. For copied cases, the code counted stored form tags it retained or changed, implied pivots or nested disputes, and closing formulas present in the verdict quotes. Counts for the other readings use the relevant copied verdict quotes and the readers’ case flags, including any supplemental rule applied mechanically at import.
