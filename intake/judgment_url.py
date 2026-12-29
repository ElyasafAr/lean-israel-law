"""Import public judgment text from a supported publisher, never its AI summary."""
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
from html.parser import HTMLParser
from http.client import HTTPSConnection, HTTPException
import re
from threading import BoundedSemaphore
import time
from urllib.parse import quote, unquote, urlsplit

from . import discovery, layers, obligations, provisions, ruling_ai
from .service import Error, require

HOST = "bagats.org.il"
MAX_BYTES = 2_000_000
DOWNLOADS = BoundedSemaphore(2)
UNSUPPORTED = "Use a public Bagats judgment URL."
MISSING = "Cannot identify the judgment. Paste the passage instead."
NO_LAW = "No unambiguous encoded provision. Choose a section and paste the passage."


def location(reference):
    require(isinstance(reference, str) and 0 < len(reference) <= 800
            and not re.search(r"[\x00-\x20\\\x7f]", reference), UNSUPPORTED)
    try:
        parts = urlsplit(reference)
        path = unquote(parts.path, errors="strict")
    except ValueError as exc:
        raise Error(400, UNSUPPORTED) from exc
    require(parts.scheme == "https" and parts.netloc.lower() == HOST and not parts.query
            and re.fullmatch(r"/judgments/[א-תa-zA-Z0-9_-]{1,60}/[א-תa-zA-Z0-9_-]{1,140}\.html", path),
            UNSUPPORTED)
    return path


def download(path):
    # The connection authority is constant. No redirects, cookies or browser headers.
    client = HTTPSConnection(HOST, timeout=6)
    try:
        end = time.monotonic() + 12
        client.request("GET", quote(path), headers={"Accept": "text/html", "User-Agent": "LeanIsraelLaw/1.0"})
        response = client.getresponse()
        require(response.status == 200 and response.headers.get_content_type() == "text/html"
                and response.getheader("Content-Encoding", "identity") == "identity", MISSING, 422)
        data = bytearray()
        while chunk := response.read1(65536):
            data.extend(chunk)
            require(len(data) <= MAX_BYTES and time.monotonic() < end, MISSING, 422)
        return data.decode("utf-8")
    except (OSError, HTTPException, UnicodeError) as exc:
        raise Error(502, "Cannot read this judgment now.") from exc
    finally:
        client.close()


class JudgmentPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.dates = set()
        self.depth = 0
        self.skip = 0
        self.text = []
        self.found = False

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag in ("script", "style", "template", "noscript"):
            self.skip += 1
        if self.skip:
            return
        if tag == "time" and fields.get("datetime"):
            self.dates.add(fields["datetime"][:10])
        if tag == "div":
            if self.depth:
                self.depth += 1
            elif "full-text-body" in (fields.get("class") or "").split():
                require(not self.found, MISSING, 422)
                self.depth = 1
                self.found = True
        if self.depth and tag in ("br", "p", "div"):
            self.text.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "template", "noscript") and self.skip:
            self.skip -= 1
        elif not self.skip and self.depth and tag == "div":
            self.depth -= 1

    def handle_data(self, text):
        if self.depth and not self.skip:
            self.text.append(text)


def parse(page):
    parser = JudgmentPage()
    parser.feed(page)
    parser.close()
    raw = "".join(parser.text).strip()
    require(parser.found and not parser.depth and len(parser.dates) == 1 and 80 < len(raw) <= 450000,
            MISSING, 422)
    day, = parser.dates
    try:
        require(date.fromisoformat(day) <= date.today(), MISSING, 422)
    except ValueError as exc:
        raise Error(422, MISSING) from exc
    heading = re.search(r"(?m)^\s*(?:פסק[ \-־]דין|החלטה)\s*$", raw)
    docket = discovery.DOCKET.search(raw[:600])
    court = raw.splitlines()[0].strip()
    require(heading and docket and docket.start() < heading.start() and len(court) <= 150
            and re.search(r"בית (?:המשפט|הדין)|ביהמ", court), MISSING, 422)
    return dict(court=re.sub("^בבית ", "בית ", court),
                case=docket[0], date=day), raw[heading.end():].strip()


def sentences(text):
    paragraph = None
    for line in text.splitlines():
        line = " ".join(line.split())
        number = re.match(r"^(\d{1,3})\.\s+(?!\()", line)
        if number:
            paragraph = number[1]
            line = line[number.end():]
        for sentence in re.split(r"(?<=[.!?;])\s+", line):
            if sentence:
                yield paragraph, sentence


