"""Learn Hebrew search spellings from the same snapshot as the postings.

A redirect supplies direct evidence. In running text require repeated uses in
matching contexts. Shared consonants alone are insufficient evidence.
"""
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import re

WORD = re.compile(r"[א-ת]+")
FORM = re.compile(r"[אבגדהוזחטיכלמנסעפצקרשת]+[א-ת]")  # no final letter mid-word
PREFIXES = "ובכלמשה"
FAMILIES = Path(__file__).with_name("hebrew_families.txt")
FINAL = dict(zip("כמנפצ", "ךםןףץ"))
INFLECTIONS = ("- י ו ה ם ן נו ת תו תה תם תן ים יו יה יהם יהן ינו ית יות יים "
               "ות ותי ותיו ותיה ותיהם ותיהן").split()
ENDINGS = (("תה", "טה", "תא", "טא"), ("ה", "א"), ("ים", "ין"))


def ending_forms(word):
    """Interchangeable final spellings, such as -תה, -טה and -תא.

    Corpus words such as הפרטה and הפרתה also differ this way, so this alone
    never links two observed words. Search uses it only for an unseen word.
    """
    if len(word) < 5:
        return
    for group in ENDINGS:
        for ending in group:
            if word.endswith(ending):
                for other in group:
                    if other != ending:
                        yield word[:-len(ending)] + other
                return


def inflect(stem, ending):
    return stem[:-1] + FINAL.get(stem[-1], stem[-1]) if ending == "-" else stem + ending


def parse_families(text):
    """Expand the reviewed stems and endings into sets of equivalent words."""
    families = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        stems, colon, endings = line.partition(":")
        if not colon or not all(stem.strip() for stem in stems.split("=")) or not endings.split():
            raise ValueError(f"Bad spelling family on line {number}: {raw}")
        groups = [group for item in endings.split()
                  for group in (INFLECTIONS if item == "*" else [item])]
        for group in groups:
            words = {inflect(stem.strip(), ending)
                     for stem, ending in product(stems.split("="), group.split("/"))}
            if len(words) < 2 or not all(FORM.fullmatch(word) for word in words):
                raise ValueError(f"Bad spelling family on line {number}: {raw}")
            families.append(words)
    return families


def attested_families(observed, text=None):
    """Split each family by whether the snapshot has the form.

    A form counts as present alone or after one attached prefix. Present forms
    match each other. An absent spelling, if typed, leads to the present ones.
    """
    if text is None:
        text = FAMILIES.read_text(encoding="utf-8")
    kept, aliases = set(), {}
    for family in parse_families(text):
        words = tuple(sorted(word for word in family if word in observed or
                             any(p + word in observed for p in PREFIXES)))
        if len(words) > 1:
            kept.add(words)
        for word in family.difference(words) if words else ():
            aliases.setdefault(word, set()).update(words)
    return sorted(kept), [[word, *sorted(forms)] for word, forms in sorted(aliases.items())]


def reviewed_spellings(observed, candidates, text=None):
    """Families, and rare real words which an ending guess must not correct."""
    protected = {word for word in observed if word not in candidates and
                 any(other in candidates for other in ending_forms(word))}
    kept, aliases = attested_families(observed, text)
    return dict(families=kept, aliases=aliases, protected=" ".join(sorted(protected)))


def shorter_forms(word):
    """One internal yod or vav, keeping anchors and grammatical endings."""
    if len(word) < 5:
        return
    for i, letter in enumerate(word[1:-1], 1):
        if letter not in "יו":
            continue
        # Avoid merging a construct noun with its plural, e.g. ועדת and ועדות.
        if i == len(word) - 2:
            if word[-1] in "תםן" and word[i-1] != letter:
                continue
            # Final י can change number or possession, as in בידו / בידיו.
            if letter == "י" and word[-1] in "וי":
                continue
        yield word[:i] + word[i+1:]


def aligned_pairs(redirects, titles):
    """Only align full redirects whose differences are spelling edits."""
    for source, target in redirects.items():
        if target not in titles or source in titles:
            continue
        a, b = WORD.findall(source), WORD.findall(target)
        if len(a) != len(b) or WORD.sub("*", source) != WORD.sub("*", target):
            continue
        changed = [tuple(sorted((x, y), key=len)) for x, y in zip(a, b) if x != y]
        if all(x in shorter_forms(y) for x, y in changed):
            yield from changed


class SpellingIndex:
    def __init__(self):
        self.counts = Counter()
        self.contexts = defaultdict(set)
        self.ids = {}

    def add(self, words):
        """Use the adjacent words in this document as a context, once each."""
        self.counts.update(words)
        # Pack two integer word IDs into one value to bound index-builder memory.
        ids = [self.ids.setdefault(w, len(self.ids)) for w in words]
        for i in range(1, len(words) - 1):
            self.contexts[words[i]].add((ids[i-1] << 32) | ids[i+1])

    def data(self, titles, redirects, searchable):
        pairs = set(aligned_pairs(redirects, titles))
        observed = self.counts.keys() | searchable
        contexts = {}
        for long in self.counts:
            for short in shorter_forms(long):
                if short not in self.counts:
                    continue
                a, b = self.contexts[short], self.contexts[long]
                common = len(a & b)
                if not common or (long.endswith("יים") and short == long[:-3] + "ים"):
                    continue
                # Relative ש can precede verbs in different tenses. Require
                # independent evidence that these are also used as nouns.
                if (short.startswith("ש") and not any(p + short in observed and
                        p + long in observed for p in "הב")):
                    continue
                contexts[short, long] = common
                # Require multiple different contexts, with enough overlap
                # to rule out isolated coincidences in frequent words.
                if common >= 3 and 8 * common >= min(len(a), len(b)):
                    pairs.add((short, long))

        # Evidence can be spread across forms with different prepositions.
        for (a, b), common in contexts.items():
            if common >= 3 and any(contexts.get((p + a, p + b), 0) >= 3 for p in PREFIXES):
                pairs.add((a, b))

        # Only remove a possible clitic when both stems occur independently.
        # Otherwise משקלות / משקולות would wrongly imply קלות / קולות.
        stems = set()
        for a, b in pairs:
            for _ in range(3):
                if (len(a) <= 4 or a[0] not in PREFIXES or a[1] != b[1]
                        or a[1:] not in observed or b[1:] not in observed):
                    break
                a, b = a[1:], b[1:]
            stems.add((a, b))

        # Extend a supported stem to attested plural forms when they also
        # share context. The suffix is retained on both sides.
        for a, b in list(stems):
            for suffix in ("ים", "ות"):
                if (a + suffix, b + suffix) in contexts:
                    stems.add((a + suffix, b + suffix))

        # For an unseen query the client can try a one-letter edit against
        # indexed titles, findings and frequent words from the document text.
        candidates = {w for w in observed if len(w) >= 4 and
                      (w in searchable or self.counts[w] >= 10)}
        # Retain rare, real words which could otherwise look like misspellings.
        # Exclude words not near a candidate to keep the browser index small.
        protected = set()
        for long in observed:
            for short in shorter_forms(long):
                if short in observed:
                    if long in candidates and short not in candidates:
                        protected.add(short)
                    if short in candidates and long not in candidates:
                        protected.add(long)
        return dict(pairs=sorted(stems), words=" ".join(sorted(candidates)),
                    protected=" ".join(sorted(protected)))
