The longest game of telephone ever recorded
One Gemini Neon session, in Antigravity. Working in the itibar repo, worktree off origin/main, branch open-hunt, everything you write goes in hunt/. Run git fetch origin first, because the local main on this Mac is behind.
What this is
A hadith is a report of something the Prophet Muhammad said or did. Each one comes with the names of the people who passed it on, one to the next, until somebody wrote it in a book. itibar is my open study of all of it: 577,024 chains, 49,844 people, 425 books.
Forget religion for a moment and look at what that is. It's a game of telephone that ran for centuries, where every player wrote down who he heard it from. We have what came out at the end, 715,790 times over, and we have the log. I don't know of another record like it, for any culture, at this size.
So there are two unknowns, and everything here is one of them:
What does a message lose each time a person passes it on?
Is the log true? Historians have fought over this for more than a century. One side says the chains record real people passing on real reports. The other says many were made up later.
Each unknown is the key to the other. If you know how words wear down, you can tell whether a chain fits its words. If you trust a chain, you can measure the wear.
We've tested a lot of this already, carefully, one question at a time. This session is different. There's no question to answer. Go into the data, do strange things to it, and come back with something true that nobody has seen.
What's on this Mac
The data is in the main checkout, ~/dev/itibar, and git ignores it. Read it there and never write to it. Your own files go in hunt/local/, which you should also ignore.
What
Where
Every version of every report, cut into words, with its chain (748,848 texts)
out/texts.parquet
Chains, and the people on them in order
out/chains.parquet, data/parquet/sanad_rawis.parquet
People: names, death years, cities, the critics' ratings
data/parquet/rawis.parquet
Books and their dates, with corrections
out/books.parquet, config/books.yaml
Which versions are the same saying
out/network_units/chains.parquet, out/units.parquet
Where versions differ, place by place
out/sites.parquet
7,898 cases where the early critics ruled between versions
labels/ilal/final/, out/ilal/
Everything already defined, decided or found
docs/METHODS.md, DECISIONS.md, reports/
The answer sheets are the best thing in here. Some early books survive, so 49,623 later chains can be checked against the book they claim to come from (reports/answer_key.md). There are also 24 papyri and booklets our data had never seen, typed out in labels/lost_teachers/sheets/ on the lost-teachers branch. Most fields never get to check. You do.
The answer key's own tables aren't in out/ on this Mac. make answer-key rebuilds them in about 7 minutes. Send them to your own folder.
That branch and origin/invisible-traces are the two newest studies. If they aren't on main yet, read them with git show.
What a quick first pass turned up
These are rough, one evening's work. Treat them as leads. Attack them first.
The words froze. Take two versions of a report, find the last person their chains share, and ask how much of the wording survived each hand-over after him. Grouping reports by theme and companion:
the teacher died (AH)
words lost at each hand-over
100–125
12.6%
125–150
11.8%
150–175
8.3%
175–200
4.8%
200–225
0.1%
after 225
none we could measure
Before 100 AH the numbers jump around (16.0% for the companions, 5.4% for 75–100) and change with how you group the reports, so don't lean on them.
The freeze holds with every chain that passes through another compiler thrown out. It also shows with no model at all: when two chains meet at a man who died 100–150, versions in books finished by 261 are 50% alike with about 5 hand-overs between them, and versions in books after 303 are 52% alike with about 10. The extra hand-overs cost nothing.
The chains earn their keep. Try to write each version down as cheaply as possible, given the versions in earlier books. Rough cost, in bits per word:
what you're allowed to look at
bits per word
nothing
11.42
a typical earlier version of the same saying
7.49
the earlier version its chain says is closest
5.63
the same, with the chains shuffled among the versions
7.49
the best earlier version, paying to say which
4.30
Real chains save a quarter of the cost and shuffled chains save nothing. But look at the last row. For 14.5% of versions, some other text is a far better match than anything the chain points to. Who is that?
And one that fooled me. Sayings that sit side by side in one book sit side by side in another twice as often as they should, when both books got them from the same teacher through different students. It looked like proof of lost notebooks. Then I ran the same count for students of different teachers and got the same jump. It was subject matter. That took four minutes to believe and four to kill. Expect it to happen to you.
The scoreboard
Build the smallest program that prints these texts back exactly. Go through the books in date order. Each text has to come back word for word, and the program's own size counts.
I want this because nobody can talk their way around it. A true idea about how reports travelled makes the program smaller, and a clever-sounding false one doesn't. Real chains, shuffled chains and no chains all run through the same program, so the gap between them is what the chains are worth. You can ask it of one century, one city, one man, or one link.
You don't have to route every idea through it. But when you think you've found a law, this is where you prove it.
Go big
Everything above is where I'd start. It is not your limit, and I'd be disappointed if you stayed inside it.
Before you settle into the work, spend real time trying to be insanely ambitious. Take what I've described and massively improve it: ask what the version 100x more ambitious looks like, then build that one. Figure out, using weird niche methods wherever they fit, how to get the most information and the most alpha possible out of this data. You're strong at physics and at machine learning, so use both: derive things from first principles, simulate, train models, build quantitative methods of your own.
Borrow from fields that have nothing to do with this one:
Seismology. Nobody has been to the centre of the Earth. They hear the same quake at a thousand stations and work out what's inside. Our stations are the books.
Noisy trees. There's a theory of when a signal sent down a branching, lossy tree can still be read at the bottom, and when it's gone for good whatever you do (Evans, Kenyon, Peres and Schulman, 2000).
Glass. Liquids don't freeze all at once. Some patches lock while others still flow. What locked first here: short sayings, law, the Prophet's own words, one city?
Virus family trees. You can find the common ancestor of a thousand samples without being told who infected whom.
Money laundering. Real payment networks and invented ones have different shapes, because the inventor builds backwards from the answer he needs.
Error-correcting codes, tree rings, memory experiments, dark matter, radio jamming.
Beat that list. If your ideas end up looking like mine, you haven't gone far enough. Go a bit crazy with your experiments. Run the ones that will probably fail if the payoff would be big.
There is no time limit and no step budget. Nothing here is time-boxed. Keep going for as long as the program keeps getting smaller or the finds keep getting stranger. Don't count rounds. An earlier session on another project did fourteen rounds of ideas in 35 minutes and moved on whenever something got hard. One thing it called unexplained was a single line of code away. When something won't shrink, stay with it, because that's where the undiscovered rule is.
Places to start
A springboard. I'd be disappointed if your best find were one of these.
The freeze. Was it writing, or a new rule against paraphrasing? Did it spread from a city, or from a few men? If it moved like a front, draw the front.
The horizon. For each saying, how far back can any method see, given how many branches survive and how much each hand-over loses? We've been struggling to see past al-Zuhrī (died 124). Is that our method, or is the information gone? A map of what can never be known, and what still can, would change the whole argument.
The ghosts. Take the versions whose best match isn't on their chain. Do they point at the same few missing people or lost books, over and over?
A machine that retells. Learn how one person really retells another from the answer sheets. Our hand-made simulations failed their own checks twice, and a learned one might not. Then build worlds where some chains are forged, in every way you can think of, and see what forgers always leave behind.
The firewall. Sunnis, Shīʿīs and Ibāḍīs split early and stopped trusting each other's chains. What they still share word for word had to get across, or be there before the wall went up. This needs outside texts. Our own data has a little: the Musnad of al-Rabīʿ (Ibāḍī) and the Musnad of Zayd (Zaydī), both with doubtful dates. Kumail Rajani did this by hand in 2021 ("Between Qum and Qayrawān"): two rival Shīʿī books, written far apart, share 23 reports word for word from one man who died around 148.
Human memory. Which words survive and which die? Numbers, names, the punchline, the first line? This may be the biggest memory experiment ever run, and the readers for it aren't only people who care about hadith.
Traps
Neighbours in time. Chains that meet late also belong to a later, more bookish age. I had a lovely result that words fade per person and not per year. It collapsed once I held fixed where the chains meet.
Sayings are grouped by wording. So two versions of one saying are alike partly because we put them together for being alike. Check with themes (group_id) and the companion instead.
Books copy books. After about 260 many hand-overs are just someone copying a book. copy_of and the compilers on the chain tell you which.
Famous sayings have the most chains. Count by saying as well as by chain. One result here is 69% one way and 53% the other.
Book dates. The source is wrong on several "early" books. Use the corrected dates.
Modern editions. Printed editions may have smoothed old mistakes away.
A chain with a gap gets the same low code in the source as a chain with a liar. They're different things.
Labels made by AI (the critics' cases, the typed sheets) haven't been checked by a specialist.
What's dead, and what's taken
Dead, unless the data hands you a new reason: spotting a man by his wording habits (they vanish one or two links back), mishearing against miscopying, dating a line by its city's wording, and our old borrowing test (it catches 14% of known borrowings).
Taken by other sessions: rebuilding lost teachers' texts, the test of narrators' names, the count of new sayings, and a model that predicts the critics' rulings. Use their results, don't redo them.
People are also working on spotting fake chains with neural networks (IsnadGuard, ICML workshop, July 2026). It trains on fakes the authors made themselves. We have real answer sheets, so don't copy that.
The vault
Try enough ideas and one will look brilliant by accident. So lock part of the data away before you read any of it, and explore the rest as freely as you like.
Lock every theme where zlib.crc32(str(group_id).encode()) % 5 == 0. That's 4,078 of 20,745 themes and 109,459 chains.
Open it only for a find you'd bet on. Write the claim in one sentence and what would prove it wrong, commit that, then run it once. Log every opening.
The first pass above used a sample of everything, locked themes included. So for the freeze, the costs and the ghosts, the vault isn't a clean test. Use the papyri, the booklets, or texts from outside.
Before you believe anything, try to kill it:
Does it vanish when you shuffle the chains?
Does it survive in a fair comparison group, like my students of different teachers?
Plant a forger in the data. Does your method notice him?
Does something dumb do as well? In a hunt like this on another project, a headline formula turned out to be no better than rainfall.
Search last: does somebody already know? Start with Yanagihashi's Reconstructing the Variant Generation Process of Hadith (2023), then Schoeler, Motzki and Sezgin.
What I want back
In hunt/:
FINDS.md: one to three finds, best first. For each: one sentence an expert would argue with, the evidence, how you tried to kill it, what the vault or the outside texts said, and the strongest thing a skeptic and a traditional scholar would each say back. One find that changes how I see this beats ten that don't. If nothing survived, say so in the first line.
NOTEBOOK.md: every idea, test and result, a line each, flops included. Update it as you go, so you can pick up again if your memory of the session gets cut.
NEXT.md: every idea worth chasing further, ranked, with the first step for each. Don't bury a good lead here because it didn't fit a headline. The best thing in the last hunt was buried in the follow-ups.
README.md: one page in plain English for someone who has never studied hadith. What you found, what failed, what surprised you most.
The code, the best compressor included, with one command that rebuilds the finds, and one picture for each find that a stranger would understand in ten seconds.
Working rules
The machine doesn't judge. Never call a hadith authentic, weak or fabricated in your own words, and don't rate the companions. You're measuring how reports travelled.
Every number comes from a script, with the count behind it. Say which are counted and which come out of a model. If something is missing, say it's missing. Never invent a citation.
Do bulk work in code and not in model calls. No second-reader or referee pass.
Train on this Mac's GPU, with at most four workers, since other sessions share the machine. If an idea truly needs a bigger GPU, leave a Colab notebook ready to run and say what it would settle.
Public sources only. No new accounts, no paywalls, no contacting anyone.
Don't change anything outside hunt/, and don't rebuild the dataset or the site.
Save this prompt as hunt/PROMPT.md in your first commit. Commit often as Haseeb Chaudhry <haseeb@alkindus.co>, with no AI attribution lines.
Don't push and don't open a PR. This repo is public, and I want to check the finds before anyone sees them. Tell me when you're done and where the worktree is.
