# NEXCISION

NEXCISION is a dependency-free Python command-line tool for exact, reproducible removal of coordinate-labelled genomic sites from NEXUS matrices and Snippy core SNP tables.

The original NEXUS mode is designed primarily for transposed NEXUS matrices in which each matrix row represents a genomic site. NEXCISION reads the genomic coordinate from each row identifier, compares it with user-defined genomic intervals, removes matching rows, and preserves the remaining matrix content and structure.

**Published in *Microbial Genomics* on 9 December 2026.** [Read the open-access article](https://doi.org/10.1099/mgen.0.001926) or explore the [published validation and benchmarking](validation.md).

## Installation

NEXCISION requires Python 3.10 or later.

### PyPI

```bash
python -m pip install nexcision
```

### Bioconda

```bash
conda install -c conda-forge -c bioconda nexcision
```

### Stable tagged release

```bash
python -m pip install git+https://github.com/RhysWhite/nexcision.git@v0.3.0
```

See [Installation](installation.md) for all installation options.

## Basic usage

```bash
nexcise input.nex regions.tsv \
  --output filtered.nex \
  --counts removed_counts_per_region.tsv \
  --report nexcision_report.json
```

Coordinates in the regions file are 1-based and inclusive. Existing outputs are not overwritten unless explicitly requested.

## Snippy workflow

Since v0.3.0, NEXCISION can also filter `core.tab` with its matching `core.ref.fa` and contig-aware BED or TSV intervals. See [Snippy integration](snippy-integration.md) for commands, alignment exports and the separate validation evidence.

## Start here

- [Workflow integration](workflow-integration.md): provenance reports, checksums, validation policies, and a Snakemake example.
- [Code walkthrough](code-walkthrough.md): source-linked explanation of the v0.3.0 NEXUS and Snippy implementations, including coordinate validation, filtering, provenance and file safety.
- [GitHub repository](https://github.com/RhysWhite/nexcision): installation, examples, source code, issues, and release information.
- [Benchmarking and validation repository](https://github.com/RhysWhite/nexcision-benchmarking): formal correctness testing, adversarial validation, and scalability benchmarking.

## Citation and archival records

The current NEXCISION v0.3.0 release is archived at Zenodo: [10.5281/zenodo.25028271](https://doi.org/10.5281/zenodo.25028271).

The earlier NEXCISION v0.2.0 release is archived in Zenodo with DOI **[10.5281/zenodo.23357032](https://doi.org/10.5281/zenodo.23357032)**.

The earlier v0.1.1 release remains archived under **10.5281/zenodo.21936049**. The concept DOI for all NEXCISION releases is **10.5281/zenodo.21936048**.

The original published benchmarking and validation release (v0.1.0) is archived at [10.5281/zenodo.21935598](https://doi.org/10.5281/zenodo.21935598). The extended benchmarking release (v0.2.0), including Experiment 5 for Snippy, is archived at [10.5281/zenodo.25151504](https://doi.org/10.5281/zenodo.25151504).

The methods and validation are described in:

> White RT. **NEXCISION: exact, validated, and scalable excision of genomic regions from phylogenomic NEXUS matrices.** *Microbial Genomics*. 2026;12:001926. doi: [10.1099/mgen.0.001926](https://doi.org/10.1099/mgen.0.001926)
