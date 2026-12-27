"""
Hebrew-calendar reading-plan devotional generation.

reading_plan.py holds everything format-agnostic: loading parshat.json,
fetching Hebcal, anchoring weeks/holidays to real dates, resolving
references to book abbreviations, and filling in verse ranges. It has no
notion of e-Sword's .devi format, MySword's journal format or MyBible's
dictionary format -- those live in their own sibling modules (esword.py,
esword_book.py, mysword.py, mybible.py) and all import from reading_plan.py rather than duplicating any of this.
"""
