"""Opt-in filtering of Snippy core.tab, independent of NEXUS parsing."""
from __future__ import annotations

import bisect
import json
import re
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from ._version import VERSION
from .core import (NexusFilterError, Region, _is_excluded, _merge_regions,
                   _sha256_bytes, _sha256_text, _write_outputs_atomically)


@dataclass(frozen=True)
class SnippyRegion:
    contig: str
    region: Region


@dataclass(frozen=True)
class SnippyResult:
    regions_loaded: int
    matrix_rows_read: int
    rows_removed: int
    rows_kept: int
    samples: int
    contigs: int


def _read(path: Path) -> tuple[str, str]:
    try:
        raw = path.read_bytes()
        return raw.decode('utf-8'), _sha256_bytes(raw)
    except (OSError, UnicodeError) as exc:
        raise NexusFilterError(f"Cannot read '{path}': {exc}") from exc


def _reference(text: str) -> dict[str, str]:
    parts: dict[str, list[str]] = {}
    current = None
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        if line.startswith('>'):
            fields = line[1:].split()
            if not fields or fields[0] in parts:
                raise NexusFilterError(f'Reference line {i}: empty or duplicate identifier.')
            current = fields[0]
            parts[current] = []
        elif current is None or not re.fullmatch('[ACGTRYSWKMBDHVNacgtryswkmbdhvn]+', line):
            raise NexusFilterError(f'Reference line {i}: invalid FASTA sequence.')
        else:
            parts[current].append(line.upper())
    result = {key: ''.join(value) for key, value in parts.items()}
    if not result or not all(result.values()):
        raise NexusFilterError('Reference FASTA must contain non-empty sequences.')
    return result


def _coordinate(value: str) -> int:
    if not re.fullmatch('[0-9]+', value) or len(value) > 20:
        raise NexusFilterError(f'Invalid genomic coordinate: {value[:80]!r}.')
    return int(value)


def _regions(text: str, reference: dict[str, str], fmt: str) -> list[SnippyRegion]:
    if fmt not in ('tsv', 'bed'):
        raise NexusFilterError('Region format must be tsv or bed.')
    result = []
    first = True
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        fields = line.split('\t')
        if first and fmt == 'tsv' and fields[:3] == ['chromosome', 'start', 'end']:
            if fields not in (['chromosome', 'start', 'end'], ['chromosome', 'start', 'end', 'name']):
                raise NexusFilterError('Invalid region TSV header.')
            first = False
            continue
        first = False
        if len(fields) < 3 or (fmt == 'tsv' and len(fields) > 4):
            raise NexusFilterError(f'Region line {line_no}: expected 3 or 4 TSV fields, or at least 3 BED fields.')
        contig, begin, end = fields[:3]
        if contig not in reference:
            raise NexusFilterError(f'Region line {line_no}: unknown contig {contig!r}.')
        a, b = _coordinate(begin), _coordinate(end)
        if fmt == 'bed':
            a += 1
        if not 1 <= a <= b <= len(reference[contig]):
            raise NexusFilterError(f'Region line {line_no}: empty, reversed or out-of-bounds interval.')
        rid = len(result) + 1
        name = fields[3] if len(fields) >= 4 and fields[3] else f'region_{rid}'
        if any(ord(c) < 32 for c in name):
            raise NexusFilterError(f'Region line {line_no}: invalid name.')
        result.append(SnippyRegion(contig, Region(rid, a, b, name)))
    return result


