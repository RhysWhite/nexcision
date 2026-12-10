"""Release regression checks for the Snippy adapter, including a real Snippy fixture."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from nexcision import __version__
from nexcision.core import NexusFilterError
from nexcision.snippy import filter_snippy_file


class SnippyReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.tab = self.root / 'core.tab'
        self.ref = self.root / 'core.ref.fa'
        self.bed = self.root / 'regions.bed'
        self.out = self.root / 'filtered'
        self.counts = self.root / 'counts.tsv'
        self.report = self.root / 'report.json'
        self.map = self.root / 'sites.tsv'
        self.tab.write_bytes(b'CHR\tPOS\tREF\tA\tB\nchr\t1\tA\tT\tA\nchr\t4\tT\tT\tC\n')
        self.ref.write_bytes(b'>chr\nACGT\n')
        self.bed.write_bytes(b'chr\t0\t1\n')

    def run_filter(self, **kwargs):
        return filter_snippy_file(self.tab, self.bed, self.ref, self.out, self.counts,
                                  region_format='bed', **kwargs)

    def test_real_snippy_generated_fixture(self):
        fixture = Path(__file__).resolve().parent / 'fixtures' / 'snippy_5a'
        self.tab, self.ref, self.bed = (fixture / name for name in ('core.tab', 'core.ref.fa', 'regions.bed'))
        for fmt, expected in [('snippy-tab', 'masked.tab'), ('fasta', 'masked.aln')]:
            with self.subTest(format=fmt):
                result = self.run_filter(output_format=fmt, include_reference=(fmt == 'fasta'),
                                         site_map_path=self.map, report_path=self.report, force=True)
                self.assertEqual((result.matrix_rows_read, result.rows_removed, result.rows_kept), (10, 4, 6))
                self.assertEqual(self.out.read_bytes(), (fixture / expected).read_bytes())
                self.assertEqual(self.counts.read_bytes(), (fixture / 'counts.tsv').read_bytes())
                self.assertEqual(self.map.read_bytes(), (fixture / 'sites.tsv').read_bytes())
                report = json.loads(self.report.read_text(encoding='utf-8'))
                self.assertEqual(report['software']['version'], __version__)
                for item in (*report['inputs'].values(), *report['outputs'].values()):
                    self.assertEqual(item['sha256'], hashlib.sha256(Path(item['path']).read_bytes()).hexdigest())

    def test_last_reference_base_bed(self):
        self.bed.write_bytes(b'chr\t3\t4\n')
        self.assertEqual(self.run_filter().rows_removed, 1)
        self.assertEqual(self.out.read_bytes(), self.tab.read_bytes().splitlines(keepends=True)[0] + b'chr\t1\tA\tT\tA\n')

    def test_missing_and_ambiguous_states_fail_before_outputs(self):
        for state in ('?', 'N', '-', 'X', 'R', 'AT', ''):
            with self.subTest(state=state):
                self.tab.write_bytes(f'CHR\tPOS\tREF\tA\tB\nchr\t1\tA\t{state}\tA\nchr\t4\tT\tC\tT\n'.encode())
                with self.assertRaises(NexusFilterError):
                    self.run_filter(report_path=self.report, site_map_path=self.map)
                self.assertFalse(any(p.exists() for p in (self.out, self.counts, self.report, self.map)))

    def test_bad_utf8_leaves_existing_outputs(self):
        original = {p: p.read_bytes() for p in (self.tab, self.ref, self.bed)}
        self.out.write_bytes(b'old output')
        for path, content in original.items():
            with self.subTest(path=path.name):
                path.write_bytes(b'\xff')
                with self.assertRaises(NexusFilterError):
                    self.run_filter(force=True, report_path=self.report)
                self.assertEqual(self.out.read_bytes(), b'old output')
                self.assertFalse(self.report.exists())
                path.write_bytes(content)

    def test_case_preserved_and_reference_optional(self):
        self.tab.write_bytes(b'CHR\tPOS\tREF\tA\tB\nchr\t4\tt\tc\tT\n')
        self.run_filter(output_format='fasta', site_map_path=self.map)
        self.assertEqual(self.out.read_bytes(), b'>A\nc\n>B\nT\n')

    def test_reference_name_collision(self):
        self.tab.write_bytes(b'CHR\tPOS\tREF\tReference\tB\nchr\t4\tT\tC\tT\n')
        with self.assertRaisesRegex(NexusFilterError, 'collides'):
            self.run_filter(output_format='fasta', include_reference=True, site_map_path=self.map)
        self.assertFalse(self.out.exists())

    def test_case_insensitive_nexus_taxon_collision(self):
        self.tab.write_bytes(b'CHR\tPOS\tREF\tA\ta\nchr\t4\tT\tC\tT\n')
        with self.assertRaisesRegex(NexusFilterError, 'case-insensitively'):
            self.run_filter(output_format='nexus', site_map_path=self.map)
        self.assertFalse(self.out.exists())

    def test_nexus_taxon_quoting(self):
        self.tab.write_bytes(b"CHR\tPOS\tREF\tA_B\tO'Brien\nchr\t4\tT\tC\tT\n")
        self.run_filter(output_format='nexus', site_map_path=self.map)
        self.assertIn(b"'A_B' C\n    'O''Brien' T\n", self.out.read_bytes())

    def test_hardlink_input_alias(self):
        try:
            os.link(self.tab, self.out)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f'hard links not available: {exc}')
        before = self.tab.read_bytes()
        with self.assertRaisesRegex(NexusFilterError, 'alias'):
            self.run_filter(force=True)
        self.assertEqual(self.tab.read_bytes(), before)
        self.assertFalse(self.counts.exists())

    def test_nested_destinations(self):
        with self.assertRaisesRegex(NexusFilterError, 'nested'):
            self.run_filter(report_path=self.out / 'report.json')
        self.assertFalse(self.out.exists())
        self.assertFalse(self.counts.exists())

    def test_transaction_rolls_back_existing_outputs(self):
        self.out.write_bytes(b'old table')
        self.counts.write_bytes(b'old counts')
        real_replace = os.replace
        def fail_once(src, dst):
            if Path(dst) == self.counts.resolve() and str(src).endswith('.tmp'):
                raise OSError('simulated output commit failure')
            return real_replace(src, dst)
        with mock.patch('nexcision.core.os.replace', side_effect=fail_once):
            with self.assertRaises(NexusFilterError):
                self.run_filter(force=True, report_path=self.report, site_map_path=self.map)
        self.assertEqual(self.out.read_bytes(), b'old table')
        self.assertEqual(self.counts.read_bytes(), b'old counts')
        self.assertFalse(self.report.exists())
        self.assertFalse(self.map.exists())
        self.assertFalse(list(self.root.glob('.*.tmp')))
        self.assertFalse(list(self.root.glob('.*.bak')))


if __name__ == '__main__':
    unittest.main()
