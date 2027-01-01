"""Search by name (P3-T8a, P3-T8b, SRB-1, ACC-9, architecture 7.9).

The rules both sides share: the pipeline builds the search records with them (mapdata/stages/search_index.py),
and the store reads and matches with them (Store.search). Pure Python, so it runs unchanged in the browser.

* A name is made plain to compare: accents taken off, special letters such as ß and ø spelt out, upper case
  made lower, and anything but letters and digits made a space (normalise). "São Paulo" becomes "sao paulo".
* Each name is filed under its words in the word list (words_filed): the first word always, and each later word of
  three letters or more that is not a small word such as "of" or "de". So "york" finds New York. A search reads
  only the names of the rarest word typed (words_to_read), never the whole index.
* A row matches as well as one of these, best first (match): the same name; a name starting with what was
  typed; every word typed starting a word of the name, in any order; or a name close to it in groups of three
  letters (similarity), which finds small misspellings such as "Pariss" and "londn". A word for the kind of
  feature, such as "River" or "Lake" (KIND_WORDS), makes no difference to the match (P3-T32f): "thames" is the
  same name as the River Thames, the Thames River and Thames in New Zealand, and importance puts the River
  Thames first; "michigan" finds Lake Michigan just after the state, not after an island named Michigan.
  When such a word is typed, the features of that kind come first of those the same (P6-T123): "norfolk island"
  finds Norfolk Island before the Norfolks of England and Virginia (Query.same).
* A name may be typed with where it is after it, "Edinburgh, Scotland" or "paris france" (P4-T17l): the words after
  the name are looked for in the row's description, after its name (Query.match).
* Rows are ranked by how well they match, then by importance, a number from 0 to 1,000 the build gives each
  feature from its population, its kind and how many Wikimedia sites have it, with up to NEAR_POINTS more for
  being near where you are (nearness, P3-T32f): enough to put the M3 in England before the other M3s, of
  much the same importance, and Winchester in England before Winchester in Virginia when you are in Hampshire, but not
  Paris in Texas before Paris in France when you are far from both (rank_key). Among results that match equally
  well, the places within CLOSE_BY_M of you come first, a town or village before a lesser kind, and the nearer
  first (P4-T17e): the village of Twyford by Winchester before Twyford in Berkshire; and in Paris, Texas, it
  comes first.
"""
from __future__ import annotations

import math
import unicodedata
import zlib

# One row of a search record, as a JSON list, in this order.
ROW = ("key", "name", "id", "layer", "importance", "lon", "lat", "description", "via")
KEY, NAME, ID, LAYER, IMPORTANCE, LON, LAT, DESCRIPTION, VIA = range(len(ROW))

LONG_WORD = 3   # a later word of a name is filed on its own only with at least this many letters
# Small words that are not filed on their own when they are not the first word of a name. They still count in
# matching, so "isle of wight" finds the Isle of Wight.
SMALL_WORDS = frozenset({
    "a", "an", "and", "the", "of", "on", "in", "at", "by", "to",
    "de", "del", "della", "der", "des", "di", "do", "dos", "das", "du", "da", "den", "dem", "het",
    "el", "la", "le", "les", "los", "las", "lo", "il", "al", "y", "e", "et", "und", "van", "von", "zu", "upon",
})

# Words for the kind of feature, made plain, that a name may have or not without being another name: "River
# Thames", "Thames River". Water and land forms only; not words such as "forest" or "park", which are often
# the name itself, as in the New Forest.
KIND_WORDS = frozenset({
    "river", "lake", "loch", "lough", "mount", "mt", "mountain", "mountains", "sea", "bay", "gulf", "island",
    "islands", "isle", "isles", "strait", "cape", "creek", "rio", "riviere", "fleuve", "lac", "lago", "monte",
    "mont", "isla", "ile", "ilha",
})

# The kind words that mean the same kind, so "island of skye" is the Isle of Skye and "mt everest" Mount Everest
# (P6-T123). A kind word not here, such as "bay", means only itself.
KIND_OF_WORD = {w: kind for kind, words in {
    "river": "river rio riviere fleuve creek",
    "lake": "lake loch lough lac lago",
    "mountain": "mount mt mountain mountains monte mont",
    "island": "island islands isle isles isla ile ilha",
}.items() for w in words.split()}
# The kind of every feature of a layer, whatever its name: the Seine is a river, though its name has no "river".
KIND_OF_LAYER = {"rivers": "river", "lakes": "lake", "peaks": "mountain", "mountain-ranges": "mountain",
                 "islands": "island", "island-groups": "island"}

