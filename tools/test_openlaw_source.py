"""Offline tests. The 7z fixture contains only two synthetic UTF-8 source texts."""
from datetime import datetime, timezone
from email.message import Message
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import openlaw_source as source

FIXTURE = Path(__file__).resolve().parents[1] / 'tests' / 'fixtures' / 'openlaw'
CATALOG = (FIXTURE / 'sample.tsv').read_bytes()
ARCHIVE = (FIXTURE / 'sample.7z').read_bytes()


class Response(BytesIO):
    def __init__(self, url, data):
        super().__init__(data)
        self.status = 200
        self.url = url
        self.headers = Message()
        self.headers['Content-Type'] = 'application/octet-stream'
        self.headers['Content-Length'] = str(len(data))


def sample_snapshot(destination, changes=None, pins=None):
    inputs = {source.GUIDE: b'## Synthetic provider fixture\n', source.CATALOG: CATALOG,
              source.ARCHIVE: ARCHIVE}
    inputs.update(changes or {})

    def request(url, timeout):
        return Response(url, inputs[url.removeprefix(source.BASE)])

    with patch.object(source, 'build_opener') as opener, patch.object(source, 'datetime') as clock:
        opener.return_value.open.side_effect = request
        clock.now.return_value = datetime(2000, 1, 1, tzinfo=timezone.utc)
        return source.fetch(destination, pins)


class Snapshot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'snapshot'

    def test_replay_and_bytes(self):
        expected = sample_snapshot(self.path)
        with patch.object(source, 'build_opener', side_effect=AssertionError('network')):
            self.assertEqual(source.replay(self.path), expected)
        self.assertEqual(sample_snapshot(self.path.with_name('again')), expected)
        items = {x['filename']: x for x in expected['records']}
        first = items['first.txt']
        self.assertEqual(first['catalog_line'], 2)
        self.assertEqual(first['aliases'], ['שם קודם', 'כינוי "א"'])
        self.assertEqual(first['registry_id'], 111)
        self.assertIsNone(first['native_id'])
        self.assertIsNone(first['revision'])
        self.assertEqual(first['lines'], 3)
        self.assertIn(b'\r\n', source.read_source(self.path, first))
        self.assertIsNone(items['second.txt']['registry_id'])
        self.assertFalse(items['absent.txt']['readable'])
        with self.assertRaises(ValueError):
            source.read_source(self.path, items['absent.txt'])

    def test_foreign_keys_can_repeat_but_native_filenames_must_not(self):
        overlapping = CATALOG.replace(b'0000000', b'111')
        rows = source.catalog(overlapping)
        self.assertEqual([row['registry_id'] for row in rows.values()], [111, 111, 111])
        self.assertIsNone(source.catalog(CATALOG.replace((source.KNESSET + '111').encode(),
                                                        b''))['first.txt']['registry_id'])
        for alias in [b'FIRST.txt', b'first.txt', b'../first.txt', b'folder\\first.txt',
                      b'/first.txt', b'C:first.txt']:
            with self.subTest(alias=alias), self.assertRaises(ValueError):
                source.catalog(CATALOG.replace(b'second.txt', alias))

    def test_missing_catalog_rows_keep_bytes_without_guessing_title(self):
        result = sample_snapshot(self.path, {source.CATALOG: CATALOG.replace(b'second.txt', b'different.txt')})
        row = next(x for x in result['records'] if x['filename'] == 'second.txt')
        self.assertIsNone(row['catalog_line'])
        self.assertIsNone(row['title'])
        self.assertIsNone(row['registry_id'])
        self.assertTrue(row['readable'])

    def test_failed_downloads_leave_previous_snapshot_untouched(self):
        good = self.path.with_name('good')
        previous = sample_snapshot(good)
        with self.assertRaises(FileExistsError):
            sample_snapshot(good)
        for file, bad in [(source.CATALOG, b'<!doctype html>'),
                          (source.CATALOG, b'not a catalog'), (source.CATALOG, b'\xff\xfe'),
                          (source.GUIDE, b'<html>denied</html>'),
                          (source.ARCHIVE, b'no archive'), (source.ARCHIVE, ARCHIVE[:24])]:
            with self.subTest(file=file), self.assertRaises(ValueError):
                sample_snapshot(self.path, {file: bad})
            self.assertFalse(self.path.exists())
        with self.assertRaisesRegex(ValueError, 'checksum'):
            sample_snapshot(self.path, pins={source.CATALOG: '0' * 64})
        self.assertEqual(source.replay(good), previous)
        self.assertEqual(list(self.path.parent.iterdir()), [good])

    def test_wrong_archive_and_offsite_redirect(self):
        with self.assertRaisesRegex(ValueError, 'no matching'):
            sample_snapshot(self.path, {source.CATALOG: CATALOG.replace(b'.txt', b'x.txt')})
        with self.assertRaisesRegex(ValueError, 'redirect'):
            source.SameDirectory().redirect_request(None, None, 302, '', {}, 'https://example.org/file')

    def test_size_and_expansion_limits(self):
        for field in ('MAX_FILE', 'MAX_FILES', 'MAX_TOTAL'):
            with self.subTest(limit=field), patch.object(source, field, 1), self.assertRaises(ValueError):
                list(source.members(FIXTURE / 'sample.7z'))
        with patch.dict(source.LIMITS, {source.ARCHIVE: 1}), self.assertRaises(ValueError):
            sample_snapshot(self.path)
        self.assertFalse(self.path.exists())

    def test_invalid_source_encoding(self):
        with patch.object(source, 'members', return_value=[('first.txt', b'\xff')]), self.assertRaises(ValueError):
            sample_snapshot(self.path)
        self.assertFalse(self.path.exists())

    def test_replay_rejects_modified_inputs_and_metadata(self):
        with self.assertRaises(ValueError):
            source.replay(self.path)
        result = sample_snapshot(self.path)
        manifest = self.path / 'manifest.json'
        for bad in [dict(result, records=[]), dict(result, files={}), {}]:
            manifest.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):
                source.replay(self.path)
        manifest.write_text(json.dumps(result))
        row = result['records'][0]
        page = self.path / 'pages' / row['sha256']
        page.rename(page.with_name('elsewhere'))
        page.symlink_to(page.with_name('elsewhere'))
        with self.assertRaises(ValueError):
            source.replay(self.path)
        with self.assertRaises(ValueError):
            source.read_source(self.path, row)
        page.unlink()
        page.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            source.replay(self.path)
        with self.assertRaises(ValueError):
            source.read_source(self.path, row)
        (self.path / source.ARCHIVE).write_bytes(b'damaged')
        with self.assertRaisesRegex(ValueError, 'source_files.7z'):
            source.replay(self.path)


if __name__ == '__main__':
    unittest.main()
