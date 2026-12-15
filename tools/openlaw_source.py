"""Opt-in OpenLawIL source snapshots. Nothing in a normal build calls fetch()."""
import argparse
import csv
import ctypes as c
import ctypes.util
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import stat
import tempfile
import unicodedata
from urllib.request import build_opener, HTTPRedirectHandler

BASE = 'https://olaw.org.il/SRC/'
VERSION = 1
MIB = 1 << 20
GUIDE, CATALOG, ARCHIVE = 'source_desc.md', 'source_list.tsv', 'source_files.7z'
LIMITS = {GUIDE: MIB, CATALOG: 16 * MIB, ARCHIVE: 64 * MIB}
MAX_FILES, MAX_FILE, MAX_TOTAL = 15000, 16 * MIB, 512 * MIB
HEADER = ['File Name', 'Type', 'Name', 'Other Names', 'Wikisource URL', 'Knesset URL']
MIMES = {'application/octet-stream', 'text/plain', 'text/tab-separated-values', 'text/markdown'}
ARCHIVE_MIMES = {'application/octet-stream', 'application/x-7z-compressed'}
KNESSET = 'https://main.knesset.gov.il/Activity/Legislation/Laws/Pages/LawPrimary.aspx?lawitemid='


def digest(data):
    return hashlib.sha256(data).hexdigest()


def key(name):
    # Colons occur in Hebrew Basic Law filenames. No archive name becomes a path.
    if (not name.endswith('.txt') or len(name) > 255 or '/' in name or '\\' in name
            or re.match(r'[A-Za-z]:', name) or any(ord(x) < 32 for x in name)):
        raise ValueError(f'unsafe source filename {name!r}')
    return unicodedata.normalize('NFC', name).casefold()


def utf8(data):
    text = data.decode('utf-8-sig')
    if not text.strip() or '\0' in text or re.match(r'\s*<(?:!doctype|html|head|body)\b', text, re.I):
        raise ValueError('expected non-empty UTF-8 source data')
    return text


def catalog(data):
    rows = csv.reader(io.StringIO(utf8(data)), delimiter='\t', quoting=csv.QUOTE_NONE)
    if next(rows, None) != HEADER:
        raise ValueError('unexpected OpenLawIL catalog header')
    result = {}
    for line, row in enumerate(rows, 2):
        if len(row) != len(HEADER) or len(result) >= MAX_FILES:
            raise ValueError(f'invalid catalog row or size at line {line}')
        name, kind, title, aliases, wiki, url = row
        identifier = key(name)
        if identifier in result:
            raise ValueError(f'duplicate catalog filename at line {line}')
        if not title.strip() or (wiki and not wiki.startswith('https://he.wikisource.org/wiki/')):
            raise ValueError(f'invalid catalog metadata at line {line}')
        match = re.fullmatch(re.escape(KNESSET) + r'([0-9]{1,18})', url)
        if url and not match:
            raise ValueError(f'unknown registry URL at line {line}')
        # A registry ID is a foreign key. Multiple texts can legitimately cite it.
        result[identifier] = dict(filename=name, kind=kind, title=title,
                                  aliases=[x.strip() for x in aliases.split(';') if x.strip()],
                                  wikisource_url=wiki or None, catalog_line=line,
                                  registry_url=url or None,
                                  registry_id=(int(match[1]) or None) if match else None)
    if not result:
        raise ValueError('empty catalog')
    return result


