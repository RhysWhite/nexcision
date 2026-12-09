# Snippy integration (development preview)

The optional Snippy adapter filters an existing `snippy-core` SNP table using
reference-coordinate intervals. The original NEXUS command, API, and published
validation are unchanged. This adapter is under development; its tests use
synthetic tables matching the upstream schema. It has not yet been validated
against an executed Snippy workflow or benchmarked at production scale.

## Inputs

Run `snippy-core` as usual to obtain `core.tab` and `core.ref.fa`. The adapter
requires the matching reference FASTA and a tab-separated interval file. The
input table must begin with `CHR`, `POS`, `REF`, then one or more unique sample
identifiers. Coordinates are 1-based and local to the named reference contig.
Every REF allele must match that contig at POS; all alleles must be single
A/C/G/T characters (case retained). Malformed rows, ambiguous alleles, duplicate
positions, unknown contigs and out-of-bounds intervals are rejected, even if a
row would otherwise be removed. A contig need not contain any SNPs.

Reference validation checks the observed SNP positions and coordinate bounds;
it cannot prove that an unrelated FASTA matching those positions is the actual
Snippy reference. Always provide `core.ref.fa` from the same run.

Choose `--regions-format bed` for 0-based half-open BED (at least three columns;
optional fourth name; later fields ignored). BED must contain intervals only,
not browser/track directives. Empty intervals are rejected. Alternatively the
default `--regions-format tsv` expects 1-based inclusive tab-separated columns:

```text
chromosome	start	end	name
chr	1	3	prophage
plasmid	2	2	mobile_element
```

The optional header must match the example (name optional). The old unqualified
`start end name` format remains supported in the NEXUS path, but not in Snippy
mode. A contig identifier is required even for a single-contig reference to
avoid implicit coordinate mapping. Reversed and out-of-bounds intervals are
rejected rather than silently repaired. Names are optional. Blank lines and
`#` comments are accepted in region files.

## Filter an existing SNP table

```bash
nexcise core.tab exclusions.bed \
  --input-format snippy-tab \
  --reference core.ref.fa --regions-format bed \
  --output filtered.tab --counts counts.tsv --report report.json
```

Retained rows and the header remain byte-identical, in input order, including
original line endings. Each excluded row is counted once in the run summary;
per-region counts may overlap and therefore need not sum to the unique total.
Counts report 1-based inclusive coordinates even for BED input. Empty tables
are rejected unless explicitly allowed with `--allow-empty`. Existing outputs
are protected unless `--force` is supplied; inputs cannot be overwritten.

## Export an alignment

```bash
nexcise core.tab exclusions.bed \
  --input-format snippy-tab \
  --reference core.ref.fa --regions-format bed \
  --output-format fasta --include-reference \
  --output filtered.aln --site-map filtered.sites.tsv \
  --counts counts.tsv --report report.json
```

`--output-format nexus` instead writes a standard sequential DNA NEXUS
alignment. This is **not** the legacy coordinate-labelled transposed NEXUS
input format. Both alignment formats require a site map linking every output
column (1-based) to its original CHR, POS and REF. Sample identifiers and their
input order are retained; `--include-reference` explicitly prepends a taxon
named `Reference`. Without that option, REF is metadata, not a sample. An empty
alignment cannot be exported. Do not use these alignment columns as genomic
coordinates in subsequent filtering; filter the original or retained table.

The table-derived alignment may differ from `core.aln`: upstream generates that
file from `core.full.aln` using SNP-sites, rather than transposing `core.tab`.
Sites can be invariant among samples after excluding REF. This adapter does not
recalculate the core, infer missing calls, add invariant genome positions, or
apply ascertainment-bias corrections. Choose an appropriate downstream model
for the actual alignment. Direct `core.full.aln`, `core.aln` and VCF input are
not supported by this preview. The original reference-length alignment is not
modified. The adapter holds the table and outputs in memory; published NEXUS
performance measurements do not apply to it.

Gubbins coordinates refer to its input alignment. For a multi-contig Snippy
`core.full.aln`, concatenated reference offsets must be mapped back to individual
contigs before use here. The adapter does not infer that mapping or distinguish
branch-specific recombination; the supplied interval union is removed globally.

## Validation and comparison with Snippy masking

Snippy already supports `snippy-core --mask`. NEXCISION offers audited
post-processing of a table already generated, rather than replacing that native
operation. For independent integration testing, run the same Snippy inputs and
options twice, once unmasked and once with a non-empty BED. For example:

```bash
snippy-core --ref reference.fa --prefix core sample1 sample2 sample3
snippy-core --ref reference.fa --mask exclusions.bed --prefix masked sample1 sample2 sample3
nexcise core.tab exclusions.bed --input-format snippy-tab \
  --reference core.ref.fa --regions-format bed \
  -o filtered.tab --counts counts.tsv --report report.json
cmp masked.tab filtered.tab
```

Use identical Snippy versions, sample order, reference and other options. Choose
intervals that actually remove some but not all core SNPs. `cmp` tests exact
retained-table equality; any discrepancy requires investigation, not automatic
acceptance. Repeat on single- and multi-contig references, including overlapping
intervals, contig boundary positions and contigs without SNPs. Record commands,
versions, input checksums, expected counts and outputs before claiming validated
interoperability. See `examples/snippy/` for a synthetic smoke test.

Upstream: [Snippy documentation](https://github.com/tseemann/snippy) and
[`snippy-core` implementation](https://github.com/tseemann/snippy/blob/master/bin/snippy-core).