def filter_snippy_file(table_path: str | Path, regions_path: str | Path,
                       reference_path: str | Path, output_path: str | Path,
                       counts_path: str | Path, *, report_path: str | Path | None = None,
                       site_map_path: str | Path | None = None, region_format: str = 'tsv',
                       output_format: str = 'snippy-tab', include_reference: bool = False,
                       allow_empty: bool = False, force: bool = False) -> SnippyResult:
    """Filter strict core.tab rows; reference is mandatory for coordinate checks.

    Table output preserves retained UTF-8 bytes, order and line endings.
    FASTA/NEXUS exports require an original-coordinate map and exclude REF
    unless explicitly requested. Neither export claims equivalence to core.aln.
    """
    if output_format not in ('snippy-tab', 'fasta', 'nexus'):
        raise NexusFilterError('Unknown Snippy output format.')
    if output_format != 'snippy-tab' and site_map_path is None:
        raise NexusFilterError('Alignment exports require --site-map.')
    if output_format == 'snippy-tab' and include_reference:
        raise NexusFilterError('--include-reference is only for alignment exports.')
    table, regions_file, ref_file, output, counts = map(Path, (table_path, regions_path, reference_path, output_path, counts_path))
    inputs = [table, regions_file, ref_file]
    destinations = [output, counts] + [Path(p) for p in (report_path, site_map_path) if p is not None]
    resolved = [p.resolve() for p in inputs + destinations]
    if len(set(resolved)) != len(resolved):
        raise NexusFilterError('Input and output paths must all be different.')
    # Also reject existing hard-link aliases.
    for i, path in enumerate(inputs + destinations):
        for other in (inputs + destinations)[i+1:]:
            if path.exists() and other.exists() and path.samefile(other):
                raise NexusFilterError('Input and output paths must not alias each other.')
    text, table_hash = _read(table)
    region_text, region_hash = _read(regions_file)
    ref_text, ref_hash = _read(ref_file)
    reference = _reference(ref_text)
    regions = _regions(region_text, reference, region_format)
    grouped = defaultdict(list)
    for entry in regions:
        grouped[entry.contig].append(entry.region)
    merged = {key: _merge_regions(value) for key, value in grouped.items()}
    lines = text.splitlines(keepends=True)
    if not lines:
        raise NexusFilterError('Empty Snippy table.')
    header = lines[0].rstrip('\r\n').split('\t')
    samples = header[3:]
    if header[:3] != ['CHR', 'POS', 'REF'] or not samples:
        raise NexusFilterError('Expected core.tab header CHR, POS, REF and sample columns.')
    if len(set(samples)) != len(samples) or any(not re.fullmatch(r'[^\s\x00-\x1f\x7f]+', s) for s in samples):
        raise NexusFilterError('Sample identifiers must be unique and contain no whitespace or controls.')
    if include_reference and 'Reference' in samples:
        raise NexusFilterError('Sample identifier Reference collides with requested reference taxon.')
    names = (['Reference'] if include_reference else []) + samples
    if output_format == 'nexus' and len({s.casefold() for s in names}) != len(names):
        raise NexusFilterError('NEXUS export requires case-insensitively unique taxon identifiers.')
    retained = [lines[0]]
    map_rows = ['alignment_column\tCHR\tPOS\tREF\n']
    sequences = [bytearray() for _ in names] if output_format != 'snippy-tab' else []
    seen = set()
    removed = defaultdict(list)
    nread = nkept = nremoved = 0
    for line_no, line in enumerate(lines[1:], 2):
        fields = line.rstrip('\r\n').split('\t')
        if len(fields) != len(header):
            raise NexusFilterError(f'Core table line {line_no}: wrong number of columns.')
        contig, pos_text, ref = fields[:3]
        if contig not in reference:
            raise NexusFilterError(f'Core table line {line_no}: unknown contig.')
        pos = _coordinate(pos_text)
        if not 1 <= pos <= len(reference[contig]) or ref.upper() != reference[contig][pos-1]:
            raise NexusFilterError(f'Core table line {line_no}: coordinate or REF mismatch.')
        if any(not re.fullmatch('[ACGTacgt]', x) for x in fields[2:]):
            raise NexusFilterError(f'Core table line {line_no}: expected single unambiguous DNA alleles.')
        key = (contig, pos)
        if key in seen:
            raise NexusFilterError(f'Core table line {line_no}: duplicate genomic position.')
        seen.add(key)
        nread += 1
        if contig in merged and _is_excluded(pos, *merged[contig]):
            removed[contig].append(pos)
            nremoved += 1
            continue
        nkept += 1
        if output_format == 'snippy-tab':
            retained.append(line)
        else:
            alleles = fields[2:] if include_reference else fields[3:]
            for sequence, allele in zip(sequences, alleles):
                sequence.extend(allele.encode('ascii'))
        if site_map_path is not None:
            map_rows.append(f'{nkept}\t{contig}\t{pos}\t{ref}\n')
    if not nkept and (not allow_empty or output_format != 'snippy-tab'):
        raise NexusFilterError('No sites remain; only table output permits --allow-empty.')
    if output_format == 'snippy-tab':
        filtered = ''.join(retained)
    elif output_format == 'fasta':
        filtered = ''.join(f'>{name}\n' + '\n'.join(seq[i:i+80].decode('ascii') for i in range(0, len(seq), 80)) + '\n' for name, seq in zip(names, sequences))
    else:
        # Standard sequential DNA alignment, not legacy transposed NEXUS.
        rows = ["    '" + name.replace("'", "''") + "' " + seq.decode('ascii') for name, seq in zip(names, sequences)]
        filtered = (f'#NEXUS\nBegin data;\n    Dimensions ntax={len(names)} nchar={nkept};\n'
                    '    Format datatype=dna missing=? gap=-;\n    Matrix\n' + '\n'.join(rows) + '\n    ;\nEnd;\n')
    count_rows = ['region_id\tregion_name\tchromosome\tstart\tend\tremoved_rows\n']
    for positions in removed.values():
        positions.sort()
    for entry in regions:
        r = entry.region
        positions = removed.get(entry.contig, [])
        n = bisect.bisect_right(positions, r.end) - bisect.bisect_left(positions, r.start)
        count_rows.append(f'{r.region_id}\t{r.name}\t{entry.contig}\t{r.start}\t{r.end}\t{n}\n')
    counts_text = ''.join(count_rows)
    result = SnippyResult(len(regions), nread, nremoved, nkept, len(samples), len(reference))
    outputs = [(output, filtered), (counts, counts_text)]
    output_keys = ['filtered', 'region_counts']
    if site_map_path is not None:
        outputs.append((Path(site_map_path), ''.join(map_rows)))
        output_keys.append('site_map')
    if report_path is not None:
        payload = {'schema': 'nexcision-snippy-v1', 'software': {'name': 'NEXCISION', 'version': VERSION},
                   'inputs': {key: {'path': str(path), 'sha256': digest} for key, path, digest in zip(('table', 'regions', 'reference'), inputs, (table_hash, region_hash, ref_hash))},
                   'parameters': {'input_format': 'snippy-tab', 'output_format': output_format, 'region_format': region_format,
                                  'include_reference': include_reference, 'allow_empty': allow_empty},
                   'results': asdict(result),
                   'outputs': {key: {'path': str(path), 'sha256': _sha256_text(content)} for key, (path, content) in zip(output_keys, outputs)}}
        outputs.append((Path(report_path), json.dumps(payload, sort_keys=True, indent=2) + '\n'))
    _write_outputs_atomically(outputs, force=force)
    return result