# Match levels, best first.
SAME, STARTS, WORDS, CLOSE = 4, 3, 2, 1
# The least similarity, in groups of three letters, for a close match.
CLOSE_ENOUGH = 0.5
# The similarity of a name that is the same but for a kind word typed that the feature is not (P6-T123): after
# those that are, and still before every lesser match.
OTHER_KIND = 0.9

_FOLD = str.maketrans({
    "ß": "ss", "ẞ": "ss", "æ": "ae", "Æ": "ae", "œ": "oe", "Œ": "oe", "ø": "o", "Ø": "o", "ł": "l", "Ł": "l",
    "đ": "d", "Đ": "d", "ð": "d", "Ð": "d", "þ": "th", "Þ": "th", "ı": "i", "ħ": "h", "Ħ": "h", "ŀ": "l",
    "Ŀ": "l", "ŋ": "n", "Ŋ": "n", "ĸ": "k",
    # Apostrophes and the letters like them are left out, not made a space: "Côtes-d'Armor" is "cotes darmor"
    # whichever apostrophe is typed.
    "'": "", "’": "", "‘": "", "ʼ": "", "ʻ": "", "`": "", "´": "",
})


def normalise(text: str) -> str:
    """A name made plain to compare (architecture 7.9): no accents, lower case, letters and digits only, one
    space between words. Scripts without accents, such as Greek or Japanese, are kept as they are, in lower
    case."""
    text = unicodedata.normalize("NFKD", (text or "").translate(_FOLD))
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold().translate(_FOLD)
    return " ".join("".join(c if c.isalnum() else " " for c in text).split())


# The word list (P5-T13aw) ------------------------------------------------------------------------------------------
#
# A pack with every street has nearly a million names with "road", so reading them all took seconds. The word list holds every word a name is filed under (words_filed), with how many names have it
# and where they are kept: each word's names are kept together, in a group of rows. A search reads the word list
# of each word typed (by its first letter, word_list_record), works out how many names each word typed could
# match (its own and the words it starts, and words close to it, close_words), and reads only the names of the
# rarest (words_to_read). For "spring road", about 7,000 names under "spring", not a million under "road". A
# misspelt word, such as "sping", is matched with the close words of the list, such as "spring".

CLOSE_WORD = 0.5        # the least similarity, in groups of three letters, for a word close to the one typed
CLOSE_WORD_LENGTH = 2   # and the most letters longer or shorter


def words_filed(key: str) -> list[str]:
    """The words a plain name is filed under in the word list: its first word, and each later word of three
    letters or more that is not a small word. In order, each once."""
    words = key.split()
    if not words:
        return []
    out = [words[0]]
    for w in words[1:]:
        if len(w) >= LONG_WORD and w not in SMALL_WORDS and w not in out:
            out.append(w)
    return out


def word_list_record(word: str, lists: int) -> int:
    """The word list record a word is in: by its first letter, so the words close to a word typed, which start
    with the same letter, are in the same record."""
    return (zlib.crc32(word[:1].encode("utf-8")) & 0xFFFFFFFF) % max(1, lists)


def close_words(typed: str, entries) -> list:
    """The entries of a word list (word, count, group, start) whose word could be the word typed: those it starts,
    as "winch" starts "winchester", and, for a word of three letters or more, those close to it, as "sping" is to
    "spring". entries are one record's, sorted by word, all starting with the typed word's first letter."""
    from bisect import bisect_left

    out = []
    i = bisect_left(entries, [typed])
    while i < len(entries) and entries[i][0].startswith(typed):
        out.append(entries[i])
        i += 1
    if len(typed) < LONG_WORD:
        return out
    seen = {e[0] for e in out}
    grams = trigrams(typed)
    for e in entries:
        w = e[0]
        if (w[:1] == typed[:1] and w not in seen and abs(len(w) - len(typed)) <= CLOSE_WORD_LENGTH
                and similarity(typed, w, grams) >= CLOSE_WORD):
            out.append(e)
    return out


