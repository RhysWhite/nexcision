# NEXCISION


<p align="center">
  <a href="https://github.com/RhysWhite/nexcision/actions/workflows/tests.yml">
    <img src="https://github.com/RhysWhite/nexcision/actions/workflows/tests.yml/badge.svg" alt="Tests">
  </a>
  <a href="https://pypi.org/project/nexcision/">
    <img src="https://img.shields.io/pypi/v/nexcision" alt="PyPI">
  </a>
  <a href="https://anaconda.org/bioconda/nexcision">
    <img src="https://anaconda.org/bioconda/nexcision/badges/version.svg" alt="Bioconda">
  </a>
  <a href="https://nexcision.readthedocs.io/">
    <img src="https://readthedocs.org/projects/nexcision/badge/?version=latest" alt="Documentation status">
  </a>
</p>

<p align="center">
  <a href="https://github.com/RhysWhite/nexcision/releases">
    <img src="https://img.shields.io/github/v/release/RhysWhite/nexcision?display_name=tag&sort=semver" alt="Latest release">
  </a>
  <a href="https://www.python.org/downloads/">
    <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+">
  </a>
  <a href="https://anaconda.org/bioconda/nexcision">
    <img src="https://img.shields.io/conda/dn/bioconda/nexcision" alt="Conda Downloads">
  </a>
  <a href="https://bio.tools/nexcision">
    <img src="https://img.shields.io/badge/bio.tools-nexcision-005a9c" alt="bio.tools">
  </a>
  <a href="https://doi.org/10.5281/zenodo.21936048">
    <img src="https://zenodo.org/badge/1307110341.svg" alt="DOI">
  </a>
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/License-MIT-2EA44F" alt="MIT License">
  </a>
</p>

<p align="center">
  <a href="https://doi.org/10.1099/mgen.0.001926">
    <img src="https://img.shields.io/badge/Microbial%20Genomics-10.1099%2Fmgen.0.001926-008b80" alt="Published in Microbial Genomics: DOI 10.1099/mgen.0.001926">
  </a>
</p>

<p align="center">
  <strong>Exact genomic site excision from NEXUS matrices and Snippy core SNP tables.</strong>
</p>

NEXCISION is a dependency-free Python command-line tool for reproducibly removing coordinate-labelled genomic sites within user-specified intervals. It preserves retained NEXUS matrix content or Snippy SNP-table rows and provides overlap-aware counts and optional SHA-256 provenance.

The original NEXUS mode is designed for transposed NEXUS matrices in which each row represents a genomic site and the first token ends with its coordinate:

```text
CP013831_180    01001101
```

In this example, `180` is the genomic coordinate used to determine whether the row should be retained or removed.

