Throw the chains away
One Neon session, in its own worktree, working in the itibar repo. Branch blind-trees, started from the branch open-hunt. Everything you write goes in hunt/trees/, except the corrections in step zero.

What this is
A hadith is a report of something the Prophet Muhammad said or did, with the names of everyone who passed it on. itibar is my open study of all of it: 577,024 chains, 49,844 people, 425 books. It's a game of telephone that ran for centuries, and every player wrote down who he heard it from. The two unknowns are what a message loses each time it's passed on, and whether the log of names is true.
So here is the cleanest test there is. Hide the names. Look only at the words, and work out who must have got it from whom, the way biologists rebuild a virus's family tree from its genes. Then uncover the names and see if the two trees match.
If they match, the chains describe something that really happened. Where they don't, somebody's name is in the wrong place.

Read first
hunt/PROMPT.md (what the data is and where), then hunt/FINDS.md, hunt/NOTEBOOK.md and hunt/NEXT.md from the first hunt. The code there works, so reuse it. Its big files are in /Users/hasee/.gemini/antigravity/worktrees/itibar/open-hunt/hunt/local/. Read them there, and note that hunt/lib/vault.py has that path written into it.
The first hunt was checked afterwards. Some of its claims don't hold as written, so don't build on them:
- The freeze is real. The straight line isn't proven. The ±0.14% ranges treat 418,113 pairs as if they were independent, but each text sits in many pairs. Redrawing whole themes gives ranges of about ±1 point. A separate calculation found the loss flat at 8 to 10% per hand-over for teachers who died up to 160 AH, then 4.8% (160–180), 1.9% (180–200) and 0.4% (200–220). So "linear for 140 years" and "exactly zero at 240" are both open.
- "The chains beat the oracle" isn't a fair race. The winner reads ten earlier texts and the oracle reads one. Nobody ran ten shuffled texts. In a rough version (bits per word): one text by chain 6.67, the best single text 5.62, ten random texts from the same theme and companion 5.58, ten by chain 4.91. Chains do help, but most of that win was having ten texts.
- The ghosts are gone. Once you have ten relatives by chain, being shown the best text in the whole corpus saves almost nothing (4.91 to 4.90).
- Accused narrators stand out as a group, not one text at a time. Pick an accused man's text and a trusted man's from the same theme, period and length, and the odder one is the accused man's 58% of the time. A coin gives 50%.
- "24 papyri" is 28 usable reports on real papyri. The rest are booklets known from later manuscripts.
Step zero: correct hunt/FINDS.md and hunt/README.md with the points above, in one commit, so nobody builds on them. Leave Find 1 alone, because another session has it.

The ideas, in the first session's words
Another Neon session ran the first hunt and wrote these when it reviewed its own work. They're quoted, not summed up. Do them as written, then go past them.
- Blind Phylogenetic Tree Reconstruction (Virus Family Trees — the biggest missed shot): We used the chains to compress the texts, and tested chains locally with ABBA–BABA. We never threw the chains away completely, inferred a blind maximum-likelihood / neighbor-joining / Bayesian coalescent tree purely from the text variants across all 20,745 themes, and measured the Robinson–Foulds / quartet discordance between the blind text tree and the claimed isnād tree.
  Why this is 10× deeper: Our oracle_bpw metric catches loud fabricators who invent weird wording, but a skillful forger who cleanly copies an existing text onto an invented chain has low oracle_bpw and slips right past it! Blind text-tree vs. chain-tree discordance catches silent chain-swappers and back-projections at scale — and produces a topological integrity score for every single narrator, link, and city without using a single critic rating.
- The Actual EKPS Information-Horizon Map of Early Islam: We computed rough electrical-network SNR(u) in Probe D, then got sidetracked into the Companion cluster test. We never combined our exact Seismic Tomography edge loss κ(t_e) with the exact branching topology of each saying to draw the Shannon information horizon map of the corpus: for each of the 20,745 sayings, exactly how many bits of mutual information survive from 100 AH, 70 AH, and 30 AH to the surviving leaves? Knowing cleanly which 20% of sayings sit strictly above the Kesten–Stigum reconstruction threshold and which 80% sit mathematically behind an event horizon would be a genuine landmark result.
- Breaking the Skeptic's Circularity on Find 3: On Find 3, a sharp skeptic will immediately say: "Early critics rated rank 12 narrators as fabricators BECAUSE their texts sounded odd — so finding high oracle_bpw proves critics were consistent, not that chains are real." We didn't go the extra mile to test whether chain-blind surprise + graph topology (hapax_edge, impossible_gap, blind-tree discordance) predicts Answer-Key failures and ʿIlal rulings strictly among narrators whom critics rated completely trustworthy (rank 1–4) — where critic circularity is zero.
Leads 2, 4 and 5 in hunt/NEXT.md belong here too.

A quick pilot says the first one works
Take four versions of a report from the same companion, in books by four different compilers, with no other person in common. Let the words alone split them into two pairs. How often do the chains give the same split? By luck it would be 33%.
fours | words and chains agree
all: 8,556 | 74%
the third where the words speak most clearly: 2,824 | 95%
the pair is joined by a man who died 60–100 AH: 105 | 47% (40–54)
100–125: 488 | 59% (55–64)
125–150: 1,078 | 69% (66–71)
150–175: 1,486 | 77% (75–79)
It was rough: word overlap and nothing cleverer. It also sampled the locked themes, so the vault is no longer clean for the overall rate. It's still clean for anything about single men, links or cities.

