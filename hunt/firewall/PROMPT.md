What crossed the wall
One Neon session, in its own worktree, working in the itibar repo. Branch firewall-map, started from the branch open-hunt. Everything you write goes in hunt/firewall/.
What this is
A hadith is a report of something the Prophet Muhammad said or did, with the names of everyone who passed it on. itibar is my open study of all of it: 577,024 chains, 49,844 people, 425 books. It's a game of telephone that ran for centuries, and every player wrote down who he heard it from. The two unknowns are what a message loses each time it's passed on, and whether the log of names is true.
Early on, Muslims split into communities that stopped trusting each other's chains: Sunnis, Shīʿīs, Ibāḍīs, Zaydīs. If two of them still have the same report in the same words, there are only two ways that can happen. Either it was there before the split, or it was carried across later. Each answer matters. The first gives us a look at a time no surviving book reaches. The second shows us borrowing that the chains don't mention.
The first hunt found one case, in the main hadith book of the Ibāḍīs. This session finds the rest.
Read first
hunt/PROMPT.md (what the data is and where), then hunt/FINDS.md, hunt/NOTEBOOK.md and hunt/NEXT.md from the first hunt. The code there works, so reuse it. Its big files are in /Users/hasee/.gemini/antigravity/worktrees/itibar/open-hunt/hunt/local/. Read them there, and note that hunt/lib/vault.py has that path written into it.
The first hunt was checked afterwards. Some of its claims don't hold as written, so don't build on them:
The freeze is real. The straight line isn't proven. The ±0.14% ranges treat 418,113 pairs as if they were independent, but each text sits in many pairs. Redrawing whole themes gives ranges of about ±1 point. A separate calculation found the loss flat at 8 to 10% per hand-over for teachers who died up to 160 AH, then 4.8% (160–180), 1.9% (180–200) and 0.4% (200–220). So "linear for 140 years" and "exactly zero at 240" are both open.
"The chains beat the oracle" isn't a fair race. The winner reads ten earlier texts and the oracle reads one. Nobody ran ten shuffled texts. In a rough version (bits per word): one text by chain 6.67, the best single text 5.62, ten random texts from the same theme and companion 5.58, ten by chain 4.91. Chains do help, but most of that win was having ten texts.
The ghosts are gone. Once you have ten relatives by chain, being shown the best text in the whole corpus saves almost nothing (4.91 to 4.90).
Accused narrators stand out as a group, not one text at a time. Pick an accused man's text and a trusted man's from the same theme, period and length, and the odder one is the accused man's 58% of the time. A coin gives 50%.
"24 papyri" is 28 usable reports on real papyri. The rest are booklets known from later manuscripts.
What Find 1 needs before anyone sees it
The overlap itself was checked again and it's real. Of 452 texts in Musnad al-Rabīʿ that share a theme with the Muwaṭṭaʾ, 31% are nearly word for word. The best example is no. 10. Abū Hurayra walks with the Prophet, hears a man reciting, wants to run and tell him the good news, but is afraid of missing lunch. He picks lunch, and when he goes back the man is gone. Mālik has the same story in almost the same words, through completely different people.
But it isn't new that they overlap, and FINDS.md misses the closest work:
Agostino Cilardo (2017, "Musnad al-Imām al-Rabīʿ: Preliminary remarks about its authenticity") already argues that its chains were adapted from Sunni ones.
Yassine Brik (2021, in the journal al-Miʿyār) counted 330 hadiths shared by the Muwaṭṭaʾ and the Musnad. He reads it the opposite way, as the hard core of the oldest hadith.
Saʿd al-Ḥumayyid wrote a critical study in Arabic, and Ibāḍī scholars have answered these charges. Find what they say.
So the claim to settle is which way it went: copied from the Muwaṭṭaʾ, or both from older Medinan stock? Most of what you need is already in the first hunt. The fading curve says how alike two versions should be if they really parted at Jābir b. Zayd (died 93). The match is closer to two transmissions of the Muwaṭṭaʾ than to al-Shaybānī's. Put it together and state the odds each way.
Two small fixes: Abū ʿUbayda is Muslim b. Abī Karīma, not "Muslim b. Ayman". And the locked test of the part after no. 750 rests on 3 texts, so don't lean on it.
The ideas, in the first session's words
Another Neon session ran the first hunt and wrote these when it reviewed its own work. They're quoted, not summed up. Do them as written, then go past them.
Crossing the Shīʿī Firewall: On Find 1, we stopped at the two sectarian books already inside itibar (Musnad al-Rabīʿ and Musnad Zayd). Pulling in public early Imāmī (al-Kāfī) and Ismāʿīlī (Daʿāʾim al-Islām) texts through the exact same pipeline would have turned a striking single-book case study into a complete cross-sectarian map of early Islamic transmission.
A Full 425 × 425 Dark-Matter Adjacency Matrix & Lost-Book Spectral Discovery: Find 1 was a home run, but we only scanned all 425 books against Mālik's Muwaṭṭaʾ after spotting Musnad al-Rabīʿ in the ghost list. We never computed the full all-pairs 425 × 425 non-chain textual affinity matrix (controlling for shared chains and era) to find every hidden book-to-book conduit across the entire corpus — nor ran NMF / spectral factorization on the residual 0.0175 bpw true ghosts + early non-book chains to detect "dark matter" lost 2nd-century books (unrecorded muṣannafāt of Maʿmar, Ibn Jurayj, al-Thawrī, Shuʿba) purely by the coherent gravitational pull they exert on surviving witnesses.
And from hunt/NEXT.md, which has the full version:
Applying the exact same pipeline to public early Imāmī Shīʿī (al-Kāfī of al-Kulaynī, d. 329; Baṣāʾir al-darajāt) and Ismāʿīlī (Daʿāʾim al-Islām of al-Qāḍī al-Nuʿmān, d. 363 — Kumail Rajani's Qum vs Qayrawān firewall!) texts would map every cross-sectarian bridge in early Islam, AND test whether Musnad al-Rabīʿ's non-Muwaṭṭaʾ Part III (no > 750, where P≥0.80 = 23.1% against non-Muwaṭṭaʾ books!) has a second specific source.
Do the Shīʿī books first. That's the bigger prize.
Notes from the check. Use them or beat them.
Start with a case where the answer is known. Rajani found 23 reports word for word in both al-Kāfī and al-Nuʿmān's al-Īḍāḥ, from one man who died around 148. If your method can't find those, it isn't ready.
Same meaning isn't enough. The Qurʾan, proverbs and prayers are shared by everyone. The match has to be in words nobody had to use.
The outside books are your cleanest test. Keep half of each one shut, by a rule you write down first, and open it once.
A quick map of all the book pairs has been run once, counting texts that are nearly word for word in one other book and nowhere else, with no shared person below the companion. The Muwaṭṭaʾ and Musnad al-Rabīʿ came first by a mile: 53 where chance gives less than 1. Next were known digests, like al-Būṣīrī's Itḥāf al-Khiyara, which was built out of other books. So take out the books we know are digests before you look. What's left is where a surprise would be.
Lost books need better fuel than the ghosts. The first hunt's third find says the ghosts are 0.29% of the bits. Look instead for rare wording that several books share when their chains never meet below the companion. Hide a book that survives and see if your method finds it. If it can't find a book we have, it can't find one we lost.
Go big
Everything above is where I'd start. It is not your limit, and I'd be disappointed if you stayed inside it.
Before you settle into the work, spend real time trying to be insanely ambitious. Take what I've described, and what that session described, and massively improve it: ask what the version 100x more ambitious looks like, then build that one. The first session gave itself 7.5 out of 10 for ambition. Go berserk this time. Do whatever the hell you can to find something in here.
Figure out, using weird niche methods wherever they fit, how to get the most information and the most alpha possible out of this data and this approach. You're strong at physics and at machine learning, so use both: derive things from first principles, simulate, train models, build quantitative methods of your own.
Borrow from fields that have nothing to do with this one:
Epidemiology. A disease crosses a closed border. Who carried it, how many times, and from which side?
Ancient DNA. There's Neanderthal in people who never heard of a Neanderthal, and geneticists can date when it got in.
Smuggling and sanctions work. Goods get relabelled at the border. A report that arrives with a new set of names is relabelled goods.
Astronomy. Neptune was found from the way it pulled on Uranus before anybody saw it. That's how you'd find a lost book.
Archaeology. A Roman coin in an Indian field tells you about a trade route nobody wrote down.
Cold War signals work. Two sides that never talk still give away that they share a source.
Ecology of islands, isotope tracing, loanwords, art forgery, reverse image search.
Beat that list. If your ideas end up looking like mine, or like the first session's, you haven't gone far enough. Go a bit crazy with your experiments. Run the ones that will probably fail if the payoff would be big. If you trip over something stranger than what you came for, drop the plan and chase it.
There is no time limit and no step budget. Nothing here is time-boxed. Keep going for as long as you keep finding things that crossed. Don't count rounds. The first hunt went from first commit to last in 45 minutes, and then it listed five bigger ideas it had left on the table. Don't leave any on yours. When something won't give, stay with it, because that's where the undiscovered rule is.
When you think you're finished, write down the ten best things you haven't tried. Then go and try them.
Then try to break it
Be as wild as you like while you're looking. Be brutal once you think you've found something. The wild part only pays if the find survives, so these two rules are the only brakes in here.
Try to kill every find. Shuffle the chains. Plant a forger and see if you catch him. Give the dumb baseline the same advantages as your method. Redraw whole themes for the ranges, not single pairs. Search last for whether somebody already knows.
The vault is still every theme where zlib.crc32(str(group_id).encode()) % 5 == 0. It's shut again. It was opened once, for other claims. Write the claim and what would prove it wrong, commit that, then run it once and log it.
What I want back
In hunt/firewall/: FINDS.md (one to three, best first, each with the strongest reply from a skeptic and from a scholar of the community the book belongs to), NOTEBOOK.md (every idea and result, flops included, updated as you go), NEXT.md, a one-page README.md for someone who has never studied hadith, and the code with one command that rebuilds it. The picture I'd want is a map of the communities, with what crossed between them, when, and which way.
Rules
The machine doesn't judge. Never call a hadith authentic, weak or fabricated in your own words, and don't rate the companions.
Every number comes from a script, with the count behind it. Say which are counted and which come out of a model. Never invent a citation.
Bulk work in code, not in model calls. No second-reader or referee pass.
This Mac's GPU, at most four workers. Read ~/dev/itibar, never write to it.
Public sources only. No new accounts, no paywalls, no contacting anyone.
Commit often as Haseeb Chaudhry haseeb@alkindus.co, with no AI attribution lines.
Work in a PR. Push after your first commit and open a draft PR from firewall-map into open-hunt, not main, so it shows only your work. Push as you go, so I can follow along. Keep the description current and in plain English: what you've found, what died, what you're on now. Mark it ready when you're done, and don't merge it. The repo's checks run on every push. If one fails on your hunt code, note it and keep hunting.
These are sacred books to the people who use them. Say what the words show and what they can't, and never mock or score-settle.
Keep downloaded texts in hunt/local/, out of git, and write down where each one came from and its licence. OpenITI on GitHub is a good first place to look.
Save this prompt as hunt/firewall/PROMPT.md in your first commit.
