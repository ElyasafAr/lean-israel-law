"""Index Hebrew words from the same Wikisource source pages as the catalog.

Use --families after editing hebrew_families.txt. It needs only committed files.

Run after fetch.py --wikisource. JS loads only the relevant buckets on demand.
The catalog position is the posting ID. A manifest binds the index to its rows.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from hebrew_spelling import SpellingIndex, PREFIXES, reviewed_spellings
from parse import COMMENT, LINK, SECTION, HEADING, parse_section_head

ROOT = Path(__file__).resolve().parents[1]
STRIP = re.compile(r"""["'׳״“”\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7\u200e\u200f\u202a-\u202e\u2066-\u2069]""")
WORD = re.compile('[א-ת]{3,}')
MARKUP = re.compile(r'<[^>]*>|\[https?://\S+')


def bucket(word):
    # Co-locate prefixed forms so the browser needs one request per word.
    while len(word) > 3 and word[0] in PREFIXES:
        word = word[1:]
    h = 0
    for char in word:
        h = (h * 31 + ord(char)) % 256
    return f'{h:02x}'


def occurrences(text):
    section = ''
    for raw in COMMENT.sub('', text).splitlines():
        if raw.startswith(('<שם', '<מאגר', '<סיום', '<פרסום')):
            continue
        if HEADING.match(raw):
            section = ''
        match = SECTION.match(raw)
        if match:
            section, raw = parse_section_head(match[1])
        raw = LINK.sub(lambda m: m[2] if m[2] is not None else m[1], raw)
        for word in WORD.findall(STRIP.sub('', MARKUP.sub(' ', raw))):
            yield word, section or ''


def signature(laws):
    return hashlib.sha256(json.dumps([row[0] for row in laws], ensure_ascii=False).encode()).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def families(out, *, report=False):
    """Reviewed spellings found in this index.

    Keep them out of the manifest. Finding IDs include its digest, so a new
    spelling there would expire human decisions about unrelated findings.
    """
    observed = {word for path in out.glob('[0-9a-f][0-9a-f].json')
                for word in json.loads(path.read_text(encoding='utf-8'))}
    learned = json.loads((out / 'spelling.json').read_text(encoding='utf-8'))
    candidates = set(learned['words'].split())
    reviewed = reviewed_spellings(observed | candidates, candidates)
    # Drop only exact duplicates. Partial overlaps must not join unrelated words.
    pairs = {tuple(sorted(pair)) for pair in learned["pairs"]}
    duplicates = pairs.intersection(reviewed["families"])
    if report and duplicates:
        print(f"Already learned {len(duplicates)} pairs:", " ".join("/".join(pair) for pair in sorted(duplicates)))
    reviewed["families"] = [group for group in reviewed["families"] if group not in duplicates]
    return reviewed


def build(laws, out, source=ROOT / 'source/wikisource', reports=ROOT / 'results'):
    manifest = json.loads((source / 'manifest.json').read_text(encoding='utf-8'))
    pages = {page['title'].split(':', 1)[1]: page for page in manifest}
    shards = {f'{i:02x}': {} for i in range(256)}
    revisions = []
    spelling = SpellingIndex()
    titles = {row[0] for row in laws}
    searchable = {w for row in laws for name in row[:2] for w in WORD.findall(STRIP.sub('', name))}
    for report in reports.glob('*.csv'):
        searchable.update(WORD.findall(STRIP.sub('', report.read_text(encoding='utf-8'))))
    for i, row in enumerate(laws):
        page = pages[row[0]]
        text = (source / 'pages' / f"{page['pageid']}.txt").read_text(encoding='utf-8')
        revisions.append(page['revid'])
        words, first = [], {}
        for word, section in occurrences(text):
            words.append(word)
            first.setdefault(word, section)
        spelling.add(words)
        for word, count in Counter(words).items():
            shards[bucket(word)].setdefault(word, []).extend([i, count, first[word]])
    out.mkdir(parents=True, exist_ok=True)
    redirects = json.loads((source / 'redirects.json').read_text(encoding='utf-8'))
    variants = spelling.data(titles, redirects, searchable)
    spelling_path = out / 'spelling.json'
    write(spelling_path, variants)
    print('Learned', len(variants['pairs']), 'spelling pairs')
    digests = {}
    for key, terms in shards.items():
        path = out / (key + '.json')
        write(path, terms)
        digests[key] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(out / 'manifest.json', dict(catalog=signature(laws), revisions=revisions, hashes=digests,
          spelling_sha256=hashlib.sha256(spelling_path.read_bytes()).hexdigest(),
          latest=max(p['timestamp'] for p in manifest)[:10],
          source='https://he.wikisource.org/wiki/ויקיטקסט:ספר_החוקים_הפתוח',
          license='https://creativecommons.org/licenses/by-sa/4.0/'))
    write(out / 'families.json', families(out))
    print('Indexed', len(laws), 'texts and', sum(map(len, shards.values())), 'word forms')


def validate(laws, out):
    metadata = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
    if (metadata['catalog'] != signature(laws) or len(metadata['revisions']) != len(laws)
            or set(metadata['hashes']) != {f'{i:02x}' for i in range(256)}):
        raise ValueError('Rebuild the search index for the current catalog')
    if hashlib.sha256((out / 'spelling.json').read_bytes()).hexdigest() != metadata['spelling_sha256']:
        raise ValueError('Stale Hebrew spelling index')
    for key, expected in metadata['hashes'].items():
        if hashlib.sha256((out / (key + '.json')).read_bytes()).hexdigest() != expected:
            raise ValueError(f'Stale search bucket {key}')
    # JSON has no tuples, so compare the serialized form.
    expected = json.loads(json.dumps(families(out)))
    if json.loads((out / 'families.json').read_text(encoding='utf-8')) != expected:
        raise ValueError('Run python3 tools/search_index.py --families')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--families', action='store_true',
                        help='Refresh reviewed spellings without the source pages')
    args = parser.parse_args()
    data = ROOT / 'docs/data'
    laws = json.loads((data / 'laws.json').read_text(encoding='utf-8'))
    if args.families:
        write(data / 'search/families.json', families(data / 'search', report=True))
    else:
        build(laws, data / 'search')
    validate(laws, data / 'search')