**Published in *Microbial Genomics* on 9 December 2026:** [Read the open-access article](https://doi.org/10.1099/mgen.0.001926) · [Validation and benchmarking](https://github.com/RhysWhite/nexcision-benchmarking).

<p align="center">
  <a href="https://doi.org/10.1099/mgen.0.001926">
    <img src="https://raw.githubusercontent.com/RhysWhite/nexcision/main/assets/published_graphical_abstract.png" alt="Published NEXCISION graphical abstract: coordinate-based exclusion, exact site excision, validation and provenance" width="1000">
  </a>
</p>

Graphical abstract reproduced from [White (2026)](https://doi.org/10.1099/mgen.0.001926), © 2026 the author, under the [CC BY-NC 4.0 licence](https://creativecommons.org/licenses/by-nc/4.0/). This image is not covered by the repository MIT licence.

## Key features

- **Snippy-compatible** — optionally filters `core.tab` using contig-aware BED or TSV intervals; exports SNP tables, FASTA or sequential DNA NEXUS.
- **Precise** — removes only rows with coordinates inside defined genomic intervals.
- **Reproducible** — optionally records parameters, results, and SHA-256 checksums in a deterministic JSON report.
- **Safe** — validates input files and refuses to overwrite outputs unless explicitly instructed.
- **Transparent** — reports removal counts for every input region, including overlapping regions.
- **Portable** — requires only Python 3.10 or newer and has no runtime dependencies.
- **NEXUS-aware** — safely updates `ntax` or transposed-matrix `nchar` values when appropriate.

## Quick start

### Install with pip

```bash
python -m pip install nexcision
```

### Install with Bioconda

```bash
conda install -c conda-forge -c bioconda nexcision
```

### Install the stable tagged release from GitHub

```bash
python -m pip install git+https://github.com/RhysWhite/nexcision.git@v0.3.0
```

Alternatively, clone the tagged release and install it locally:

```bash
git clone https://github.com/RhysWhite/nexcision.git
cd nexcision
git checkout v0.3.0
python -m pip install .
```

### Snippy users (new in v0.3.0)

Already run `snippy-core`? Filter its existing `core.tab` using the matching
`core.ref.fa` and a BED file of reference-coordinate intervals:

```bash
nexcise core.tab exclusions.bed \
  --input-format snippy-tab --reference core.ref.fa \
  --regions-format bed --output filtered.tab \
  --counts counts.tsv --report report.json
```

To obtain a reference-inclusive SNP alignment for downstream phylogenetics:

```bash
nexcise core.tab exclusions.bed \
  --input-format snippy-tab --reference core.ref.fa \
  --regions-format bed --output-format fasta --include-reference \
  --output filtered.aln --site-map filtered.sites.tsv \
  --counts fasta-counts.tsv --report fasta-report.json
```

Use the original table coordinates, not column indices from `core.aln`.
Snippy already supports native masking; NEXCISION provides audited filtering
of an existing table, including per-region counts and reproducible reports.
The FASTA is derived from the retained table and need not equal Snippy's
SNP-sites-derived alignment in every dataset. See the
[Snippy integration guide](docs/snippy-integration.md) for details.

### Run NEXCISION (original NEXUS mode)

```bash
nexcise input.nex regions.tsv \
  --output filtered.nex \
  --counts removed_counts_per_region.tsv \
  --report nexcision_report.json
```

Existing outputs are not overwritten unless `--force` is supplied.

## How it works

<p align="center">
  <img
    src="https://raw.githubusercontent.com/RhysWhite/nexcision/main/assets/software_tool_for_nexus_matrix_editing.png"
    alt="NEXCISION workflow showing coordinate-labelled matrix rows removed using user-defined genomic intervals"
    width="1200"
  >
</p>

NEXCISION reads the genomic coordinate from the first token of each matrix row, compares it against the supplied intervals, and removes matching rows. Rows outside those intervals are retained unchanged.

## Other NEXUS blocks

For supported transposed site matrices, NEXCISION filters only the character
`MATRIX` in the `DATA` or `CHARACTERS` block. Independent `TREES` and
`DISTANCES` blocks, including a `DISTANCES` block with its own `MATRIX`
command, are left unchanged: their taxa are not removed and their values are
not recalculated. Input files with recognized character-indexed metadata
that would become inconsistent after site excision are rejected instead of
silently rewritten. See [Input formats](docs/input-formats.md) for details.

## Input files

### NEXUS matrix

By default, NEXCISION extracts the terminal integer following an underscore in the first token of each matrix row:

```text
CP013831_160    01001101
CP013831_180    11000110
CP013831_200    01011001
```

The default coordinate pattern is:

```text
_(\d+)$
```

A different identifier format can be handled with `--position-regex`. The expression must contain exactly one capture group representing the coordinate:

```bash
nexcise input.nex regions.tsv \
  --position-regex 'site:(\d+)$'
```

Matrix rows that cannot be parsed are rejected by default. Use `--allow-unparsed` only when unmatched rows should be retained unchanged.

### Regions file

The regions file is whitespace-delimited. Coordinates are **1-based and inclusive**. A third name column is optional.

```text
start   end   name
170     260   recombination_block_1
300     350   recombination_block_2
```

Blank lines and lines beginning with `#` are ignored. Reversed start and end coordinates are normalised automatically.

## Outputs

NEXCISION can produce three outputs:

| Output | Description |
|---|---|
| `filtered.nex` | NEXUS file with matching coordinate-labelled rows removed. |
| `removed_counts_per_region.tsv` | Number of removed rows associated with each supplied interval. |
| `nexcision_report.json` | Optional run metadata, parameters, results, warnings, and SHA-256 checksums. |

Overlapping regions are counted independently, but each matrix row is removed only once.

## Workflow integration

The optional JSON report can be checked programmatically before downstream
analysis proceeds. Workflows can enforce analysis-specific criteria such as an
expected removal count, absence of warnings, consistency of matrix-row totals,
or agreement with recorded SHA-256 checksums.

A result of zero removed rows is not inherently an error. The appropriate
acceptance rule depends on the supplied mask and analysis. See
[Workflow integration](docs/workflow-integration.md) for shell and Snakemake
examples, including a report-gated downstream step.

For a detailed plain-English explanation of how the program works, see the
[Code walkthrough](docs/code-walkthrough.md).

## Dimension handling

By default, NEXCISION automatically selects the appropriate NEXUS dimension to update:

- `ntax` for an ordinary matrix;
- `nchar` when the preceding `FORMAT` command declares `TRANSPOSE`.

The selected value is changed only when it equals the original number of matrix rows. If it does not, NEXCISION issues a warning and leaves it unchanged rather than guessing.

This behaviour can be overridden explicitly:

```bash
--update-dimension ntax
--update-dimension nchar
--update-dimension none
```

## Reproduce the bundled example

```bash
python -m pip install .

nexcise examples/input.nex examples/regions.tsv \
  --output filtered.nex \
  --counts removed_counts_per_region.tsv \
  --report nexcision_report.json

diff -u examples/expected_filtered.nex filtered.nex
diff -u examples/expected_removed_counts_per_region.tsv \
  removed_counts_per_region.tsv
```

On Windows, the generated files can be compared with the expected outputs using Git, PowerShell, or another text-comparison tool.

## Published validation and benchmarking

The peer-reviewed study evaluated the frozen **NEXCISION v0.1.0** release. All predefined validation checks passed, including:

- 1,000 deterministic synthetic matrices (304,000 site rows), with exact agreement against an independent oracle;
- three genuine SPANDx matrices (six compatibility checks), 17 fixed correctness and preservation cases, one all-sites safety case and 26 malformed-input/output-safety cases;
- nine property-based invariants across 1,800 generated examples and detection of all 12 deliberately introduced implementation faults.

In 105 measured runs across 21 configurations, a 4.83 GiB matrix was processed in a median of 24.24 s on one pinned logical CPU. Runtime scaled approximately linearly from ~100 MB to 5 GB; peak resident memory increased by approximately 4.85 GiB per GiB of input. These results apply to the reported benchmark conditions, not all systems or subsequent releases.

The v0.2.0 release added input-validation and auxiliary NEXUS block-handling safeguards, evaluated separately through regression testing. See [Validation and benchmarking](docs/validation.md) and the [companion reproducibility repository](https://github.com/RhysWhite/nexcision-benchmarking).

The v0.3.0 Snippy adapter was evaluated separately at development commit
`afdaaabec50c85de8e02815a0e434b4a1d3f1194`. A controlled two-replicon dataset
processed with Snippy 4.6.0 yielded byte-identical masked SNP tables and
reference-inclusive FASTA. All 24 generated-matrix benchmark runs passed
independent checks and repeatability tests. At 100,000 sites × 500 samples
(96.69 MiB input), median runtimes were 23.58 s (table) and 27.28 s (FASTA);
maximum observed peak RSS was 384.51 MiB on the tested Linux system. These
are development-adapter measurements, not results from the published paper.
See [Snippy validation](docs/snippy-integration.md#validation-and-comparison-with-snippy-masking).

## Testing

Run the full test suite with:

```bash
python -m unittest discover -s tests -v
```

GitHub Actions runs the full test suite on Python 3.10–3.14 across Ubuntu, Intel macOS, and Windows. After the test matrix passes, a separate packaging job builds and installs a wheel, reruns the tests against the installed wheel, and reproduces the bundled example.

The Bioconda v0.3.0 installation also passed all 89 tests on Linux with Python 3.15.3 (13 December 2026); Python 3.15 is not yet part of the cross-platform CI matrix.

## Scope and limitations

In the original NEXUS mode, NEXCISION filters **matrix rows**, not alignment columns. It supports one target character `MATRIX` and preserves compatible independent blocks. It is not intended to be a general-purpose NEXUS parser. For coordinate-defined site excision, all sites must share a single reference-coordinate axis; region files do not identify individual contigs or replicons.

Use NEXCISION when genomic sites are represented as coordinate-labelled rows. Confirm the orientation and structure of the input matrix before filtering. Snippy mode requires `core.tab` and its matching reference, supports multiple contigs explicitly, and does not accept `core.aln`, `core.full.aln` or VCF input.

## Citation

Please cite NEXCISION if it contributes to an analysis, publication, report, or reusable workflow.

> White RT. **NEXCISION: exact, validated, and scalable excision of genomic regions from phylogenomic NEXUS matrices.** *Microbial Genomics*. 2026;12:001926. doi: [10.1099/mgen.0.001926](https://doi.org/10.1099/mgen.0.001926)

GitHub citation metadata are provided in [`CITATION.cff`](CITATION.cff). Please also report the software version used; cite its version-specific archive when appropriate.

The current NEXCISION v0.3.0 release is archived at Zenodo: [10.5281/zenodo.25028271](https://doi.org/10.5281/zenodo.25028271).

The earlier software release, **NEXCISION v0.2.0**, is archived at Zenodo with DOI [10.5281/zenodo.23357032](https://doi.org/10.5281/zenodo.23357032). The concept DOI covering all releases is [10.5281/zenodo.21936048](https://doi.org/10.5281/zenodo.21936048).

The published v0.1.0 validation and benchmarking materials are available in the
[NEXCISION benchmarking repository](https://github.com/RhysWhite/nexcision-benchmarking), archived at Zenodo with DOI [10.5281/zenodo.21935598](https://doi.org/10.5281/zenodo.21935598).

The extended benchmarking release (v0.2.0), including the separate Snippy interoperability and scalability evidence (Experiment 5), is archived at [10.5281/zenodo.25151504](https://doi.org/10.5281/zenodo.25151504).

## Funding and affiliation

<p align="center">
  <a href="https://www.genomics-aotearoa.org.nz/">
    <img
      src="https://raw.githubusercontent.com/RhysWhite/nexcision/main/assets/genomics-aotearoa-logo.png"
      alt="Genomics Aotearoa"
      height="80">
  </a>
  &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;
  <a href="https://www.phfscience.nz/">
    <img
      src="https://raw.githubusercontent.com/RhysWhite/nexcision/main/assets/phf-science-logo.png"
      alt="PHF Science"
      height="80">
  </a>
</p>

<p align="center">
  Development of NEXCISION was supported by
  <strong>Genomics Aotearoa</strong> and undertaken at
  <strong>Public Health and Forensic Science (PHF Science),
  Aotearoa New Zealand</strong>.
</p>

NEXCISION was developed and is maintained by [Rhys White](https://github.com/RhysWhite).

## Contributing

Bug reports, feature requests, and contributions are welcome. See [`CONTRIBUTING.md`](CONTRIBUTING.md) for guidance.

For security-related concerns, see [`SECURITY.md`](SECURITY.md).

## License

NEXCISION is distributed under the [MIT License](LICENSE).
