# Installation

NEXCISION is a dependency-free Python command-line tool and requires Python 3.10 or later.

## PyPI

Install the current stable release from PyPI:

```bash
python -m pip install nexcision
```

To install the current release explicitly by version:

```bash
python -m pip install nexcision==0.3.0
```

Confirm the installed version with:

```bash
nexcise --version
```

## Bioconda

The recommended installation method for Conda-based bioinformatics environments is Bioconda:

```bash
conda install -c conda-forge -c bioconda nexcision
```

Confirm the installed version with:

```bash
nexcise --version
```

## Install the stable tagged release from GitHub

The v0.3.0 release adds optional Snippy support.

Install that exact release directly from GitHub:

```bash
python -m pip install \
  git+https://github.com/RhysWhite/nexcision.git@v0.3.0
```

Or clone the repository and install the tagged release locally:

```bash
git clone https://github.com/RhysWhite/nexcision.git
cd nexcision
git checkout v0.3.0
python -m pip install .
```

Then confirm the installation:

```bash
nexcise --version
```

Expected output:

```text
NEXCISION 0.3.0
```

## Install the current development branch

The `main` branch may contain documentation, packaging, or development changes made after the most recent tagged software release.

To install the current `main` branch:

```bash
python -m pip install \
  git+https://github.com/RhysWhite/nexcision.git
```

For reproducible analyses, prefer a tagged release or a versioned package rather than an unpinned development branch.

## Command-line entry point

Installation provides the `nexcise` command:

```bash
nexcise --help
```

The original NEXUS command accepts two required positional inputs:

```text
nexcise NEXUS REGIONS
```

where:

- `NEXUS` is the input NEXUS matrix;
- `REGIONS` is a whitespace-delimited file defining genomic intervals to remove.

Output paths, coordinate parsing, dimension handling, and explicit safety opt-ins are controlled with command-line options described in the remaining documentation.

For Snippy mode, use `nexcise --input-format snippy-tab --help`. See [Snippy integration](snippy-integration.md) for its separate input and output contract.

## Supported Python versions

The package metadata require Python 3.10 or later.

The repository test workflow runs the test suite on Python 3.10–3.14 across Ubuntu, Intel macOS, and Windows. A separate packaging job builds and installs a wheel, reruns the tests against that installed wheel, and reproduces the bundled example.

The Bioconda v0.3.0 installation also passed all 89 tests on Linux with Python 3.15.3 (13 December 2026); Python 3.15 is not yet part of the cross-platform CI matrix.

## Archival release

The current NEXCISION v0.3.0 release is archived at Zenodo: [10.5281/zenodo.25028271](https://doi.org/10.5281/zenodo.25028271).

The earlier NEXCISION v0.2.0 release is archived in Zenodo:

**DOI:** [10.5281/zenodo.23357032](https://doi.org/10.5281/zenodo.23357032)

The previous v0.1.1 release remains available at [10.5281/zenodo.21936049](https://doi.org/10.5281/zenodo.21936049).

The concept DOI covering all software versions is [10.5281/zenodo.21936048](https://doi.org/10.5281/zenodo.21936048).