def words_to_read(words: list[str], cost) -> list[str]:
    """The words typed whose names a search reads (P5-T13aw), from cost(word), how many names that word could
    match. Every name that can match as well as by its words holds each word typed that is not a word for the
    kind of feature or a small word, so one is enough: the rarest. A name typed with where it is after it
    ("spring road southampton", P4-T17l) holds only the words of the name, the first word always among them, so
    for each way of parting what was typed into a name and a place, the rarest word of the name is read too. A word
    no name could match is passed over, as a name close to all that was typed is found by the others."""
    def ready(w: str) -> bool:
        return len(w) >= LONG_WORD and w not in SMALL_WORDS

    eligible = [w for w in words if ready(w)] or words[:1]
    plain = [w for w in eligible if w not in KIND_WORDS] or eligible

    def rarest(among) -> str | None:
        found = [(cost(w), w) for w in among if cost(w) > 0]
        return min(found)[1] if found else None

    out = []
    first = rarest(plain) or rarest(eligible)
    if first:
        out.append(first)
    for k in range(1, len(words)):
        head = [w for w in words[:k] if ready(w) and w not in KIND_WORDS]
        w = rarest(head)
        if w and w not in out:
            out.append(w)
    return out


def trigrams(key: str) -> set[str]:
    """The groups of three letters of a plain name, with two spaces before and one after, so the start counts
    more than the end, as a misspelling is more often at the end."""
    padded = f"  {key} "
    return {padded[i:i + 3] for i in range(len(padded) - 2)}


def similarity(a: str, b: str, grams_a: set[str] | None = None) -> float:
    """How alike two plain names are, from 0 to 1: twice the groups of three letters they share, over how many
    each has (Dice's measure)."""
    ga = grams_a if grams_a is not None else trigrams(a)
    gb = trigrams(b)
    if not ga or not gb:
        return 0.0
    return 2.0 * len(ga & gb) / (len(ga) + len(gb))


def kinds_of(key: str) -> set[str]:
    """The kinds of feature a plain name's words say: "isle of wight" is {"island"}."""
    return {KIND_OF_WORD.get(w, w) for w in key.split() if w in KIND_WORDS}


def without_kind(key: str) -> str:
    """A plain name without its words for the kind of feature and its small words: "river thames" is "thames",
    "isle of wight" is "wight". A name of nothing but those is kept whole, so "river" is still "river"."""
    words = [w for w in key.split() if w not in KIND_WORDS and w not in SMALL_WORDS]
    return " ".join(words) if words else key


# Nearness (P3-T32f): up to this many points of importance for being where you are, fewer the farther away, on
# a scale of the logarithm of the distance, so the difference between 10 km and 100 km counts as much as that
# between 1,000 and 10,000 km.
NEAR_POINTS = 100
NEAR_FROM_KM = 10.0       # nearer than about this counts nearly in full
NEAR_TO_KM = 20_000.0     # half the way round the world counts nothing
EARTH_M = 6_371_008.8     # the mean radius


