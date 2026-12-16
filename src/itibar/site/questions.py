QUESTIONS = [
    ("transmission", "Are the chains a record of real transmission, and how far back can it be checked?",
     ["network", "network_units", "text", "wording", "wording_round2", "replication"]),
    ("critics", "Did the critics know what they were doing?", ["ilal", "verdicts", "lists"]),
    ("climb", "Did later opinions climb into Prophetic hadith?", ["climb"]),
    ("checks", "How the evidence was checked", ["levels", "audit_external", "identity", "numbering"]),
]

# Verbatim sentences. A report change must never silently detach a summary from its source.
ANSWERS = {
    "transmission": [
        ("network", "No account fits every test."),
        ("wording", "The words follow the chains often, though not everywhere."),
        ("network", "A date here is the latest a route can have been written down, so a route may be much older than its first book, and nothing here can show that it is."),
    ],
    "critics": [
        ("ilal", "What the tests do show is that the critics were careful, consistent counters who knew where disagreements sat."),
        ("ilal", "Whether their firm verdicts fared better than their hesitant ones, the data are too thin to say."),
    ],
    "climb": [
        ("climb", "A route can acquire a Prophetic attribution late while the saying already circulates with it elsewhere."),
        ("climb", "The fair samples cannot tell us which form generally came first."),
        ("climb", "A shared text or ruling cannot establish who borrowed from whom."),
    ],
    "checks": [
        ("audit_external", "The six-book comparison tells us about the occurrences the audit could locate in both witnesses."),
        ("audit_external", "Coverage and manually checked mapping precision both fell below the registered bars."),
        ("numbering", "Different editions can split a single record or join several together."),
    ],
}
