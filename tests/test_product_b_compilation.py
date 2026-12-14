"""Run the Product B compiler against a temporary two-chunk delivery."""

import io
import runpy
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import openpyxl
import pandas as pd

from utils import dss_io, paths
from utils.wgen_calendar import LABEL_MONTHS


class ProductBCompilationTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ('get_generated_dir', 'get_inventory_dir', 'get_base_dir'):
            self.enterContext(patch.object(paths, name, return_value=root))
        self.enterContext(patch.object(paths, 'require_pinned_run',
                                       return_value={'inflow_model': 'sacsma', 'model_pin': 'test'}))
        self.db = self.enterContext(patch.object(dss_io, 'open_dss')).return_value.__enter__.return_value
        (root / 'CalSim3').mkdir()
        (root / 'CalSim3' / '__calsim_sv_default__.dss').touch()
        self.script = paths.REPO_ROOT / 'postprocessing/sv_compile/product_b_compilation.py'
        self.out = paths.get_module_generated_dir('postprocessing/sv_compile') / 'product_b_compilation'
        self.saved = self.out / '_product_b_compiled_sv/ProductB_SV_n01.dss'
        self.saved.parent.mkdir(parents=True)
        self.saved.write_bytes(b'previous compile')
        self.log = io.StringIO()
        self.enterContext(redirect_stdout(self.log))
        # Load the compiler's actual module paths without running a compile.
        self.enterContext(patch.object(sys, 'argv', [str(self.script), '--chunks', '1', '2']))
        self.enterContext(patch.object(sys, 'path', sys.path.copy()))
        self.files = {}
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'MASTER'
        ws.append(['inventory'])
        ws.append(['columns'])
        for label, (folder, category, reader) in self.module_config().items():
            folder.mkdir(parents=True, exist_ok=True)
            ws.append([None, None, label.upper(), 'FLOW', None, None, None, None, category,
                       None, 'F', 'F', 'T'])
            df = LABEL_MONTHS.assign(Value=1.0)
            if reader == 'rim_inflow':
                df = df.rename(columns={'Value': 'qmap_postAdj'}).assign(CalSim=label)
            else:
                df['Part B'], df['Part C'] = label, 'FLOW'
            for tag in ('n01', 'n02'):
                path = folder / f'{label}_{tag}.csv'
                df.to_csv(path, index=False)
                self.files[label, tag] = path
        ws.append([None, None, 'SECOND', 'FLOW', None, None, None, None, 'Climate',
                   None, 'F', 'F', 'T'])
        wb.save(root / '_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx')
        wb.close()
        for tag in ('n01', 'n02'):
            path = self.files['climate', tag].with_name(f'second_{tag}.csv')
            df = LABEL_MONTHS.assign(Value=-1161.0)
            df['Part B'], df['Part C'] = 'SECOND', 'FLOW'
            df.to_csv(path, index=False)
            self.files['second', tag] = path

    def module_config(self):
        # Run only the configuration and definitions above the script's main block.
        namespace = {'__file__': str(self.script)}
        source = self.script.read_text(encoding='utf-8').split('# MAIN EXECUTION')[0]
        exec(compile(source, str(self.script), 'exec'), namespace)
        return namespace['MODULE_CONFIG_B']

    def compile(self, *options, write_dss=False):
        flags = [] if write_dss else ['--skip-dss']
        with patch.object(sys, 'argv', [str(self.script), *flags, '--skip-comparison', *options]):
            runpy.run_path(str(self.script), run_name='__main__')

    def test_missing_series_in_later_chunk_preserves_earlier_output(self):
        self.files['second', 'n02'].unlink()
        with self.assertRaisesRegex(SystemExit, 'n02.*SECOND'):
            self.compile('--chunks', '1', '2')
        self.assertEqual(self.saved.read_bytes(), b'previous compile')
        self.assertFalse((self.out / 'compiled_input_files').exists())

    def test_missing_month_requires_explicit_override(self):
        path = self.files['second', 'n01']
        pd.read_csv(path).iloc[1:].to_csv(path, index=False)
        with self.assertRaisesRegex(SystemExit, 'n01.*SECOND.*1199'):
            self.compile('--chunks', '1')
        self.assertEqual(self.saved.read_bytes(), b'previous compile')
        self.compile('--chunks', '1', '--allow-missing')
        self.assertIn('WARNING', self.log.getvalue())
        coverage = pd.read_csv(self.out / 'sv_coverage_by_chunk.csv').set_index('Part_B')
        self.assertEqual(coverage.loc['SECOND', 'months_n01'], 1199)

    def test_bad_rows_are_not_missing_data_exceptions(self):
        for label, col, value in [('second', 'Year', '1921.5'), ('second', 'Month', '13'),
                                  ('second', 'Year', '1920'), ('second', 'Value', 'inf'),
                                  ('second', 'Value', ''), ('second', 'Part C', ' '),
                                  ('rim_inflow', 'qmap_postAdj', 'error')]:
            path = self.files[label, 'n01']
            original = path.read_bytes()
            with self.subTest(label=label, column=col, value=value):
                df = pd.read_csv(path, dtype=str)
                df.loc[0, col] = value
                df.to_csv(path, index=False)
                with self.assertRaisesRegex(SystemExit, path.name):
                    self.compile('--chunks', '1', '--allow-missing')
                self.assertEqual(self.saved.read_bytes(), b'previous compile')
            path.write_bytes(original)

    def test_selected_chunk_ignores_invalid_unselected_file(self):
        self.files['second', 'n02'].write_text('wrong,columns\n1,2\n')
        self.compile('--chunks', '1')
        df = pd.read_csv(self.saved.with_suffix('.csv'))
        self.assertTrue((df.loc[df['Part B'] == 'SECOND', 'Value'] == -1161).all())
        with self.assertRaisesRegex(SystemExit, 'second_n02.csv'):
            self.compile('--chunks', '2', '--allow-missing')

    def test_missing_dss_destination_preserves_outputs(self):
        self.db.getPathnameList.return_value = []
        with self.assertRaisesRegex(SystemExit, 'baseline DSS'):
            self.compile('--chunks', '1', write_dss=True)
        self.assertEqual(self.saved.read_bytes(), b'previous compile')
        self.assertFalse(self.saved.with_suffix('.csv').exists())

    def test_invalid_dss_values_stop_before_writing(self):
        path = self.files['second', 'n01']
        df = pd.read_csv(path)
        for value in (-3.4028234663852886e38, 1e45):
            with self.subTest(value=value):
                df.loc[0, 'Value'] = value
                df.to_csv(path, index=False)
                with self.assertRaisesRegex(SystemExit, path.name):
                    self.compile('--chunks', '1')

    def test_duplicate_month_always_stops(self):
        path = self.files['second', 'n01']
        df = pd.read_csv(path)
        df.iloc[1] = df.iloc[0]
        df.to_csv(path, index=False)
        with self.assertRaisesRegex(SystemExit, 'more than one'):
            self.compile('--chunks', '1', '--allow-missing')