def principal(service, text):
    # Resolve an explicit name against the encoded body, excluding same-numbered schedules.
    index = defaultdict(lambda: defaultdict(list))
    for key, _, label, _ in service.sections:
        p = service.queue[key]
        if p["context"] == "body":
            name = discovery.normalize(p["title"].split(",")[0])
            index[label][name].append((key, p["source"]))
    counts = Counter(key for key, _, _ in discovery.matches(text, index))
    require(counts, NO_LAW, 422)
    frequency = Counter(m[1] for m in provisions.REFERENCE.finditer(text))

    def rank(key):
        return counts[key], frequency[service.queue[key]["label"]]

    best = max(counts, key=rank)
    require(sum(rank(k) == rank(best) for k in counts) == 1, NO_LAW, 422)
    return best


def passages(rows, info):
    # Rank citation sentences near the disposition. Preserve the actual order,
    # surrounding limitations and deadline together, with original paragraph pins.
    orders = [i for i, (_, s) in enumerate(rows)
              if re.search(r"מורים אנו|אנו מורים|אני מורה|עושים .{0,25}צו מוחלט|ניתן בזה צו|הננו מורים", s)
              and not obligations.DOUBT.search(s)]
    end = orders[-1] if orders else len(rows)
    name = info["title"].split(",")[0]
    matches = {}
    for i, (_, sentence) in enumerate(rows):
        if len(sentence) > 850 or re.search(r"צו על[־ -]תנאי|ליתן טעם|לטענת", sentence):
            continue
        for m in provisions.REFERENCE.finditer(sentence):
            tail = sentence[m.end():].strip()
            named = re.match(r"ל(?:חוק|פקודת|תקנות)\s+([א-ת]+)", tail)
            related = named and ruling_ai.words(named[1]) & ruling_ai.words(name)
            if named and not related:
                continue
            if m[1] != info["label"] and not (related and m[2]):
                continue
            score = (bool(related), bool(m[2]), i <= end, -abs(i-end))
            matches[m[1]] = max(matches.get(m[1], (score, i)), (score, i))
    require(info["label"] in matches, NO_LAW, 422)
    picks = {matches.pop(info["label"])[1]}
    picks.update(i for _, i in sorted(matches.values(), reverse=True)[:provisions.LIMIT-1])
    if orders:
        require(len(rows[end][1]) <= 850, MISSING, 422)
        for i in range(max(0, end-2), min(end+4, len(rows))):
            if rows[i][0] == rows[end][0] and len(rows[i][1]) <= 850:
                picks.add(i)
                if i >= end and obligations.TIME.search(rows[i][1].rstrip(".;")):
                    break
    else:
        for i, (_, s) in reversed(list(enumerate(rows))):
            if len(s) <= 600 and (obligations.ORDER.search(s) or ruling_ai.grammar(s)[2]):
                picks.add(i)
                if len(picks) >= 7:
                    break
    selected = [dict(paragraph=rows[i][0], text=rows[i][1]) for i in sorted(picks)]
    require(sum(len(x["text"])+1 for x in selected) <= 8000, MISSING, 422)
    return selected


def prepare(service, data):
    require(getattr(service, "section_ai", False), "Model unavailable.", 409)
    require(set(data) == {"reference", "language"} and data["language"] in ("he", "en"), UNSUPPORTED)
    path = location(data["reference"])
    require(DOWNLOADS.acquire(blocking=False), "Try again shortly.", 429)
    try:
        fields, text = parse(download(path))
    finally:
        DOWNLOADS.release()
    info, _ = layers.read(service, principal(service, text))
    rows = list(sentences(text))
    selected = passages(rows, info)
    pins = list(dict.fromkeys(x["paragraph"] for x in selected if x["paragraph"]))
    citation = ("פסקאות " + ", ".join(pins)) if pins else "קטעים מגוף פסק הדין"
    payload = dict(fields, track="link", position="infer", language=data["language"],
                   reference=f"https://{HOST}{path}", citation=citation, opinion="",
                   passage="\n".join(x["text"] for x in selected),
                   **{key: info[key] for key in ("target", "source", "draft")})
    return payload, dict(paragraphs=[x["paragraph"] for x in selected], digest=sha256(text.encode()).hexdigest())