Notes from the check. Use them or beat them.
- The integrity score may be harder than you think. In the clearest third, chains with an accused man agreed 94.7% of the time and all-trusted chains 96.4%. That's nearly nothing. Either accused men didn't move texts onto other chains, or the test can't see it. So plant chain-swappers first, of several kinds, and find out how many reports a man needs before you'd catch him.
- One saying is too short to give a good tree. A teacher and his students passed on hundreds of them together. Biologists have the same problem with single genes, and they solve it by finding the one tree that best explains thousands of small ones.
- People heard things from more than one teacher. A pure tree can't show that. The places where a tree fails and a network fits may be the most interesting ones.
- The horizon has a ready-made test. The first hunt's cross-city companion claim collapsed to 50% in the vault. If the horizon map is right, it should say in advance which sayings could have carried that signal and which couldn't. It also leans on the loss before 100 AH, which is the shakiest number we have, so show how the map moves when that number does.
- What a match can't show. It says these texts are related the way the chains say. It doesn't say what happened above the first man they share.
- The papyri and booklets are a test from outside. Drop their texts in without names. Do they land next to the right teacher?

Go big
Everything above is where I'd start. It is not your limit, and I'd be disappointed if you stayed inside it.
Before you settle into the work, spend real time trying to be insanely ambitious. Take what I've described, and what that session described, and massively improve it: ask what the version 100x more ambitious looks like, then build that one. The first session gave itself 7.5 out of 10 for ambition. Go berserk this time. Do whatever the hell you can to find something in here.
Figure out, using weird niche methods wherever they fit, how to get the most information and the most alpha possible out of this data and this approach. You're strong at physics and at machine learning, so use both: derive things from first principles, simulate, train models, build quantitative methods of your own.
Borrow from fields that have nothing to do with this one:
- Virus tracing. How do you rebuild an outbreak when most of the patients were never tested? Most of the people in our tree left us nothing either.
- Ancient DNA. Populations split, mix again, and leave the mixture in the genes. Teachers' circles did the same.
- Linguistics. Whole dead languages have been rebuilt from their living children.
- Particle physics. The particle is gone in an instant, and they work out what it was from the spray it left behind.
- Watermarks and leak-hunting. Give every suspect a slightly different copy, then see which one turns up. Each teacher's small slips are his watermark.
- Statistical physics. Is there a sharp point where a tree can suddenly be recovered, and which sayings sit right on the edge of it?
- Chess ratings, crystal defects, quantum error correction, cosmic background maps, plagiarism detection.
Beat that list. If your ideas end up looking like mine, or like the first session's, you haven't gone far enough. Go a bit crazy with your experiments. Run the ones that will probably fail if the payoff would be big. If you trip over something stranger than what you came for, drop the plan and chase it.
There is no time limit and no step budget. Nothing here is time-boxed. Keep going for as long as the trees keep telling you something new. Don't count rounds. The first hunt went from first commit to last in 45 minutes, and then it listed five bigger ideas it had left on the table. Don't leave any on yours. When something won't give, stay with it, because that's where the undiscovered rule is.
When you think you're finished, write down the ten best things you haven't tried. Then go and try them.

Then try to break it
Be as wild as you like while you're looking. Be brutal once you think you've found something. The wild part only pays if the find survives, so these two rules are the only brakes in here.
Try to kill every find. Shuffle the chains. Plant a forger and see if you catch him. Give the dumb baseline the same advantages as your method. Redraw whole themes for the ranges, not single pairs. Search last for whether somebody already knows.
The vault is still every theme where zlib.crc32(str(group_id).encode()) % 5 == 0. It's shut again. It was opened once, for other claims. Write the claim and what would prove it wrong, commit that, then run it once and log it.

What I want back
In hunt/trees/: FINDS.md (one to three, best first, each with the strongest reply from a skeptic and from a traditional scholar), NOTEBOOK.md (every idea and result, flops included, updated as you go), NEXT.md, a one-page README.md for someone who has never studied hadith, and the code with one command that rebuilds it. One picture I'd want on the front page: the tree from the words beside the tree from the names, for a saying where they match and one where they don't.

Rules
- The machine doesn't judge. Never call a hadith authentic, weak or fabricated in your own words, and don't rate the companions.
- Every number comes from a script, with the count behind it. Say which are counted and which come out of a model. Never invent a citation.
- Bulk work in code, not in model calls. No second-reader or referee pass.
- This Mac's GPU, at most four workers. Read ~/dev/itibar, never write to it.
- Public sources only. No new accounts, no paywalls, no contacting anyone.
- Commit often as Haseeb Chaudhry <haseeb@alkindus.co>, with no AI attribution lines.
- Work in a PR. Push after your first commit and open a draft PR from blind-trees into open-hunt, not main, so it shows only your work. Push as you go, so I can follow along. Keep the description current and in plain English: what you've found, what died, what you're on now. Mark it ready when you're done, and don't merge it. The repo's checks run on every push. If one fails on your hunt code, note it and keep hunting.
- Save this prompt as hunt/trees/PROMPT.md in your first commit.
