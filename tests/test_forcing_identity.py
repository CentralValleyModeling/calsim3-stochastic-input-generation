"""Check the latest full G2 results before running or reusing the inflow model."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mod_forcing.inflows import _2_run_product as runner
from utils import paths


class ForcingIdentityTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(paths, 'get_generated_dir', return_value=self.folder))
        self.enterContext(patch.object(paths, 'get_inflow_model', return_value='sacsma'))
        root = paths.get_module_generated_dir('mod_forcing/inflows')

        self.identity = (root / 'output' / '_1_build_forcing' / paths.CLIMATE_SETS['B']['wgen']
                         / 'forcing_identity.csv')
        self.identity.parent.mkdir(parents=True)
        self.hashes = {'segment.nc': 'abc'}
        self.manifest = {'forcing': 'B', 'inflow_model': 'sacsma', 'model_clean': True,
                         'model_pin': paths.get_inflow_pin(), 'gates': {'G2': {'pass': True}},
                         'files': {'inputs': list(self.hashes)}, 'sha256': self.hashes}
        (self.folder / paths.INFLOW_PROVENANCE).write_text(json.dumps(self.manifest))

    def write_check(self, precipitation):
        self.identity.write_text('input,variable,input_sha256,pass\n' + precipitation +
                                 'segment.nc,tmin,abc,True\nsegment.nc,tmax,abc,True\n')

    def test_failed_recheck_invalidates_an_earlier_pass(self):
        self.write_check('segment.nc,prcp,abc,True\n')
        self.assertEqual(paths.require_pinned_run(self.folder, refined=False), self.manifest)
        self.write_check('segment.nc,prcp,abc,False\n')
        with self.assertRaisesRegex(RuntimeError, 'G2'):
            paths.require_pinned_run(self.folder, refined=False)

    def test_reject_incomplete_or_inconsistent_checks(self):
        for row in ('', 'segment.nc,prcp,abc,\n', 'segment.nc,prcp,abc,unknown\n',
                    'segment.nc,prcp,other,True\n', 'segment.nc,prcp,abc,True\n' * 2):
            self.write_check(row)
            with self.subTest(row=row, stage='reuse'), self.assertRaisesRegex(RuntimeError, 'G2'):
                paths.require_pinned_run(self.folder, refined=False)
            with self.subTest(row=row, stage='run'), self.assertRaisesRegex(SystemExit, 'G2'):
                runner.check_g2('B', self.hashes)

    def test_vic_also_requires_wind(self):
        self.write_check('segment.nc,prcp,abc,True\n')
        with patch.object(paths, 'get_inflow_model', return_value='vic'):
            with self.assertRaisesRegex(SystemExit, 'wind'):
                runner.check_g2('B', self.hashes)
            with self.identity.open('a') as fh:
                fh.write('segment.nc,wind,abc,True\n')
            self.assertEqual(runner.check_g2('B', self.hashes), {'inputs': 1, 'pass': True})
