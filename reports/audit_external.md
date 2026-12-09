# External chain audit

## Al-Mizzī and the six books

The witness is Shamela 11385, edited by ʿAbd al-Ṣamad Sharaf al-Dīn, second edition (al-Maktab al-Islāmī and al-Dār al-Qayyima, 1403 AH / 1983). The MCP title and edition searches returned this edition. The source file preserves the body of all 28,767 pages with Shamela citations. [Edition record](https://shamela.ws/book/11385/1).

The parser found 19,863 numbered entries and mapped an occurrence from 12,938 / 16,605 (77.9%) of the entries naming an in-scope book. An entry can name several books, chapters or routes.

| Book | Index occurrences mapped | Corpus records mapped | Index occurrences unmapped | Corpus records unmapped |
| --- | --- | --- | --- | --- |
| al-Bukhārī | 3,616 / 5,562 (65.0%) | 2,846 / 7,031 (40.5%) | 1,946 | 4,185 |
| Muslim | 3,601 / 5,615 (64.1%) | 3,058 / 5,367 (57.0%) | 2,014 | 2,309 |
| al-Tirmidhī | 2,674 / 4,097 (65.3%) | 2,518 / 3,924 (64.2%) | 1,423 | 1,406 |
| Abū Dāwūd | 3,677 / 5,425 (67.8%) | 3,349 / 4,592 (72.9%) | 1,748 | 1,243 |
| al-Nasāʾī | 2,472 / 4,634 (53.3%) | 2,235 / 5,691 (39.3%) | 2,162 | 3,456 |
| Ibn Mājah | 2,924 / 4,350 (67.2%) | 2,758 / 4,340 (63.5%) | 1,426 | 1,582 |

The map uses the named book, wording, written chain names and available topic evidence. The collection records do not carry al-Mizzī's chapter numbers. The receipts retain his chapter and location. Additions and the erroneous routes he quotes are outside the coverage denominators.

The mapping bar **did not pass**. The accepted-occurrence sample supports 159 / 180 (88.3%) matches. 20 were wrong and 1 unclear. The map covers 18,964 / 29,683 (63.9%) of index occurrences and 16,764 / 30,945 (54.2%) of corpus records. The agreement figures apply to the mapped routes. See [the occurrence judgments](../audit/mizzi_mapping_review.jsonl) for the individual evidence.

### Link and chain agreement

Among 18,397 candidate routes, 10,403 came from incompletely parsed occurrences. Another 779 mapped occurrences yielded no parsed route. The categories below are produced by the comparator. Only the cited cases in the maintainer report have been verified as source errors.

Strict agreement includes unconfirmed positions in the denominator. Adjudicable agreement excludes those positions. Exact agreement requires a complete route and agreement at every position. A route appears in a generation or frequency row when it includes a link in that stratum. Frequency bands use the source narrator's chain frequency field, with 0–99, 100–999, and 1,000 or more. Brackets give 95% report-cluster bootstrap intervals.

| Stratum | Strict links | Adjudicable links | Exact routes |
| --- | --- | --- | --- |
| All | 18.6% [18.3%, 18.9%] (21,217/113,947) | 78.4% [77.2%, 79.5%] (21,217/27,053) | 0.4% [0.3%, 0.5%] (68/18,397) |
| al-Bukhārī | 11.6% [11.0%, 12.2%] (2,201/18,967) | 61.3% [58.4%, 64.6%] (2,201/3,592) | 0.1% [0.0%, 0.2%] (3/3,475) |
| Muslim | 17.7% [17.1%, 18.4%] (4,363/24,588) | 69.9% [67.4%, 72.6%] (4,363/6,243) | 0.3% [0.1%, 0.5%] (11/3,478) |
| al-Tirmidhī | 23.4% [22.6%, 24.2%] (3,500/14,975) | 88.8% [87.1%, 90.8%] (3,500/3,940) | 0.5% [0.3%, 0.8%] (14/2,573) |
| Abū Dāwūd | 19.8% [19.1%, 20.4%] (4,222/21,369) | 86.5% [84.4%, 88.4%] (4,222/4,883) | 0.3% [0.2%, 0.5%] (12/3,528) |
| al-Nasāʾī | 16.1% [15.3%, 16.9%] (2,759/17,094) | 78.4% [75.3%, 81.4%] (2,759/3,521) | 0.4% [0.1%, 0.7%] (9/2,436) |
| Ibn Mājah | 24.6% [23.8%, 25.5%] (4,172/16,954) | 85.6% [83.7%, 87.5%] (4,172/4,874) | 0.7% [0.4%, 1.0%] (19/2,907) |
| Frequent narrator | 13.4% [13.0%, 13.8%] (5,223/39,018) | 89.7% [88.7%, 90.6%] (5,223/5,822) | 0.3% [0.2%, 0.4%] (53/16,561) |
| Intermediate narrator | 24.3% [23.7%, 24.8%] (10,232/42,177) | 91.1% [90.3%, 91.8%] (10,232/11,234) | 0.4% [0.3%, 0.5%] (66/16,984) |
| Uncommon narrator | 17.6% [17.0%, 18.1%] (5,762/32,752) | 57.6% [55.7%, 59.5%] (5,762/9,997) | 0.4% [0.3%, 0.5%] (49/12,428) |
| Generation missing | 0.0% [0.0%, 0.0%] (0/14,130) | 0.0% [0.0%, 0.0%] (0/3,750) | 0.0% [0.0%, 0.0%] (0/4,507) |
| Generation 1 | 15.8% [15.2%, 16.5%] (2,884/18,245) | 91.4% [90.2%, 92.5%] (2,884/3,156) | 0.4% [0.3%, 0.5%] (67/17,227) |
| Generation 2 | 25.2% [23.5%, 26.9%] (826/3,281) | 90.9% [88.9%, 92.5%] (826/909) | 0.2% [0.0%, 0.3%] (5/3,127) |
| Generation 3 | 19.0% [18.2%, 19.8%] (2,421/12,737) | 90.9% [89.8%, 92.0%] (2,421/2,662) | 0.2% [0.2%, 0.3%] (29/11,615) |
| Generation 4 | 22.7% [21.6%, 23.9%] (1,570/6,917) | 92.4% [90.8%, 93.6%] (1,570/1,700) | 0.5% [0.4%, 0.7%] (35/6,536) |
| Generation 5 | 17.7% [16.7%, 18.8%] (1,230/6,931) | 91.1% [89.4%, 92.7%] (1,230/1,350) | 0.3% [0.1%, 0.4%] (17/6,206) |
| Generation 6 | 28.6% [27.4%, 29.8%] (1,714/6,001) | 91.2% [89.7%, 92.5%] (1,714/1,879) | 0.5% [0.3%, 0.7%] (25/5,478) |
| Generation 7 | 18.4% [17.6%, 19.3%] (1,814/9,851) | 91.3% [89.9%, 92.6%] (1,814/1,987) | 0.2% [0.1%, 0.3%] (20/9,329) |
| Generation 8 | 26.7% [25.7%, 27.7%] (2,198/8,228) | 90.7% [89.4%, 91.8%] (2,198/2,423) | 0.6% [0.4%, 0.7%] (43/7,817) |
| Generation 9 | 18.2% [17.4%, 18.9%] (1,856/10,217) | 88.8% [87.4%, 90.2%] (1,856/2,090) | 0.2% [0.1%, 0.3%] (22/9,765) |
| Generation 10 | 26.8% [26.1%, 27.6%] (4,154/15,473) | 92.1% [91.2%, 93.0%] (4,154/4,508) | 0.4% [0.3%, 0.5%] (53/14,245) |
| Generation 11 | 29.6% [27.4%, 31.8%] (532/1,800) | 90.2% [87.9%, 92.3%] (532/590) | 0.5% [0.2%, 0.8%] (8/1,755) |
| Generation 12 | 16.7% [9.5%, 24.5%] (18/108) | 48.6% [31.2%, 66.7%] (18/37) | 0.0% [0.0%, 0.0%] (0/108) |
| Generation 13 | 0.0% [0.0%, 0.0%] (0/8) | 0.0% [0.0%, 0.0%] (0/5) | 0.0% [0.0%, 0.0%] (0/8) |
| Generation 14 | 0.0% [0.0%, 0.0%] (0/3) | 0.0% [0.0%, 0.0%] (0/3) | 0.0% [0.0%, 0.0%] (0/3) |
| Generation 16 | 0.0% [0.0%, 0.0%] (0/4) | 0.0% [0.0%, 0.0%] (0/1) | 0.0% [0.0%, 0.0%] (0/4) |
| Generation 20 | 0.0% [0.0%, 0.0%] (0/1) | 0.0% [0.0%, 0.0%] (0/1) | 0.0% [0.0%, 0.0%] (0/1) |
| Generation 21 | 0.0% [0.0%, 0.0%] (0/7) | 0.0% [0.0%, 0.0%] (0/2) | 0.0% [0.0%, 0.0%] (0/7) |
| Generation 23 | 0.0% [0.0%, 0.0%] (0/1) | — | 0.0% [0.0%, 0.0%] (0/1) |
| Generation 28 | 0.0% [0.0%, 0.0%] (0/3) | — | 0.0% [0.0%, 0.0%] (0/2) |
| Generation 30 | 0.0% [0.0%, 0.0%] (0/1) | — | 0.0% [0.0%, 0.0%] (0/1) |

| Provisional link classification | Positions |
| --- | --- |
| compatible unconfirmed | 86,894 |
| different person | 476 |
| extra in corpus | 430 |
| missing in corpus | 4,930 |
| same person | 21,217 |

The heading and lineage fixes changed the development comparison on this same source. The [before/after table](audit_comparison_before_after.csv) records the affected counts, rates and intervals.

### Repeated differences and bundle impact

Repeated candidate differences and their occurrence citations are in the [maintainer report](audit_upstream.md). The occurrences and proposed identities need separate checking.

The scratch run included 6 report bundles with 13 documented chain replacements. 10 replacements independently corroborate earlier homonym findings in supplemental collections. The five documented omissions in the maintainer report have no source meaning-group ID or existing bundle to recompute.

| Result | Reports that changed |
| --- | --- |
| Bundle edges | 6 |
| κ at any threshold | 0 |
| Cut vertices | 3 |
| Common link | 1 |

| Report | Edges | κ (all) | Cut vertices | Common link |
| --- | --- | --- | --- | --- |
| 276 | 999 → 997 (+0 / −2) | 9 → 9 | ∅ → ∅ | r4883, r5913, r9770 → r4883, r5913, r9770 |
| 319 | 976 → 974 (+0 / −2) | 4 → 4 | ∅ → ∅ | r5913 → r5913 |
| 1041 | 307 → 305 (+0 / −2) | 3 → 3 | ∅ → ∅ | r4396, r4980, r5360 → r4396, r4980, r5360 |
| 2852 | 114 → 112 (+0 / −2) | 1 → 1 | r4396, r181 → r4396, r181, r5866 | r181 → r5866 |
| 3193 | 104 → 103 (+1 / −2) | 1 → 1 | r4396, r3280 → r4396, r3280, r530 | r530 → r530 |
| 9877 | 42 → 41 (+1 / −2) | 1 → 1 | r3476, r4492, r6262 → r3476, r4492, r6262, r40199 | r23051 → r23051 |

## Supplemental chains

The holdout draws up to 512 records per source collection kind. The observed links and compiler teachers exclude each selected record and any other record in its meaning group. The decoder sees raw Arabic and available text boundaries. It receives neither held-out narrator spans nor held-out chain IDs.

High-confidence link precision was **88.1%**, 38,082/43,208 links across 8,293 records with a high-confidence prediction. The one-sided 95% lower bound was 86.8%. The 95% precision bar **failed**. The preregistered exclusions withheld 289,198 training records.

Precision measures agreement among assigned links. Recall uses all named reference positions, so the high- and medium-confidence recall figures add to overall recall. Exact means the multiset of entire ordered chains agrees. Record confidence is the lowest confidence among its routes. The combined row describes the stratified sample, giving smaller genres more representation than their corpus share. Brackets are record-bootstrap intervals. The high-precision lower bound is one-sided.

| Kind of collection | Confidence | Link precision | Link recall | Exact records |
| --- | --- | --- | --- | --- |
| صحاح ومستخرجات | all | 85.0% [83.2%, 87.0%] (2,984/3,510) | 55.0% [51.7%, 58.1%] (2,984/5,430) | 9.4% [7.0%, 11.9%] (48/512) |
| صحاح ومستخرجات | high | 88.5% [87.0%, 90.3%] (2,743/3,099) | 50.5% [47.4%, 53.6%] (2,743/5,430) | 53.2% [41.8%, 63.3%] (42/79) |
| صحاح ومستخرجات | medium | 58.6% [53.7%, 63.8%] (241/411) | 4.4% [3.8%, 5.2%] (241/5,430) | 20.7% [6.9%, 34.5%] (6/29) |
| صحاح ومستخرجات | unresolved | — | 0.0% [0.0%, 0.0%] (0/5,430) | 0.0% [0.0%, 0.0%] (0/404) |
| فقه | all | 84.5% [77.7%, 89.1%] (2,959/3,502) | 59.6% [56.6%, 62.9%] (2,959/4,965) | 11.9% [9.4%, 14.8%] (61/512) |
| فقه | high | 87.3% [81.0%, 92.0%] (2,754/3,154) | 55.5% [52.4%, 58.7%] (2,754/4,965) | 48.0% [39.0%, 58.0%] (48/100) |
| فقه | medium | 58.9% [52.4%, 65.3%] (205/348) | 4.1% [3.5%, 4.8%] (205/4,965) | 43.3% [26.7%, 60.0%] (13/30) |
| فقه | unresolved | — | 0.0% [0.0%, 0.0%] (0/4,965) | 0.0% [0.0%, 0.0%] (0/382) |
| تفسير قرآن | all | 86.0% [84.1%, 87.8%] (2,156/2,507) | 61.1% [57.8%, 64.3%] (2,156/3,529) | 12.3% [9.6%, 15.4%] (63/512) |
| تفسير قرآن | high | 90.9% [89.5%, 92.3%] (1,987/2,186) | 56.3% [53.0%, 59.4%] (1,987/3,529) | 54.1% [43.9%, 63.3%] (53/98) |
| تفسير قرآن | medium | 52.6% [46.3%, 59.0%] (169/321) | 4.8% [4.0%, 5.7%] (169/3,529) | 27.0% [13.5%, 40.5%] (10/37) |
| تفسير قرآن | unresolved | — | 0.0% [0.0%, 0.0%] (0/3,529) | 0.0% [0.0%, 0.0%] (0/377) |
| علوم قرآن | all | 86.8% [85.2%, 88.5%] (2,478/2,854) | 57.3% [54.7%, 60.0%] (2,478/4,325) | 8.6% [6.2%, 11.1%] (44/512) |
| علوم قرآن | high | 90.9% [89.7%, 92.4%] (2,313/2,545) | 53.5% [50.9%, 56.1%] (2,313/4,325) | 48.1% [36.7%, 59.5%] (38/79) |
| علوم قرآن | medium | 53.4% [46.6%, 59.9%] (165/309) | 3.8% [3.1%, 4.5%] (165/4,325) | 17.6% [5.9%, 32.4%] (6/34) |
| علوم قرآن | unresolved | — | 0.0% [0.0%, 0.0%] (0/4,325) | 0.0% [0.0%, 0.0%] (0/399) |
| سيرة وشمائل | all | 84.1% [80.9%, 86.7%] (2,877/3,420) | 55.9% [53.0%, 58.5%] (2,877/5,144) | 4.3% [2.5%, 6.1%] (22/512) |
| سيرة وشمائل | high | 87.6% [85.1%, 90.0%] (2,683/3,063) | 52.2% [49.2%, 54.7%] (2,683/5,144) | 32.6% [19.6%, 47.8%] (15/46) |
| سيرة وشمائل | medium | 54.3% [48.6%, 61.1%] (194/357) | 3.8% [3.2%, 4.4%] (194/5,144) | 28.0% [8.0%, 48.0%] (7/25) |
| سيرة وشمائل | unresolved | — | 0.0% [0.0%, 0.0%] (0/5,144) | 0.0% [0.0%, 0.0%] (0/441) |
| تراجم وتواريخ | all | 81.8% [79.4%, 84.1%] (2,690/3,288) | 31.0% [22.3%, 41.6%] (2,690/8,684) | 7.2% [5.1%, 9.6%] (37/512) |
| تراجم وتواريخ | high | 86.8% [84.8%, 89.1%] (2,495/2,875) | 28.7% [20.7%, 38.5%] (2,495/8,684) | 60.9% [45.7%, 76.1%] (28/46) |
| تراجم وتواريخ | medium | 47.2% [42.1%, 52.0%] (195/413) | 2.2% [1.6%, 3.2%] (195/8,684) | 33.3% [18.5%, 51.9%] (9/27) |
| تراجم وتواريخ | unresolved | — | 0.0% [0.0%, 0.0%] (0/8,684) | 0.0% [0.0%, 0.0%] (0/439) |
| مناقب الصحابة | all | 78.5% [76.4%, 80.8%] (2,259/2,876) | 58.3% [55.2%, 61.3%] (2,259/3,878) | 10.5% [8.0%, 13.3%] (54/512) |
| مناقب الصحابة | high | 82.3% [80.4%, 84.3%] (2,088/2,538) | 53.8% [50.8%, 56.7%] (2,088/3,878) | 52.8% [41.7%, 65.3%] (38/72) |
| مناقب الصحابة | medium | 50.6% [45.0%, 56.7%] (171/338) | 4.4% [3.7%, 5.1%] (171/3,878) | 39.0% [24.4%, 53.7%] (16/41) |
| مناقب الصحابة | unresolved | — | 0.0% [0.0%, 0.0%] (0/3,878) | 0.0% [0.0%, 0.0%] (0/399) |
| زهد ورقائق | all | 86.6% [85.0%, 88.2%] (2,125/2,454) | 60.2% [57.5%, 62.9%] (2,125/3,528) | 14.3% [11.3%, 17.4%] (73/512) |
| زهد ورقائق | high | 90.8% [89.5%, 92.3%] (1,988/2,190) | 56.3% [53.7%, 59.1%] (1,988/3,528) | 68.5% [58.4%, 78.7%] (61/89) |
| زهد ورقائق | medium | 51.9% [46.0%, 58.0%] (137/264) | 3.9% [3.3%, 4.6%] (137/3,528) | 24.0% [12.0%, 36.0%] (12/50) |
| زهد ورقائق | unresolved | — | 0.0% [0.0%, 0.0%] (0/3,528) | 0.0% [0.0%, 0.0%] (0/373) |
| أخلاق | all | 87.6% [85.9%, 89.2%] (2,250/2,569) | 56.8% [54.3%, 59.6%] (2,250/3,958) | 14.1% [11.1%, 17.4%] (72/512) |
| أخلاق | high | 92.1% [90.9%, 93.6%] (2,080/2,258) | 52.6% [50.0%, 55.3%] (2,080/3,958) | 70.1% [59.7%, 79.2%] (54/77) |
| أخلاق | medium | 54.7% [48.3%, 61.4%] (170/311) | 4.3% [3.6%, 5.0%] (170/3,958) | 41.9% [27.9%, 58.1%] (18/43) |
| أخلاق | unresolved | — | 0.0% [0.0%, 0.0%] (0/3,958) | 0.0% [0.0%, 0.0%] (0/392) |
| سنن وموطآت | all | 84.5% [82.5%, 86.6%] (2,657/3,145) | 51.5% [45.6%, 57.3%] (2,657/5,164) | 9.2% [6.8%, 11.7%] (47/512) |
| سنن وموطآت | high | 89.4% [87.9%, 91.1%] (2,473/2,767) | 47.9% [42.1%, 53.7%] (2,473/5,164) | 60.0% [48.6%, 71.4%] (42/70) |
| سنن وموطآت | medium | 48.7% [42.5%, 55.1%] (184/378) | 3.6% [3.0%, 4.2%] (184/5,164) | 18.5% [7.4%, 33.3%] (5/27) |
| سنن وموطآت | unresolved | — | 0.0% [0.0%, 0.0%] (0/5,164) | 0.0% [0.0%, 0.0%] (0/415) |
| مسانيد | all | 84.2% [82.3%, 86.2%] (1,967/2,335) | 62.6% [59.9%, 65.4%] (1,967/3,141) | 13.7% [10.9%, 16.6%] (70/512) |
| مسانيد | high | 87.1% [85.6%, 88.9%] (1,815/2,084) | 57.8% [55.0%, 60.5%] (1,815/3,141) | 48.6% [39.6%, 57.7%] (54/111) |
| مسانيد | medium | 60.6% [53.6%, 66.7%] (152/251) | 4.8% [4.1%, 5.6%] (152/3,141) | 29.6% [18.5%, 42.6%] (16/54) |
| مسانيد | unresolved | — | 0.0% [0.0%, 0.0%] (0/3,141) | 0.0% [0.0%, 0.0%] (0/347) |
| مصنفات وجوامع | all | 87.4% [85.5%, 89.1%] (1,483/1,696) | 70.2% [67.5%, 72.8%] (1,483/2,114) | 28.1% [24.0%, 31.8%] (144/512) |
| مصنفات وجوامع | high | 90.9% [89.6%, 92.3%] (1,372/1,510) | 64.9% [62.2%, 67.7%] (1,372/2,114) | 71.3% [64.9%, 78.2%] (124/174) |
| مصنفات وجوامع | medium | 59.7% [51.7%, 67.1%] (111/186) | 5.3% [4.3%, 6.2%] (111/2,114) | 34.5% [22.4%, 46.6%] (20/58) |
| مصنفات وجوامع | unresolved | — | 0.0% [0.0%, 0.0%] (0/2,114) | 0.0% [0.0%, 0.0%] (0/280) |
| معاجم ومشيخات | all | 88.4% [87.0%, 89.8%] (2,551/2,885) | 58.8% [55.5%, 62.3%] (2,551/4,338) | 9.4% [6.8%, 12.1%] (48/512) |
| معاجم ومشيخات | high | 92.2% [91.3%, 93.4%] (2,399/2,601) | 55.3% [52.1%, 58.7%] (2,399/4,338) | 58.9% [47.9%, 71.2%] (43/73) |
| معاجم ومشيخات | medium | 53.5% [47.3%, 60.3%] (152/284) | 3.5% [2.9%, 4.2%] (152/4,338) | 15.2% [3.0%, 30.3%] (5/33) |
| معاجم ومشيخات | unresolved | — | 0.0% [0.0%, 0.0%] (0/4,338) | 0.0% [0.0%, 0.0%] (0/406) |
| أجزاء وفوائد | all | 84.1% [81.5%, 86.5%] (2,235/2,656) | 50.8% [45.7%, 56.1%] (2,235/4,401) | 9.8% [7.2%, 12.3%] (50/512) |
| أجزاء وفوائد | high | 88.6% [86.6%, 90.7%] (2,061/2,327) | 46.8% [42.1%, 51.8%] (2,061/4,401) | 61.0% [47.5%, 72.9%] (36/59) |
| أجزاء وفوائد | medium | 52.9% [46.8%, 59.3%] (174/329) | 4.0% [3.3%, 4.7%] (174/4,401) | 35.0% [20.0%, 50.0%] (14/40) |
| أجزاء وفوائد | unresolved | — | 0.0% [0.0%, 0.0%] (0/4,401) | 0.0% [0.0%, 0.0%] (0/413) |
| أمالي | all | 84.2% [82.3%, 85.9%] (2,129/2,529) | 51.1% [48.1%, 54.1%] (2,129/4,170) | 3.3% [2.0%, 4.9%] (17/512) |
| أمالي | high | 89.6% [88.1%, 91.2%] (1,965/2,193) | 47.1% [44.4%, 50.0%] (1,965/4,170) | 60.0% [40.0%, 80.0%] (15/25) |
| أمالي | medium | 48.8% [42.8%, 54.9%] (164/336) | 3.9% [3.3%, 4.7%] (164/4,170) | 12.5% [0.0%, 31.2%] (2/16) |
| أمالي | unresolved | — | 0.0% [0.0%, 0.0%] (0/4,170) | 0.0% [0.0%, 0.0%] (0/471) |
| علوم الحديث | all | 73.6% [58.8%, 85.7%] (2,420/3,290) | 50.5% [46.9%, 54.0%] (2,420/4,793) | 7.4% [5.1%, 9.8%] (38/512) |
| علوم الحديث | high | 78.6% [64.3%, 90.5%] (2,220/2,824) | 46.3% [42.8%, 49.5%] (2,220/4,793) | 61.7% [46.8%, 74.5%] (29/47) |
| علوم الحديث | medium | 42.9% [32.9%, 54.2%] (200/466) | 4.2% [3.5%, 4.9%] (200/4,793) | 22.5% [10.0%, 37.5%] (9/40) |
| علوم الحديث | unresolved | — | 0.0% [0.0%, 0.0%] (0/4,793) | 0.0% [0.0%, 0.0%] (0/425) |
| عقيدة | all | 83.4% [80.9%, 85.5%] (2,840/3,407) | 48.5% [45.7%, 51.5%] (2,840/5,860) | 3.7% [2.1%, 5.3%] (19/512) |
| عقيدة | high | 88.4% [86.3%, 90.5%] (2,646/2,994) | 45.2% [42.6%, 48.1%] (2,646/5,860) | 51.5% [36.3%, 69.7%] (17/33) |
| عقيدة | medium | 47.0% [41.5%, 52.4%] (194/413) | 3.3% [2.8%, 3.9%] (194/5,860) | 10.0% [0.0%, 25.0%] (2/20) |
| عقيدة | unresolved | — | 0.0% [0.0%, 0.0%] (0/5,860) | 0.0% [0.0%, 0.0%] (0/459) |
| All sampled kinds | all | 83.9% [82.3%, 85.1%] (41,060/48,923) | 53.0% [50.8%, 54.8%] (41,060/77,422) | 10.4% [9.8%, 11.1%] (907/8,704) |
| All sampled kinds | high | 88.1% [86.8%, 89.2%] (38,082/43,208) | 49.2% [47.1%, 50.9%] (38,082/77,422) | 57.7% [55.1%, 60.4%] (737/1,278) |
| All sampled kinds | medium | 52.1% [50.2%, 53.9%] (2,978/5,715) | 3.8% [3.6%, 4.0%] (2,978/77,422) | 28.1% [24.5%, 31.8%] (170/604) |
| All sampled kinds | unresolved | — | 0.0% [0.0%, 0.0%] (0/77,422) | 0.0% [0.0%, 0.0%] (0/6,822) |

For holdout routes mapped to al-Mizzī, strict link agreement is 28.9% [25.4%, 32.3%] (352/1,218) and exact route agreement is 0.5% [0.0%, 1.6%] (1/191). This check inherits the occurrence map's limits.

### Corpus coverage and unresolved mentions

| Scope | Represented records | At least one extracted route | At least one named identity | At least one fully named route |
| --- | --- | --- | --- | --- |
| no source chain | 312,422 | 306,466 | 281,237 | 90,185 |
| text unaligned | 3,356 | 3,338 | 3,236 | 1,278 |

The chain file contains 390,249 rows, including 5,974 with zero extracted names. Of 1,813,446 parsed positions, 682,637 identities remain unresolved. Unnamed transmitters, short shared names, uncorroborated relatives and weak route evidence can all leave a name unresolved. The file retains the unresolved text and offsets.

| Chain form | Extracted routes |
| --- | --- |
| disconnected | 268,625 |
| raised to prophet | 1,994 |
| stopped at companion | 47,639 |
| stopped at successor | 66,017 |

| D132 attribution | Versions |
| --- | --- |
| designated | 1,022 |
| meeting | 17,679 |
| no chain | 8,022 |
| no common | 6,688 |
| single | 323,841 |

The high-confidence label describes the decoder's score margin. The measured error rate limits use of the supplemental layer to proposals that still need source checking. The committed network and 3b results use the original files.

## Two-family review

The trace sample cycles across collection kind, bundle size (records with structured chains) and the earliest attestation's compiler era. The Codex pass combines direct readings of Arabic examples with reproducible checks of provenance, flow, cut vertices, attribution and 3b node calculations. Unclear means the evidence did not settle the step. A trace without a testable 3b node cannot establish a statistical declaration.

| Packets | Items | Correct | Incorrect | Unclear |
| --- | --- | --- | --- | --- |
| list | 269 | 5 | 0 | 264 |
| mudallis | 60 | 5 | 0 | 55 |
| conditional | 353 | 0 | 0 | 353 |

| Packets | Items | Correct | Incorrect | Unclear |
| --- | --- | --- | --- | --- |
| raw record | 300 | 300 | 0 | 0 |
| chains | 300 | 282 | 0 | 18 |
| narrators | 300 | 0 | 0 | 300 |
| bundle | 300 | 152 | 0 | 148 |
| network measures | 300 | 138 | 0 | 162 |
| text attribution | 300 | 292 | 0 | 8 |
| node verdict | 300 | 40 | 0 | 260 |

Run [the judging prompt](../prompts/review_claude.md) in Claude without showing it the Codex answers. After it writes its pass, run [the adjudication prompt](../prompts/review_compare.md) in a fresh Claude session. The manifest and Codex judgments are in the audit/review directory.

The independent Claude and adjudication runs are pending. The active confirmations and official mutawātir results are therefore identical before and after this PR. The scratch comparison exercises the pipeline on Codex proposals without adopting them.

| Classical list outcome | Before | After in scratch |
| --- | --- | --- |
| below threshold in this data | 33 | 35 |
| unmatched | 269 | 263 |
| wording | 117 | 121 |

## What this means for the project's numbers

The six-book comparison tells us about the occurrences the audit could locate in both witnesses. Coverage and manually checked mapping precision both fell below the registered bars. Most mapped links were also unresolved by the independent name check. A wrong occurrence, parallel book route or unresolved name can lower apparent agreement. The exact-route rate measures how much the audit can establish, rather than estimating the corpus's overall error rate. The new layer preserves the chain text for unparsed material. Its measured error rate is too high to treat inferred identities as settled.
