"""The answer key: later chains checked against surviving books (reports/answer_key.md; DECISIONS D273-).

Some early authors are both a surviving book and a name in later chains. A later chain that cites such a man can be
checked by opening his book. The marks then say how often each rule scholars use on single hadith is right.

    python -m itibar.answer_key run --half A       # definitions are settled here
    python -m itibar.answer_key run --half B       # once, with the code frozen
    python -m itibar.answer_key report             # reports/answer_key.md and its tables

Everything is read from ITIBAR_OUT_DIR and ITIBAR_PARQUET_DIR, and nothing is written there: results go to
ITIBAR_ANSWER_KEY_DIR (out/answer_key by default)."""
