"""The four questions, each with a direct answer, its limit and the pages behind it.

Each number in an answer is listed in `facts` with the form its report gives it in; the build fails if a report
stops containing it, so an answer can never silently drift from its source.
"""

QUESTIONS = [
    ("transmission", "Do the chains record who really passed each saying on?",
     ["network", "network_units", "text", "wording", "wording_round2", "replication"]),
    ("critics", "Did the classical critics know what they were doing?", ["ilal", "verdicts", "lists"]),
    ("climb", "Were the words of later people turned into sayings of the Prophet?", ["climb"]),
    ("checks", "How far can the data underneath be trusted?", ["levels", "audit_external", "identity", "numbering"]),
]

# answer: the direct answer with its numbers; limit: what it cannot show; note: how the number was reached, when
# that matters (a result added after the scored run, or a failed test); facts: (report, text as the report has it).
PLAIN = {
    "transmission": {
        "answer": "Often, though not everywhere, the words of a saying follow its chains. Where the chains branch at "
                  "a companion, the wordings down each branch share differences of their own at 51.4% of the branch "
                  "points that could be tested, against the 5% that unrelated wording and chains would give. And by "
                  "261 AH, the year the compiler of Ṣaḥīḥ Muslim died, the books already hold 98% of the trustworthy independent lines "
                  "expected if each chain were equally likely to be recorded in any of the saying's books.",
        "limit": "How far the record falls short of honest transmission is not measured: the simulated worlds built "
                 "to measure it did not reproduce the real texts, so that test failed. A date is only the latest a line "
                 "can have been written down, not when it began. No account of how the chains arose fits every test.",
        "note": "The 51.4% is from the second wording test, on the half of the data held back until the method was "
                "fixed. The 98% compares the same generations and counts only narrators rated trustworthy.",
        "facts": [("wording", "The words follow the chains often, though not everywhere."),
                  ("wording_round2", "51.4% of testable nodes pass at the companion"),
                  ("wording_round2", "far more often than the 5% that unrelated wording and chains would give"),
                  ("network", "compare the same generations by 261 AH, and the ratios are 0.97 in meaning and 0.98 in wording"),
                  ("network", "equally likely to be recorded in any of its books"),
                  ("network", "No account fits every test.")],
    },
    "critics": {
        "answer": "They were careful, consistent counters who knew where disagreements sat. When they had to "
                  "choose between two forms of the same hadith, one ending at the Prophet and one stopping at a "
                  "companion, they chose the one that stops 87% of the time.",
        "limit": "Whether their firm verdicts fared better than their hesitant ones, the data are too thin to say. "
                 "Agreement between the critics and later grades is the tradition agreeing with itself, not an "
                 "outside check.",
        "note": "The 87% was added after the scored run, so it was not one of the tests fixed in advance.",
        "facts": [("ilal", "the critics were careful, consistent counters who knew where disagreements sat"),
                  ("ilal", "the critics chose the stopped one 87% of the time"), ("ilal", "Added after the scored run"),
                  ("ilal", "Whether their firm verdicts fared better than their hesitant ones, the data are too thin to say.")],
    },
    "climb": {
        "answer": "Sometimes the Prophet's name reached a chain late, while the saying was already told as his "
                  "elsewhere. In 146 cases kept aside for the final test, where a saying was found both as the "
                  "Prophet's and as a companion's, the form naming the Prophet was recorded later 11.5 percentage "
                  "points more often than chance would give. Counting the other chains of the same saying of the "
                  "Prophet as well, the difference was −0.5 points, close to zero.",
        "limit": "The fair samples cannot tell which form generally came first: searching upward and searching "
                 "downward gave opposite answers. A shared text cannot show who borrowed from whom.",
        "note": "This reading of the scored results was written after they were known.",
        "facts": [("climb", "In the 146 held-out disputes"), ("climb", "11.5 percentage points more often"),
                  ("climb", "**−0.5 points**"), ("climb", "Post hoc interpretation of the registered results"),
                  ("climb", "The fair samples cannot tell us which form generally came first.")],
    },
    "checks": {
        "answer": "Partly. Of 113,947 narrator links compared with al-Mizzī's classical index of the six main books, "
                  "21,217 were the same person, 86,894 fit but could not be confirmed (mostly because his index gives "
                  "too short a name to be sure, or the audit could not read the whole chain), 5,360 appear on only one "
                  "side and are still open, and 476 looked like a different person.",
        "limit": "Both the coverage of the comparison and the hand-checked accuracy of its matching fell below the "
                 "bars set before the audit, so these figures describe what the audit could check, not the dataset's "
                 "error rate.",
        "note": "",
        # 5,360 = 4,930 missing in the corpus + 430 extra in it, the two one-sided rows of the report's table.
        "facts": [("audit_external", "(21,217/113,947)"), ("audit_external", "| same person | 21,217 |"),
                  ("audit_external", "| compatible unconfirmed | 86,894 |"),
                  ("audit_external", "10,403 came from incompletely parsed occurrences"),
                  ("audit_external", "| missing in corpus | 4,930 |"), ("audit_external", "| extra in corpus | 430 |"),
                  ("audit_external", "| different person | 476 |"), ("audit_external", "The mapping bar **did not pass**")],
    },
}

# The pages behind each answer, named for what they hold.
LINKS = {
    "network": "How many independent lines the early books already hold",
    "network_units": "The same tests repeated one saying at a time",
    "text": "How the versions of each saying were gathered from the books",
    "wording": "Do the words follow the chains? The first test",
    "wording_round2": "The second test, counting only the differences that tell",
    "replication": "Comparisons with published studies of single hadith",
    "ilal": "What the critics’ casebooks show",
    "verdicts": "The critics’ remarks checked against the chains",
    "lists": "The classical lists of sayings carried by very many lines",
    "climb": "How sayings of companions and the Prophet’s sayings were compared",
    "levels": "Why a saying and its theme can give different counts",
    "audit_external": "The comparison with al-Mizzī’s index of the six books",
    "identity": "Checking who each narrator is against the classical dictionaries",
    "numbering": "Matching the standard hadith numbers",
}