def members(path):
    """Read only 7z regular files via the system libarchive. Never invoke its extract API."""
    library = ctypes.util.find_library('archive')
    if not library:
        raise RuntimeError('install libarchive with 7zip support (tools/OPENLAW.md)')
    lib = c.CDLL(library)
    ptr, string, num = c.c_void_p, c.c_char_p, c.c_int

    def bind(name, result, *args):
        function = getattr(lib, 'archive_' + name)
        function.restype, function.argtypes = result, args
        return function

    new = bind('read_new', ptr)
    free = bind('read_free', num, ptr)
    support = bind('read_support_format_7zip', num, ptr)
    start = bind('read_open_filename', num, ptr, string, c.c_size_t)
    advance = bind('read_next_header', num, ptr, c.POINTER(ptr))
    filename = bind('entry_pathname_utf8', string, ptr)
    kind = bind('entry_filetype', c.c_uint, ptr)
    link = bind('entry_hardlink', ptr, ptr)
    encrypted = bind('entry_is_encrypted', num, ptr)
    size = bind('entry_size', c.c_int64, ptr)
    read = bind('read_data', c.c_ssize_t, ptr, ptr, c.c_size_t)
    reader, entry = new(), ptr()
    if not reader:
        raise RuntimeError('cannot initialize libarchive')
    total, seen = 0, set()
    try:
        if support(reader) or start(reader, bytes(path), 65536):
            raise ValueError('cannot open 7z archive')
        while True:
            status = advance(reader, c.byref(entry))
            if status == 1:  # ARCHIVE_EOF
                break
            if status or kind(entry) != stat.S_IFREG or link(entry) or encrypted(entry):
                raise ValueError('damaged, encrypted or non-regular archive member')
            name = (filename(entry) or b'').decode('utf-8')
            identifier = key(name)
            if identifier in seen:
                raise ValueError(f'duplicate archive member {name!r}')
            seen.add(identifier)
            length = size(entry)
            total += length
            if len(seen) > MAX_FILES or not 0 < length <= MAX_FILE or total > MAX_TOTAL:
                raise ValueError('archive expansion limit exceeded or invalid size')
            buf = c.create_string_buffer(length + 1)
            count = read(reader, buf, length + 1)
            if count != length:
                raise ValueError(f'truncated or oversized member {name!r}')
            yield name, buf.raw[:count]
        if not seen:
            raise ValueError('empty archive')
    finally:
        free(reader)


def records(root, write=False):
    index = catalog((root / CATALOG).read_bytes())
    pages = root / 'pages'
    if write:
        pages.mkdir(mode=0o700)
    elif pages.is_symlink() or not pages.is_dir():
        raise ValueError('missing or invalid pages directory')
    matched = False
    for name, data in members(root / ARCHIVE):
        lines = len(utf8(data).splitlines())
        sha = digest(data)
        page = pages / sha
        if write and not page.exists():
            page.write_bytes(data)
        elif (page.is_symlink() or not page.is_file()
              or page.stat().st_size != len(data) or page.read_bytes() != data):
            raise ValueError(f'inconsistent extracted source {name!r}')
        row = index.pop(key(name), None)
        if row is None:
            row = dict(filename=name, kind=None, title=None, aliases=[], wikisource_url=None,
                       catalog_line=None, registry_url=None, registry_id=None)
        elif row['filename'] != name:
            raise ValueError('archive and catalog filenames differ')
        else:
            matched = True
        yield dict(row, native_id=None, revision=None, sha256=sha, bytes=len(data),
                   lines=lines, readable=True)
    if not matched:
        raise ValueError('archive has no matching catalog entries')
    for row in index.values():
        yield dict(row, native_id=None, revision=None, sha256=None, bytes=None,
                   lines=None, readable=False)


def read_source(snapshot, record):
    """Get original source bytes by a record returned from replay()."""
    sha = record['sha256']
    if not sha or not re.fullmatch('[0-9a-f]{64}', sha):
        raise ValueError('missing or invalid source digest')
    path = Path(snapshot) / 'pages' / sha
    if path.parent.is_symlink() or path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_FILE:
        raise ValueError('invalid source file')
    data = path.read_bytes()
    if digest(data) != sha:
        raise ValueError('source digest mismatch')
    return data


