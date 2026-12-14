"""Check required delivery folders without touching the generated data."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from utils import check_outputs, paths
from utils.wgen_calendar import wy_months


class DeliveryFolderTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(paths, 'get_generated_dir', return_value=root))
        self.enterContext(patch.object(check_outputs, 'get_generated_dir', return_value=root))
        self.log = self.enterContext(redirect_stdout(io.StringIO()))

    def populate(self, product):
        tag = paths.DELIVERY[product]['tag']
        for module, folder in paths.delivery_dirs(product).items():
            folder.mkdir(parents=True, exist_ok=True)
            df = wy_months(1922, 1922).assign(Value=1.0)
            df['Part B'], df['Part C'] = module, 'FLOW'
            df.to_csv(folder / f'{module}_{tag}_1922_1922.csv', index=False)

    def test_missing_tree_fails_for_both_sets(self):
        self.assertEqual(check_outputs.main([]), 1)
        for product in paths.DELIVERY:
            for folder in paths.delivery_dirs(product).values():
                self.assertIn(f'{check_outputs.rel(folder)}: missing delivery folder', self.log.getvalue())

    def test_one_empty_folder_fails_even_with_unrelated_files(self):
        self.populate('A')
        folder = paths.delivery_dirs('A')['climate']
        next(folder.glob('*.csv')).unlink()
        (folder / 'notes.txt').touch()
        self.assertEqual(check_outputs.main(['--product', 'A']), 1)
        self.assertIn(f'{check_outputs.rel(folder)}: no delivery CSVs', self.log.getvalue())

    def test_only_requested_sets_are_required(self):
        self.populate('historical')
        self.assertEqual(check_outputs.main(['--product', 'historical']), 0)
        self.assertEqual(check_outputs.main([]), 1)
        self.populate('A')
        self.assertEqual(check_outputs.main(['--product', 'A']), 0)
        self.assertEqual(check_outputs.main([]), 0)
