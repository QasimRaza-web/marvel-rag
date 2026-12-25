"""Numbers we may want to change later (Phase 5 experiments)."""

TARGET_WORDS = 300       # aim for passages of about this size
OVERLAP_WORDS = 40       # words repeated between neighbouring passages
MIN_WORDS = 60           # shorter sections are joined to a neighbour

SLICE_SIZE = 5000        # articles in the practice slice
FAMOUS = {               # how many of the longest articles to include
    "character": 150,
    "team": 40,
    "organization": 20,
    "location": 50,
    "event": 20,
    "story arc": 20,
}
