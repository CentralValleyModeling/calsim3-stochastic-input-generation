"""Exercise Product B restarts without running the external model."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from mod_forcing.inflows import _2_run_product as runner
from utils import paths


class InflowResumeTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(paths, 'get_generated_dir', return_value=root))
        self.enterContext(patch.object(runner, '_gen', paths.get_module_generated_dir('mod_forcing/inflows')))
        self.folder = root / 'segments_run'
        self.output = paths.get_model_arc_flows('B')
        self.model = self.enterContext(patch.object(runner, 'load')).return_value
        self.model.FORCINGS = {'B': 'wgen_product_b'}
        self.model.check_environment.return_value = {'ok': True}
        self.model.inputs.return_value = []
        self.model.run.side_effect = InterruptedError('stopped after one segment')
        self.enterContext(patch.object(runner, 'check_g2', return_value={'inputs': 1, 'pass': True}))

    def start(self, clean):
        self.model.version.return_value = {'version': paths.get_inflow_pin(),
                                           'modified': [] if clean else [' M model.py']}
        args = ['_2_run_product.py', '--forcing', 'B', '--run-dir', str(self.folder)]
        if not clean:
            args.append('--allow-dirty')
        with patch.object(sys, 'argv', args):
            runner.main()

    def test_dirty_run_cannot_resume_as_clean(self):
        with self.assertRaises(InterruptedError):
            self.start(clean=False)
        self.output.write_text('previous output')
        record = self.folder / 'run_folder.json'
        before = record.read_bytes()
        with self.assertRaisesRegex(SystemExit, 'empty folder'):
            self.start(clean=True)
        self.assertEqual(self.model.run.call_count, 1)
        self.assertEqual(record.read_bytes(), before)
        self.assertEqual(self.output.read_text(), 'previous output')

    def test_clean_run_can_resume_only_as_clean(self):
        for _ in range(2):
            with self.assertRaises(InterruptedError):
                self.start(clean=True)
        with self.assertRaisesRegex(SystemExit, 'empty folder'):
            self.start(clean=False)

    def test_unknown_original_status_requires_a_new_folder(self):
        with self.assertRaises(InterruptedError):
            self.start(clean=True)
        record = self.folder / 'run_folder.json'
        saved = json.loads(record.read_text())
        saved.pop('model_clean', None)
        record.write_text(json.dumps(saved))
        with self.assertRaisesRegex(SystemExit, 'empty folder'):
            self.start(clean=True)

    def test_run_folder_cannot_be_inside_the_output_being_replaced(self):
        self.folder = self.output.parent / 'saved'
        self.output.parent.mkdir(parents=True)
        self.output.write_text('previous output')
        with self.assertRaisesRegex(SystemExit, 'outside'):
            self.start(clean=True)
        self.assertEqual(self.output.read_text(), 'previous output')

    def test_new_output_cannot_delete_the_run_record(self):
        self.folder = self.output.parent / 'saved'
        with self.assertRaisesRegex(SystemExit, 'outside'):
            self.start(clean=True)
        self.model.run.assert_not_called()
