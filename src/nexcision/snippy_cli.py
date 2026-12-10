"""CLI for the opt-in Snippy adapter."""
import argparse
import sys
from pathlib import Path

from .core import NexusFilterError
from .snippy import filter_snippy_file


def main(argv):
    parser = argparse.ArgumentParser(prog='nexcise', allow_abbrev=False,
                                     description='Excise reference-coordinate sites from Snippy core.tab.')
    parser.add_argument('--input-format', choices=['snippy-tab'], required=True)
    parser.add_argument('table', type=Path)
    parser.add_argument('regions', type=Path)
    parser.add_argument('--reference', type=Path, required=True, help='Matching Snippy core.ref.fa.')
    parser.add_argument('--regions-format', choices=['tsv', 'bed'], default='tsv')
    parser.add_argument('--output-format', choices=['snippy-tab', 'fasta', 'nexus'], default='snippy-tab')
    parser.add_argument('-o', '--output', type=Path, required=True)
    parser.add_argument('--counts', type=Path, default=Path('removed_counts_per_region.tsv'))
    parser.add_argument('--report', type=Path)
    parser.add_argument('--site-map', type=Path, help='Required for alignment exports.')
    parser.add_argument('--include-reference', action='store_true')
    parser.add_argument('--allow-empty', action='store_true')
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args(argv)
    try:
        result = filter_snippy_file(args.table, args.regions, args.reference, args.output, args.counts,
                                    report_path=args.report, site_map_path=args.site_map,
                                    region_format=args.regions_format, output_format=args.output_format,
                                    include_reference=args.include_reference, allow_empty=args.allow_empty,
                                    force=args.force)
    except (NexusFilterError, OSError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2
    print(f'Regions loaded: {result.regions_loaded}')
    print(f'Matrix rows read: {result.matrix_rows_read}')
    print(f'Rows removed: {result.rows_removed}')
    print(f'Rows kept: {result.rows_kept}')
    print(f'Filtered output: {args.output}')
    print(f'Region counts: {args.counts}')
    return 0