def sphere_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """The distance between two points on the mean sphere, which is close enough to rank and narrow a search."""
    a, b = math.radians(lat1), math.radians(lat2)
    h = math.sin((b - a) / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * EARTH_M * math.asin(min(1.0, math.sqrt(h)))


def nearness(metres: float | None) -> int:
    """The points of importance for being this far from where you are: NEAR_POINTS at 0, none at NEAR_TO_KM;
    none when it is not known where either is."""
    if metres is None:
        return 0
    share = math.log1p(metres / 1000 / NEAR_FROM_KM) / math.log1p(NEAR_TO_KM / NEAR_FROM_KM)
    return int(round(NEAR_POINTS * max(0.0, 1.0 - share)))


class Query:
    """What was typed, made ready to match many rows quickly."""

    def __init__(self, text: str):
        self.text = text
        self.key = normalise(text)
        self.words = self.key.split()
        self.grams = trigrams(self.key)
        self.core = without_kind(self.key)
        self._core_words = self.core.split()
        # The kinds typed beside the name; none when what was typed is nothing but kind words, such as "river".
        self.kinds = kinds_of(self.key) if self.core != self.key else set()
        # The name typed with where it is after it, "Edinburgh, Scotland" (P4-T17l): the first words as the name,
        # the rest as words of the row's description after its name, the longest name first.
        self._heads: list | None = None

    def heads(self) -> list:
        if self._heads is None:
            self._heads = [(Query(" ".join(self.words[:k])), self.words[k:]) for k in range(len(self.words) - 1, 0, -1)]
        return self._heads

    def match(self, key: str, where: str | None = None, layer: str | None = None) -> tuple[int, float] | None:
        """How well a row's plain name matches: (level, similarity), or None. Similarity is 1 for the levels
        above CLOSE, but OTHER_KIND for the same name without the kind typed, going by the name and the layer
        (P6-T123, same). Given where, the row's description after its name, what was typed may also be a name and the
        place it is in (P4-T17l): "edinburgh scotland" matches Edinburgh in Scotland as well as "edinburgh" matches
        it, as each word after the name starts a word of where, and better than a name close to all of it."""
        got = self._match(key, layer)
        if (got is not None and got[0] >= WORDS) or not where or len(self.words) < 2:
            return got
        # The head's match first: it is quick, and few rows pass it, so the description is made plain only for
        # those. A search with a common word, such as "spring road", may look at a great many rows,
        # and making each description plain took seconds (P5-T13aw).
        places = None
        for head, tail in self.heads():
            found = head._match(key, layer)
            if found is None or found[0] < WORDS:
                continue
            if places is None:
                places = normalise(where).split()
            if all(any(p.startswith(w) for p in places) for w in tail):
                return found
        return got

    def same(self, key: str, layer: str | None) -> tuple[int, float]:
        """The match of a name that is the same but for its kind words: whole when the feature is of every kind
        typed, by its name or its layer, else OTHER_KIND (P6-T123)."""
        if self.kinds and not self.kinds <= kinds_of(key) | {KIND_OF_LAYER.get(layer)}:
            return SAME, OTHER_KIND
        return SAME, 1.0

    def _match(self, key: str, layer: str | None = None) -> tuple[int, float] | None:
        # Each test after the first is tried only when a quick one shows it can pass (P5-T13aw): a name is the
        # same without its kind words only if every word of the core is in it, and every word typed starts a word
        # of it only if each is in it. So a row of a common word is seldom split into words.
        q = self.key
        if not q:
            return None
        if key == q:
            return SAME, 1.0
        if all(w in key for w in self._core_words) and without_kind(key) == self.core:
            return self.same(key, layer)
        if key.startswith(q):
            return STARTS, 1.0
        if all(w in key for w in self.words):
            names = key.split()
            if all(any(n.startswith(w) for n in names) for w in self.words):
                return WORDS, 1.0
        if abs(len(key) - len(q)) > max(3, len(q) // 2):
            return None
        s = similarity(q, key, self.grams)
        if s >= CLOSE_ENOUGH:
            return CLOSE, s
        return None


# Near you (P4-T17e, the PO's Phase 4 checklist 8.6): among results that match equally well, the places within
# this distance come first, a town or village before a lesser kind (kind_tier), and the nearer first.
CLOSE_BY_M = 100_000.0
# The kind of feature, by layer, for results near you: 0, a place, such as a town or village, or a country, region
# or county; 1, a lesser area people live in, such as a district or parish. Other kinds, such as a river, a lake,
# a street or a bus stop, are ranked as before, by importance and nearness: the Thames River in Ontario does not
# come before the River Thames, and a pub named The Richmond does not come before Richmond in Virginia.
PLACE_LAYERS = frozenset({"towns", "villages", "continents", "countries", "regions", "counties"})
LESSER_PLACE_LAYERS = frozenset({"districts", "parishes"})


def kind_tier(layer: str | None) -> int | None:
    """0 for a place, 1 for a lesser area people live in, None for another kind (PLACE_LAYERS,
    LESSER_PLACE_LAYERS)."""
    return 0 if layer in PLACE_LAYERS else 1 if layer in LESSER_PLACE_LAYERS else None


def rank_key(level: int, similar: float, importance: int, name: str, identifier: str, near: int = 0,
             layer: str | None = None, metres: float | None = None) -> tuple:
    """The order of results: how well they match; then, among those that match equally well, those near you
    (within CLOSE_BY_M of where you are, metres away), a place before a lesser kind (kind_tier) and the nearer
    first, other kinds left out (P4-T17e), so the village of Twyford you are by comes before Twyfords farther
    away; then the rest, the most important with its points for nearness (near, from nearness); then by name and
    identifier, so the order is always the same."""
    tier = kind_tier(layer)
    if metres is not None and metres <= CLOSE_BY_M and tier is not None:
        return (-level, -round(similar, 3), 0, tier, round(metres), 0, name.casefold(), identifier)
    return (-level, -round(similar, 3), 1, 0, 0, -(importance + near), name.casefold(), identifier)
