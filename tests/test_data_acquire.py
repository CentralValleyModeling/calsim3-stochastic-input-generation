"""Check acquire's exit status without contacting Box."""

import io
import json
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import data_management as data


class AcquireTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.dest = root / 'data'
        links = root / 'links.json'
        links.write_text(json.dumps({'_comment': 'metadata', 'BASE/linked': 'test',
                                     'BASE/unpublished': '', 'GENERATED/module': 'test'}))
        self.enterContext(patch.object(data, 'LINKS_FILE', links))
        self.enterContext(patch.dict(data.os.environ, {data.BOX_TOKEN_ENV: ''}))
        self.stream = self.enterContext(patch.object(data, '_box_stream', side_effect=OSError('offline')))

    def acquire(self, *args):
        argv = ['data_management.py', 'acquire', '--data-dir', str(self.dest), *args]
        with patch.object(sys, 'argv', argv), redirect_stdout(io.StringIO()) as log:
            try:
                data.main()
            except SystemExit as exc:
                return exc.code, log.getvalue()
        return 0, log.getvalue()

    def test_failed_download_returns_failure(self):
        status, log = self.acquire('BASE/linked')
        self.stream.assert_called_once()
        self.assertIn('1 failed', log)
        self.assertEqual(status, 1)

    def test_unknown_and_unpublished_requests_fail_even_in_a_mixed_preview(self):
        status, log = self.acquire('--dry-run', 'BASE/linked', 'BASE/unknown', 'BASE/unpublished')
        self.assertEqual(status, 1)
        for key in ('BASE/linked', 'BASE/unknown', 'BASE/unpublished'):
            self.assertIn(key, log)
        self.stream.assert_not_called()
        self.assertFalse(self.dest.exists())

    def test_no_requested_links_available(self):
        for key in ('BASE/unknown', 'BASE/unpublished'):
            with self.subTest(key=key):
                status, log = self.acquire(key)
                self.assertEqual(status, 1)
                self.assertIn(key, log)
        self.stream.assert_not_called()

    def test_bulk_preview_counts_unpublished_entries_separately(self):
        status, log = self.acquire('--dry-run', '--base-only')
        self.assertEqual(status, 0)
        self.assertIn('1 unpublished', log)
        self.assertIn('BASE/linked', log)
        self.assertNotIn('GENERATED/module', log)
        self.stream.assert_not_called()
        self.assertFalse(self.dest.exists())

    def test_bulk_skips_unpublished_and_keeps_existing_files(self):
        folder = self.dest / 'BASE/linked'
        folder.mkdir(parents=True)
        (folder / 'input.csv').touch()
        status, log = self.acquire('--base-only')
        self.assertEqual(status, 0)
        self.assertIn('[exists]', log)
        self.assertIn('0 fetched, 1 existing', log)
        self.assertIn('1 unpublished', log)
        self.stream.assert_not_called()

    def test_bulk_failure_does_not_prevent_other_extractions(self):
        def local_zip(url, dest, token, label):
            if label == 'BASE/linked':
                dest.write_bytes(b'invalid zip')
            else:
                with zipfile.ZipFile(dest, 'w') as archive:
                    archive.writestr('example.csv', 'Year,Month,Value\n')

        self.stream.side_effect = local_zip
        status, log = self.acquire()
        self.assertEqual(status, 1)
        self.assertIn('1 fetched, 0 existing, 1 unpublished, 0 unavailable, 1 failed', log)
        self.assertTrue((self.dest / 'GENERATED/module/example.csv').is_file())
        self.assertFalse(list(self.dest.rglob('*.zip.tmp')))
