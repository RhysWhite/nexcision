"""Independent tests for the opt-in Snippy core.tab adapter."""
import contextlib
import hashlib
import io
import json
import random
import tempfile
import unittest
from pathlib import Path

from nexcision.cli import main
from nexcision.core import NexusFilterError
from nexcision.snippy import filter_snippy_file


class SnippyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.tab = self.root / 'core.tab'
        self.ref = self.root / 'core.ref.fa'
        self.regions = self.root / 'regions.tsv'
        self.out = self.root / 'filtered.tab'
        self.counts = self.root / 'counts.tsv'
        self.report = self.root / 'report.json'
        self.site_map = self.root / 'sites.tsv'
        self.raw = b'CHR\tPOS\tREF\tA\tB\r\nchr\t1\tA\tG\tA\r\nchr\t2\tC\tC\tT\r\nchr\t3\tG\tA\tG\r\nplasmid\t2\tT\tC\tT\r\nchr\t4\tT\tT\tA'
        self.tab.write_bytes(self.raw)
        self.ref.write_text('>chr description\nACGTACGT\n>plasmid\nATGT\n>no_snps\nAAAA\n', encoding='utf-8')
        self.regions.write_text('chromosome\tstart\tend\tname\nchr\t1\t2\tone\nchr\t2\t3\ttwo\nno_snps\t1\t4\tzero\n', encoding='utf-8')

    def run_filter(self, **kwargs):
        return filter_snippy_file(self.tab, self.regions, self.ref, self.out, self.counts, **kwargs)

    def test_exact_bytes_overlapping_contigs_and_counts(self):
        r = self.run_filter(report_path=self.report, site_map_path=self.site_map)
        self.assertEqual((r.matrix_rows_read, r.rows_removed, r.rows_kept), (5, 3, 2))
        self.assertEqual(self.out.read_bytes(), b'CHR\tPOS\tREF\tA\tB\r\nplasmid\t2\tT\tC\tT\r\nchr\t4\tT\tT\tA')
        self.assertEqual([x.split('\t')[-1] for x in self.counts.read_text().splitlines()[1:]], ['2', '2', '0'])
        self.assertEqual(self.site_map.read_text(), 'alignment_column\tCHR\tPOS\tREF\n1\tplasmid\t2\tT\n2\tchr\t4\tT\n')
        payload = json.loads(self.report.read_text())
        for item in [*payload['inputs'].values(), *payload['outputs'].values()]:
            self.assertEqual(item['sha256'], hashlib.sha256(Path(item['path']).read_bytes()).hexdigest())
        original = self.report.read_bytes()
        self.run_filter(report_path=self.report, site_map_path=self.site_map, force=True)
        self.assertEqual(original, self.report.read_bytes())

    def test_no_regions_preserves_bytes(self):
        self.regions.write_text('')
        self.assertEqual(self.run_filter().rows_removed, 0)
        self.assertEqual(self.out.read_bytes(), self.raw)

    def test_bed_boundaries(self):
        self.regions.write_text('chr\t0\t1\tfirst\nchr\t2\t3\tthird\n')
        self.assertEqual(self.run_filter(region_format='bed').rows_removed, 2)
        self.assertIn(b'chr\t2\tC', self.out.read_bytes())
        self.assertNotIn(b'chr\t1\tA', self.out.read_bytes())
        self.assertNotIn(b'chr\t3\tG', self.out.read_bytes())

    def test_fasta_reference_and_map(self):
        self.run_filter(output_format='fasta', site_map_path=self.site_map, include_reference=True)
        self.assertEqual(self.out.read_text(), '>Reference\nTT\n>A\nCT\n>B\nTA\n')

    def test_nexus_export(self):
        self.run_filter(output_format='nexus', site_map_path=self.site_map)
        self.assertIn('Dimensions ntax=2 nchar=2;', self.out.read_text())
        self.assertIn("'A' CT\n    'B' TA", self.out.read_text())

    def test_alignment_requires_map(self):
        with self.assertRaisesRegex(NexusFilterError, 'site-map'):
            self.run_filter(output_format='fasta')
        self.assertFalse(self.out.exists())

    def test_empty_requires_opt_in_and_only_table(self):
        self.regions.write_text('chr\t1\t8\nplasmid\t1\t4\n')
        with self.assertRaisesRegex(NexusFilterError, 'No sites'):
            self.run_filter()
        with self.assertRaisesRegex(NexusFilterError, 'No sites'):
            self.run_filter(allow_empty=True, output_format='fasta', site_map_path=self.site_map)
        self.assertFalse(self.out.exists())
        self.run_filter(allow_empty=True)
        self.assertEqual(self.out.read_bytes(), self.raw.splitlines(keepends=True)[0])

    def test_bad_rows_even_if_excluded(self):
        for bad in [b'chr\t1\tC\tG\tA', b'chr\t1\tA\tN\tA', b'chr\t1\tA\t-\tA', b'chr\t1\tA\tAT\tA', b'chr\t1\tA\tG', b'chr\t0\tA\tG\tA', b'chr\t9\tA\tG\tA', b'unknown\t1\tA\tG\tA', b'chr\t1\tA\tG\tA\nchr\t01\tA\tG\tA']:
            with self.subTest(bad=bad):
                self.tab.write_bytes(self.raw.splitlines(keepends=True)[0] + bad + b'\n')
                with self.assertRaises(NexusFilterError):
                    self.run_filter(allow_empty=True)
                self.assertFalse(self.out.exists())
                self.assertFalse(self.counts.exists())

    def test_bad_intervals(self):
        for line, fmt in [('unknown\t1\t2', 'tsv'), ('chr\t2\t1', 'tsv'), ('chr\t0\t1', 'tsv'), ('chr\t1\t9', 'tsv'), ('chr\t1\t1', 'bed'), ('chr\t-1\t2', 'bed'), ('1\t2', 'tsv')]:
            with self.subTest(line=line, fmt=fmt):
                self.regions.write_text(line + '\n')
                with self.assertRaises(NexusFilterError):
                    self.run_filter(region_format=fmt)
                self.assertFalse(self.out.exists())

    def test_bad_headers(self):
        for header in ['CHROM\tPOS\tREF\tA', 'CHR\tPOS\tREF', 'CHR\tPOS\tREF\tA\tA', 'CHR\tPOS\tREF\tA B', 'CHR\tPOS\tREF\t']:
            self.tab.write_text(header + '\n')
            with self.assertRaises(NexusFilterError):
                self.run_filter(allow_empty=True)

    def test_reference_duplicate_and_wrong_reference(self):
        for text in ['>chr\nACGT\n>chr\nACGT\n', '>chr\nTCGT\n>plasmid\nATGT\n>no_snps\nAAAA\n']:
            self.ref.write_text(text)
            with self.assertRaises(NexusFilterError):
                self.run_filter()

    def test_collision_and_overwrite_protection(self):
        with self.assertRaises(NexusFilterError):
            self.run_filter(report_path=self.tab, force=True)
        self.assertEqual(self.tab.read_bytes(), self.raw)
        self.out.write_text('old')
        with self.assertRaises(NexusFilterError):
            self.run_filter()
        self.assertEqual(self.out.read_text(), 'old')
        self.assertFalse(self.counts.exists())

    def test_cli(self):
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            status = main(['--input-format=snippy-tab', str(self.tab), str(self.regions), '--reference', str(self.ref), '-o', str(self.out), '--counts', str(self.counts)])
        self.assertEqual(status, 0)
        self.assertIn('Rows removed: 3', stdout.getvalue())

    def test_randomised_independent_oracle(self):
        rng = random.Random(20261210)
        self.ref.write_text('>chr\n' + 'A'*100 + '\n>plasmid\n' + 'A'*100 + '\n')
        for _ in range(100):
            sites = [(c, p) for c in ('chr', 'plasmid') for p in range(1, 101) if rng.random() < .35]
            rng.shuffle(sites)
            intervals = [(rng.choice(('chr', 'plasmid')), *sorted(rng.sample(range(1, 101), 2))) for _ in range(rng.randrange(8))]
            header = 'CHR\tPOS\tREF\tA\tB\n'
            def row(c, p): return f'{c}\t{p}\tA\tA\tT\n'
            self.tab.write_text(header + ''.join(row(*s) for s in sites))
            self.regions.write_text(''.join(f'{c}\t{a}\t{b}\n' for c,a,b in intervals))
            keep = [(c,p) for c,p in sites if not any(c == d and a <= p <= b for d,a,b in intervals)]
            r = self.run_filter(allow_empty=True, force=True)
            self.assertEqual(self.out.read_text(), header + ''.join(row(*s) for s in keep))
            self.assertEqual(r.rows_removed, len(sites)-len(keep))
            expected = [sum(c == d and a <= p <= b for c,p in sites) for d,a,b in intervals]
            self.assertEqual([int(x.split('\t')[-1]) for x in self.counts.read_text().splitlines()[1:]], expected)


if __name__ == '__main__':
    unittest.main()