class SameDirectory(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith(BASE):
            raise ValueError('unexpected OpenLawIL redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(root, name, expected=None):
    url = BASE + name
    path = root / name
    opener = build_opener(SameDirectory())
    opener.addheaders = [
        ('User-Agent', 'lean-israel-law/1.0 (source comparison; +https://github.com/matanpaul/lean-israel-law)')]
    with opener.open(url, timeout=90) as response:
        mime = response.headers.get_content_type()
        allowed = ARCHIVE_MIMES if name == ARCHIVE else MIMES
        if (response.status != 200 or not response.headers.get('Content-Type')
                or mime not in allowed or not response.url.startswith(BASE)):
            raise ValueError(f'unexpected response for {url}')
        length = response.headers.get('Content-Length')
        if length and not 0 < int(length) <= LIMITS[name]:
            raise ValueError(f'invalid content length for {url}')
        with path.open('xb') as output:
            for block in iter(lambda: response.read(65536), b''):
                if output.tell() + len(block) > LIMITS[name]:
                    raise ValueError(f'size limit exceeded for {url}')
                output.write(block)
        data = path.read_bytes()
        if not data or (length and len(data) != int(length)):
            raise ValueError(f'incomplete response for {url}')
        if name == ARCHIVE:
            if not data.startswith(b"7z\xbc\xaf\x27\x1c"):
                raise ValueError('invalid 7z signature')
        elif name == CATALOG:
            catalog(data)
        elif not utf8(data).startswith('## '):
            raise ValueError('unexpected format guide')
        sha = digest(data)
        if expected and expected.lower() != sha:
            raise ValueError(f'checksum mismatch for {url}')
        return dict(requested_url=url, final_url=response.url, bytes=len(data), sha256=sha,
                    retrieved_utc=datetime.now(timezone.utc).isoformat(),
                    last_modified=response.headers.get('Last-Modified'), content_type=mime)


def manifest(root, files, write=False):
    snapshot_id = digest(json.dumps({k: v['sha256'] for k, v in files.items()}, sort_keys=True).encode())
    return dict(provider='OpenLawIL', adapter_version=VERSION, snapshot_id=snapshot_id,
                published_revision=None, licence=None, files=files, records=list(records(root, write)))


def fetch(destination, checksums=None):
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        root = Path(tmp) / 'snapshot'
        root.mkdir(mode=0o700)
        files = {name: download(root, name, (checksums or {}).get(name)) for name in LIMITS}
        result = manifest(root, files, write=True)
        (root / 'manifest.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)
        root.rename(destination)
    return result


def replay(snapshot):
    """Verify raw inputs and extracted files against the manifest, entirely offline."""
    root = Path(snapshot)
    path = root / 'manifest.json'
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 64 * MIB:
        raise ValueError('missing or invalid OpenLawIL manifest')
    saved = json.loads(path.read_text(encoding='utf-8'))
    files = saved.get('files') if isinstance(saved, dict) else None
    if not isinstance(files, dict) or set(files) != set(LIMITS):
        raise ValueError('incomplete snapshot')
    for name, limit in LIMITS.items():
        data, meta = root / name, files[name]
        allowed = ARCHIVE_MIMES if name == ARCHIVE else MIMES
        if (not isinstance(meta, dict) or data.is_symlink() or not data.is_file()
                or not 0 < data.stat().st_size <= limit or meta.get('bytes') != data.stat().st_size
                or digest(data.read_bytes()) != meta.get('sha256') or 'last_modified' not in meta
                or meta.get('requested_url') != BASE + name or not str(meta.get('final_url')).startswith(BASE)
                or meta.get('content_type') not in allowed or not meta.get('retrieved_utc')
                or datetime.fromisoformat(meta['retrieved_utc']).tzinfo != timezone.utc):
            raise ValueError(f'input mismatch for {name}')
    if saved != manifest(root, files):
        raise ValueError('inconsistent snapshot manifest')
    return saved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    get = commands.add_parser('fetch')
    get.add_argument('snapshot', type=Path)
    get.add_argument('--checksums', type=Path, help='JSON object mapping all three filenames to SHA-256')
    commands.add_parser('replay').add_argument('snapshot', type=Path)
    args = parser.parse_args()
    if args.command == 'fetch':
        pins = None
        if args.checksums:
            pins = json.loads(args.checksums.read_text(encoding='utf-8'))
            if set(pins) != set(LIMITS) or not all(re.fullmatch('[0-9a-fA-F]{64}', x) for x in pins.values()):
                parser.error('expected three named SHA-256 checksums')
        result = fetch(args.snapshot, pins)
    else:
        result = replay(args.snapshot)
    print(result['snapshot_id'], len(result['records']), 'records')


if __name__ == '__main__':
    main()
