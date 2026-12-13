# NEXCISION code walkthrough

**Source snapshot: v0.3.0.** This walkthrough explains the implementation in plain English, with links to the corresponding functions in the [released source](https://github.com/RhysWhite/nexcision/tree/v0.3.0). It is intended for researchers auditing the software, including readers without extensive Python experience. It replaces the historical v0.1.1 walkthrough, which did not describe the later NEXUS safeguards or Snippy support.

For commands and file specifications, see [input formats](input-formats.md), [filtering and coordinates](filtering-and-coordinates.md), [outputs and provenance](outputs-and-provenance.md), and [Snippy integration](snippy-integration.md). The present page explains why the implementation behaves as it does, not how to call every option.

## 1. Architecture: two input paths, one coordinate operation

NEXCISION removes entire site rows if their reference coordinates intersect supplied intervals. The original NEXUS path remains the default. The Snippy adapter is explicitly selected and does not run Snippy or convert its table into a legacy NEXUS matrix before filtering.

```text
nexcise / python -m nexcision
              |
          cli.main
              |
     explicit --input-format?
          /             \
        no              yes
        |                |
  legacy NEXUS CLI   snippy_cli.main
        |                |
  filter_nexus_file  filter_snippy_file
        |                |
  NEXUS lexer,       reference FASTA,
  row coordinates,   CHR/POS/REF,
  dimension checks   allele validation
        |                |
        +------ shared --+
                |
      merge intervals / binary search
      checksum helpers / staged writes
        |                |
   filtered NEXUS    retained table or
                     FASTA / DNA NEXUS
        |                |
        +---- counts, optional report
              (site map for Snippy)
```

| File | Responsibility |
| --- | --- |
| [`pyproject.toml`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/pyproject.toml) | Packaging, Python requirement and installed command |
| [`_version.py`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/_version.py) | Runtime version constant |
| [`__init__.py`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/__init__.py) | Existing public NEXUS API and `__version__` |
| [`__main__.py`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/__main__.py) | Entry point for `python -m nexcision` |
| [`cli.py`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/cli.py) | Dispatch and original NEXUS argument parser |
| [`core.py`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py) | Original NEXUS implementation and shared utilities |
| [`snippy_cli.py`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy_cli.py) | Opt-in Snippy argument parser |
| [`snippy.py`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy.py) | Snippy table and reference validation, contig-aware filtering and exports |

Only the standard library is required at runtime. The Snippy adapter imports selected helpers from `core.py`; it does not call the NEXUS parser. The new adapter is not added to the original top-level `__all__` exports.

## 2. Entry points and command-line dispatch

The installed command is declared in `pyproject.toml`:

```toml
[project.scripts]
nexcise = "nexcision.cli:main"
```

`__main__.py` calls the same `main()` when invoked as a Python module. Both use the runtime version in `_version.py`, where `VERSION = "0.3.0"` in the tagged release.

In [`main`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/cli.py#L94-L139), the arguments before a literal `--` are inspected for the exact option `--input-format` or its `--input-format=...` form. If present, the program imports and returns the result of `snippy_cli.main(actual_argv)`. Otherwise, it uses [`build_parser`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/cli.py#L13-L91) and calls `filter_nexus_file()` with the parsed arguments. There is no extension-based format guessing. A literal `--` ends the dispatch inspection so a positional filename resembling the option is not treated as a mode selector.

The Snippy [`main`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy_cli.py#L10-L42) uses a separate `argparse` parser, with abbreviation disabled, and accepts only `snippy-tab` as the input-format choice. This makes the new mode opt-in and avoids changing the original parser's default NEXUS arguments. Use `nexcise --help` for the legacy interface and `nexcise --input-format snippy-tab --help` for the new interface.

The legacy CLI defaults to `filtered.nex` and `removed_counts_per_region.tsv`; Snippy mode requires an explicit output path and defaults to SNP-table output. Both support optional JSON reporting and explicit forced replacement. The NEXUS-specific options (`--position-regex`, `--allow-unparsed`, `--update-dimension`) are not Snippy options.

Both CLIs return exit status 0 after successful output writing. Controlled filtering errors are printed to standard error and return 2; `argparse` also exits with 2 for invalid arguments. Snippy mode additionally catches `OSError`. NEXUS warnings, such as an unresolved dimension declaration, are separate from errors and do not necessarily prevent output creation.

## 3. Coordinate model and shared interval algorithms

[`Region`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L26-L32) is an immutable record holding the original input region ID, inclusive start/end and name. The NEXUS [`FilterResult`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L36-L47) and Snippy [`SnippyResult`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy.py#L23-L29) are immutable summary records; the latter adds sample and reference-contig counts instead of NEXUS dimension information.

The interval algorithms work on 1-based, inclusive coordinates. For Snippy, a BED interval `[start, end)` is converted to `[start + 1, end]` before these algorithms are used. This conversion is not applied to the legacy NEXUS regions file.

### Interval preprocessing

[`_merge_regions`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L169-L183) sorts intervals by start and end and combines overlapping or adjacent intervals. It returns the merged intervals and a separate sorted array of their start coordinates. For example:

```text
Original regions:  10..20   15..25   26..30   50..55
Merged intervals:  10..30                     50..55
Starts:            [10, 50]
```

This merged representation is used for exclusion membership, not as a substitute for the original named intervals in the counts report. In Snippy mode the merging is performed independently for each contig.

### Binary-search membership

[`_is_excluded`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L186-L192) uses the following code:

```python
index = bisect.bisect_right(starts, position) - 1
return index >= 0 and position <= intervals[index][1]
```

`bisect_right()` finds where the position would be inserted after equal starts. Subtracting one finds the last interval whose start does not exceed the position. Because the intervals are disjoint and sorted, only its end needs checking. Both endpoints are inclusive; a position before the first start yields a negative index and is not excluded.

### Independent regional counts

[`_counts_tsv`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L560-L577) sorts the removed positions and uses two binary searches for every original region:

```python
left = bisect.bisect_left(positions, region.start)
right = bisect.bisect_right(positions, region.end)
```

The difference `right - left` counts removed rows inside that region. Snippy uses the equivalent calculation on the removed positions belonging to each contig. An overlapping site is removed once from the matrix but may contribute to several regional counts. Summing the regional counts is therefore not a reliable estimate of the unique number of removed rows.

For `R` intervals and `M` merged intervals, preprocessing takes O(R log R) time and each membership query takes O(log M) time (constant work when there are no intervals in the relevant group). Sorting the `D` removed positions takes O(D log D); each regional count uses two O(log D) searches when D is positive. These describe the interval operations, not total parsing, export or memory costs.

## 4. Original NEXUS input path

### 4.1 Read input files without normalising the matrix

[`filter_nexus_file`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L823-L896) is the file-level entry point. It resolves input and output paths, rejects duplicate output destinations and prevents outputs from resolving to an input. It reads the NEXUS text with `encoding="utf-8", newline=""`, rather than `Path.read_text()` with universal newline translation. This preserves CRLF, LF and lone CR line endings. Invalid UTF-8 and controlled I/O errors are reported as `NexusFilterError`.

[`load_regions`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L50-L110) accepts a whitespace-delimited file containing start, end and optional name. Blank lines, `#` comments and a header beginning with `start` are skipped. Coordinates must be integers greater than zero. Reversed endpoints are swapped; unnamed regions receive generated names; an empty effective region set is rejected. This is the legacy single-coordinate-axis format, not the Snippy contig-aware TSV format.

### 4.2 Extract the genomic coordinate and reference label

[`compile_position_pattern`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L113-L125) compiles the regular expression and requires exactly one capture group. The default is `_(\d+)$`. [`_parse_coordinate_label`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L128-L160) examines the first whitespace-delimited token, strips enclosing quote characters, captures the integer position and derives a reference label by removing only the captured substring from the token.

```text
Token          Captured position   Derived label
CP013831_180   180                 CP013831_
CP013831_250   250                 CP013831_
CP999999_180   180                 CP999999_
```

A non-integer or non-positive captured coordinate is rejected. A token that does not match the regex is unparsed; by default the filtering function rejects that row. The existing public helper [`extract_position`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L163-L166) returns just the coordinate (or `None` for a non-match).

The derived label is compared for every successfully parsed row, even those that will be removed. Different labels are rejected because the legacy regions file does not distinguish coordinate axes. `--allow-unparsed` does not disable this mixed-reference guard. It only allows rows without a regex match to be preserved; their eligibility for exclusion cannot be determined.

The NEXUS path does not receive a reference FASTA. It checks label consistency and positive coordinates, not the biological identity, length or alleles of the underlying reference.

### 4.3 Recognise syntax without rewriting the source

[`_NexusScanner`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L195-L271) tracks nested bracket comments and quoted strings across lines. Its `scan()` method returns three representations of the original line:

| Representation | Use |
| --- | --- |
| `visible` | Masks comments with spaces but leaves quoted text available for row parsing |
| `syntax` | Masks comments and quoted strings so their keywords and semicolons cannot be treated as commands |
| `comments` | Retains comment characters and line endings, masking other characters, when a comment is present |

Character offsets are preserved, including newline characters. Doubled quote characters inside a quote are treated as an escaped quote. Unmatched closing brackets, unterminated comments and unterminated quotes cause errors. Ordinary lines with no comment or quote metacharacters use a fast path without the per-character loop. [`_nexus_syntax`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L274-L283) applies the same scanner to a complete string for subsequent syntax checks.

For instance, a semicolon in `[note; not a terminator]` cannot end the matrix. Nor can the word `MATRIX` inside a quoted string create a second matrix command. This scanner is intentionally not a complete general-purpose NEXUS grammar.

### 4.4 Locate and filter the site matrix

[`filter_nexus_text`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L599-L779) performs the in-memory transformation. First it validates the region set, compiles the position pattern, merges intervals and splits the original string with line endings retained. A full lexical scan locates standalone `MATRIX` commands and tracks `BEGIN`/`END` block boundaries. A candidate must be outside a named block or inside `DATA` or `CHARACTERS`. A legitimate `MATRIX` in a `DISTANCES` block is not treated as a second site matrix. Zero or multiple candidate site matrices cause an error.

The second pass processes the selected block until the first actual unquoted, uncommented semicolon. The function:

1. Copies the original prefix through the `MATRIX` command.
2. Preserves blank lines and comment-only lines.
3. Extracts the position and verifies a common derived reference label for parsed rows.
4. Uses `_is_excluded()` to decide whether to omit each complete data row.
5. Retains non-target rows in their original order and text. If an excised row carries a comment or the actual terminator, preserves the comment representation or terminator and trailing text instead of deleting those structural elements.
6. Preserves the text after the matrix and rejects an unterminated matrix or one with no parsed coordinate-labelled rows.
7. Refuses to produce zero retained rows unless `--allow-empty` is supplied.

`matrix_rows_read` counts parsed and explicitly permitted unparsed data rows, not blank or comment-only lines. `rows_kept` includes permitted unparsed rows. Thus `matrix_rows_read = rows_removed + rows_kept`.

### 4.5 Protect indexed metadata

When at least one row is removed, [`_reject_indexed_metadata`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L338-L377) checks commands outside the selected matrix. It uses masked syntax and splits real semicolon-delimited statements. Known character-indexed metadata, for example `CHARSET`, `CHARPARTITION`, `CHARLABELS` and `WTSET`, is rejected rather than silently left with stale indices. For non-transposed input, known taxon-linked commands such as `TAXLABELS`, `TAXSET`, `TRANSLATE` and `TREE` are also rejected. The actual input `TRANSPOSE` declaration, not the dimension override, determines the latter guard.

A no-removal operation does not trigger this metadata restriction. Auxiliary blocks can be preserved when they do not trigger the known hazards. The guard is conservative but does not claim to recognise every positional extension or prove arbitrary NEXUS metadata remains meaningful.

### 4.6 Update the declared dimension conservatively

[`_matrix_is_transposed`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L286-L297) checks the relevant `FORMAT` commands for `TRANSPOSE`, including explicit disabling values. [`_resolve_dimension`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L380-L389) implements the `auto`, `ntax`, `nchar`, and `none` policies. Automatic mode selects `nchar` for transposed matrices and `ntax` otherwise.

[`_update_dimension`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L392-L442) masks comments and quoted strings before locating the chosen declaration in the prefix. It replaces only the numeric span when exactly one matching field exists and its declared value matches the original observed data-row count. An absent, ambiguous or inconsistent declaration is left unchanged with a warning; `none` skips the update. An explicit dimension selection changes which field is considered but does not bypass the original-count or metadata checks.

A typical transposed matrix with `nchar=5` and three removed site rows becomes `nchar=2`; `ntax` is unchanged. The bundled legacy example is deliberately non-transposed, so its `ntax=5` becomes `ntax=2`, with `nchar=4` unchanged. These two orientations must not be confused.

### 4.7 Return and write outputs

`filter_nexus_text()` returns the filtered string, per-region counts TSV and `FilterResult`. The file-level caller optionally creates the JSON report with [`_run_report`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L782-L820) and sends all requested outputs to the shared writer described in Section 6. The CLI prints counts, dimension information and any warnings only after that call returns.

## 5. Snippy input path (v0.3.0)

The new adapter filters a strict SNP table using explicit reference coordinates. Its file-level entry point is [`filter_snippy_file`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy.py#L101-L224). It does not use `_NexusScanner`, extract coordinates from concatenated labels or modify the old NEXUS dimension logic.

### 5.1 Validate file paths and read bytes

The adapter checks the output format and requires a site map for FASTA or NEXUS export. `--include-reference` is rejected in SNP-table mode. Input and destination paths must all resolve to distinct paths, and existing hard-link aliases are checked using `samefile()`. [`_read`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy.py#L32-L37) reads the raw bytes once, decodes them as UTF-8 and calculates the SHA-256 digest of those same bytes. This preserves line endings and binds the input digest to the bytes parsed in this mode.

### 5.2 Parse the reference FASTA

[`_reference`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy.py#L40-L59) builds a dictionary mapping the first whitespace-delimited field of each FASTA header to its concatenated sequence. It rejects empty or duplicate identifiers, invalid sequence characters, sequence text before a header and empty reference sequences. IUPAC DNA ambiguity symbols are allowed in the reference sequence as a whole; sequences are stored in uppercase for comparisons.

For a SNP table row `(CHR, POS, REF)`, the adapter checks whether `CHR` exists, whether `1 <= POS <= length(CHR)`, and whether the REF allele agrees with `reference[CHR][POS - 1]` case-insensitively. Python strings are zero-indexed, hence the subtraction of one. Only single A/C/G/T alleles are accepted at table sites, even when the reference contains ambiguity elsewhere.

These checks detect incompatible coordinates and observed reference alleles. They cannot prove reference identity at positions absent from the table. Supply the `core.ref.fa` from the same Snippy run, not merely a similar assembly.

### 5.3 Parse BED or contig-aware TSV regions

[`SnippyRegion`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy.py#L17-L19) pairs a contig identifier with the shared `Region` record. [`_coordinate`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy.py#L62-L65) accepts digit-only coordinate strings of at most 20 characters. [`_regions`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy.py#L68-L98) validates the selected interval format, contig and reference bounds. It assigns IDs in input order and ignores blank lines and `#` comments.

| Format | Fields | Conversion |
| --- | --- | --- |
| Snippy TSV (default) | `chromosome`, `start`, `end`, optional `name`, tab-separated; optional exact header | Already 1-based, inclusive |
| BED | At least three tab-separated columns, optional fourth name; later columns ignored | Start increases by 1; end stays unchanged |

Empty, reversed, unknown-contig and out-of-bounds intervals are errors. Unlike the legacy NEXUS path, reversed intervals are not silently swapped and an empty effective region set is permitted as a no-exclusion operation. BED track/browser directives are not supported. An interval on a reference contig with no SNPs remains valid and receives a zero count.

For each contig, the adapter calls the shared `_merge_regions()` on only that contig's intervals. Identical numerical positions on different replicons are therefore never conflated.

### 5.4 Validate each table row before deciding whether to remove it

The input header must start with the exact fields `CHR`, `POS`, `REF`, followed by at least one unique sample identifier without whitespace or control characters. The adapter retains the original header and splits the remaining rows into tab-delimited fields. For every row it verifies:

- the number of columns matches the header;
- the contig is present in the supplied reference and the coordinate is valid;
- REF agrees with the supplied reference base;
- every REF and sample allele is exactly one A/C/G/T character, case-insensitively;
- the `(contig, position)` pair has not already appeared.

The duplicate check is contig-specific and does not require positions to be sorted. Missing calls, ambiguity symbols, gaps, empty fields and multi-base alleles are rejected. This validation happens even for rows that would subsequently be excluded, so masking cannot conceal malformed data.

The core decision is equivalent to this excerpt:

```python
if contig in merged and _is_excluded(pos, *merged[contig]):
    removed[contig].append(pos)
    nremoved += 1
    continue
nkept += 1
```

For retained sites, the adapter either copies the original line or appends allele bytes to the sample sequences. It tracks removed positions by contig for independent regional counting. When no sites remain, only table output with explicit `--allow-empty` is permitted; empty alignments are never generated.

### 5.5 Construct the chosen output

| Output format | Implementation |
| --- | --- |
| `snippy-tab` | Original header and retained rows, with original UTF-8 bytes, order and line endings |
| `fasta` | One sequence per selected taxon; retained allele case and input order preserved; lines wrapped at 80 characters |
| `nexus` | New sequential DNA NEXUS alignment; one row per taxon; `ntax` is the number of exported taxa and `nchar` the retained site count |

For alignment output, a bytearray is accumulated for each sample, in table order. REF is metadata by default and does not become a sample. `--include-reference` explicitly adds a first taxon named `Reference`. The adapter rejects a conflicting sample name and, for NEXUS, taxon labels that collide case-insensitively. NEXUS labels are single-quoted with internal apostrophes doubled. The output DNA NEXUS is a standard taxon-by-character alignment, not a coordinate-labelled transposed matrix suitable for re-entering the legacy filter.

The adapter does not add genome-wide invariant positions, recalculate the core, impute missing calls or remove sites that become invariant among the selected samples. A table-derived FASTA can therefore differ from Snippy's `core.aln`, which is generated separately from `core.full.aln`. Exporting a reference-inclusive alignment or excluding the reference is an analytical choice, not just a change in file format.

### 5.6 Record original genomic coordinates

Alignment exports require `--site-map`; a table export can also request one. The map starts with `alignment_column`, `CHR`, `POS`, `REF`. For each retained site it records the running 1-based retained-site index and original reference position and allele. The resulting alignment columns are not genomic positions. The adapter does not infer mappings from arbitrary alignment columns or from Gubbins output. In particular, concatenated reference offsets for a multi-contig Snippy full alignment must be converted to the corresponding contig coordinates before constructing BED or TSV intervals.

### 5.7 Counts and provenance

The Snippy counts table includes a `chromosome` column in addition to region ID, name, start, end and removed rows. Coordinates in this report are always 1-based and inclusive. Counts are calculated from the sorted removed positions for the relevant contig, preserving the order of the original regions and reporting zero counts when appropriate.

The optional JSON report has schema marker `nexcision-snippy-v1`. It records the version, paths and hashes of the table, regions and reference, selected input/output/region formats, `include_reference` and `allow_empty`, the summary results, and the output hashes for the retained table or alignment, counts and optional site map. The report itself is not listed as one of its own hashed outputs.

## 6. Shared file safety and provenance

### 6.1 Stage and commit outputs

Both file-level paths call [`_write_outputs_atomically`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L445-L557) only after preparing all requested output contents. The writer:

1. Resolves destination paths and rejects nested destinations, directories used as files and existing outputs unless `--force` is supplied.
2. Creates parent directories as necessary and stages every output in a temporary UTF-8 file in its destination directory, preserving the supplied newline characters.
3. With `--force`, moves existing files aside to temporary backup paths.
4. Uses `os.replace()` to move each staged file into its final location, recording successful replacements.
5. If an `OSError` occurs, attempts to remove temporary and newly committed files and restore existing backups before reporting the failure. Successful completion removes backups.

Each replacement is a filesystem operation; multiple destinations are not one indivisible filesystem transaction. Rollback is best-effort and cannot guarantee recovery after a process kill, power loss, concurrent writers or a failure during rollback itself. The function is designed for ordinary controlled failures, not crash-durable multi-file transactions. Input-path checking is performed by the calling adapter; the Snippy path additionally checks existing hard links, which the legacy resolved-path check does not.

### 6.2 What a checksum verifies

[`_sha256_bytes`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L580-L581), [`_sha256_text`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L584-L585) and [`_sha256_file`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L588-L596) use the standard-library SHA-256 implementation. Text hashes use UTF-8 encoding; `_sha256_file` reads binary chunks of 1 MiB. NEXUS reports hash the input files through `_sha256_file()` when constructing the report and hash the output strings before writing them. Snippy input hashes are calculated from the bytes already read. Keep inputs unchanged during a run.

Reports use sorted JSON keys and fixed indentation, without generated timestamps. They are reproducible for identical inputs, parameters, version and recorded path strings. A different path or version can change the report even if the retained alignment is identical. A digest verifies byte identity, not whether an exclusion interval is biologically justified. Neither report includes its own digest.

## 7. Worked examples

### 7.1 Original bundled NEXUS example

The input in `examples/input.nex` contains five coordinate-labelled rows at positions 100, 180, 250, 320 and 500. The intervals are 170–260 and 300–350. The positions 180, 250 and 320 are removed; 100 and 500 remain. Counts are 2 and 1; the declared `ntax` changes from 5 to 2 because this example is non-transposed. `nchar=4` remains unchanged.

```bash
nexcise examples/input.nex examples/regions.tsv \
  --output filtered.nex --counts counts.tsv --report report.json
cmp filtered.nex examples/expected_filtered.nex
cmp counts.tsv examples/expected_removed_counts_per_region.tsv
```

Run this from a clean copy of the repository with the released package installed and no existing output files of the same names.

### 7.2 Bundled Snippy-format example

The example in `examples/snippy/` is an illustrative table, not a claim that it was generated by Snippy. Its five sites are shown below:

| CHR | POS | REF | A | B |
| --- | ---: | --- | --- | --- |
| chr | 1 | A | G | A |
| chr | 2 | C | C | T |
| chr | 3 | G | A | G |
| chr | 4 | T | T | A |
| plasmid | 2 | T | C | T |

The BED intervals `chr 0 3` and `chr 1 2` correspond to 1–3 and 2–2 on `chr`. The merged union removes three rows, not four. The individual region counts are 3 and 1. `plasmid:2` is retained even though `chr:2` is removed. With the reference included, the output FASTA is:

```fasta
>Reference
TT
>A
TC
>B
AT
```

The site map records column 1 as `chr:4` and column 2 as `plasmid:2`.

```bash
nexcise examples/snippy/core.tab examples/snippy/regions.bed \
  --input-format snippy-tab --reference examples/snippy/core.ref.fa \
  --regions-format bed --output-format fasta --include-reference \
  --output snippy-filtered.aln --site-map snippy-sites.tsv \
  --counts snippy-counts.tsv --report snippy-report.json
cmp snippy-filtered.aln examples/snippy/expected_filtered.aln
cmp snippy-sites.tsv examples/snippy/expected_sites.tsv
cmp snippy-counts.tsv examples/snippy/expected_counts.tsv
```

This exercises the new input path without installing Snippy. A separate regression fixture generated by genuine Snippy is used in the test suite (Section 9).

## 8. Choosing the correct mode and interpreting results

| Question | NEXUS path | Snippy path |
| --- | --- | --- |
| Which site is identified? | Numeric capture from first row token; one derived reference label | Explicit `(CHR, POS)` pair |
| Reference FASTA required? | No | Yes, matching `core.ref.fa` |
| Exclusions | Nonempty legacy 1-based intervals | Contig TSV or BED; empty list allowed |
| Reversed intervals | Normalised | Rejected |
| Duplicate site handling | No explicit uniqueness check for coordinates | Duplicate `(CHR, POS)` rejected |
| Unparsed or ambiguous data | Nonmatching labels rejected unless opted in; state strings not interpreted | Malformed rows and non-ACGT allele states rejected |
| Output | Original NEXUS with excised rows and conditional dimension update | Original table subset or new alignment |
| Zero retained sites | Explicit `--allow-empty` | Explicit `--allow-empty` for table only |
| Coordinate map | Not a separate output in this mode | Required for alignment exports |

NEXCISION does not call variants, predict recombination, detect mobile elements or determine transmission. It removes the supplied union of intervals globally. Branch-specific recombination masking is not equivalent to globally removing that union. Snippy already supports BED masking during `snippy-core`; NEXCISION provides a post-processing route for an existing table, with separate regional counts and provenance. The full alignment `core.full.aln`, SNP-only `core.aln`, and VCF are not accepted directly by the v0.3.0 adapter.

The implementation is in-memory rather than streaming: NEXUS holds input text, output lines and final output strings; Snippy holds input text, reference sequences, a set of observed coordinates, retained lines or per-taxon bytearrays, and requested output strings. Validate the memory requirements for the intended workload. The published NEXUS performance figures are not Snippy benchmarks.

## 9. Tests and independent evidence

The v0.3.0 suite contains 89 `unittest` cases. The following are links to the tagged tests:

| Test file | Scope |
| --- | --- |
| [`test_cli.py`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/tests/test_cli.py) | Original CLI example and controlled invalid input |
| [`test_core.py`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/tests/test_core.py) | Intervals, parser, dimensions, mixed axes, comments, byte preservation, auxiliary blocks and indexed metadata |
| [`test_release_safety.py`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/tests/test_release_safety.py) | Empty-output opt-in, UTF-8 errors, output transactions and provenance |
| [`test_snippy.py`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/tests/test_snippy.py) | New input validation, interval semantics, exports, reports and randomised independent oracle |
| [`test_snippy_release.py`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/tests/test_snippy_release.py) | Final safety cases, taxon labels, path aliases, rollback and genuine Snippy-generated fixture |

The permanent controlled fixture under [`tests/fixtures/snippy_5a/`](https://github.com/RhysWhite/nexcision/tree/v0.3.0/tests/fixtures/snippy_5a) checks retained table and reference-inclusive FASTA against observed native Snippy v4.6.0 masking output without requiring Snippy in the test environment.

To run the source suite from the repository root:

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

The formal results in [White (2026)](https://doi.org/10.1099/mgen.0.001926) apply to the frozen NEXUS v0.1.0 validation. The additional Snippy evidence is maintained separately in [Experiment 5](https://github.com/RhysWhite/nexcision-benchmarking/tree/34c18d1/experiments/experiment_5_snippy_interoperability). The controlled comparison (5A) used two replicons, three synthetic assemblies and ten known variant sites; NEXCISION and native Snippy retained the same six sites and produced byte-identical reference-inclusive FASTA for that fixture. The scale experiment (5D) passed all 24 table/FASTA runs across four configurations and three repetitions per format. Its largest input comprised 100,000 sites across 500 samples (101,383,300 bytes), with median times of 23.58 s (table) and 27.28 s (FASTA) and maximum observed process peak RSS of 384.51 MiB on Linux/Python 3.10.14. The experimental development commit was `afdaaabec50c85de8e02815a0e434b4a1d3f1194`. The release adds the permanent fixture and safety tests. Public biological-validation scripts are also available there; observed biological datasets are not distributed in that repository. These results do not establish equivalence on every Snippy dataset or performance for untested formats and sizes.

See [validation and benchmarking](validation.md) and [Snippy integration](snippy-integration.md) for the experimental scope and limitations.

## 10. Source audit index

The links below point to the v0.3.0 tag and function ranges rather than the moving `main` branch. They allow the walkthrough to be checked against the released implementation directly.

| Module | Symbol |
| --- | --- |
| `cli.py` | [`build_parser`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/cli.py#L13-L91) |
| `cli.py` | [`main`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/cli.py#L94-L139) |
| `core.py` | [`NexusFilterError`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L21-L22) |
| `core.py` | [`Region`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L26-L32) |
| `core.py` | [`FilterResult`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L36-L47) |
| `core.py` | [`load_regions`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L50-L110) |
| `core.py` | [`compile_position_pattern`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L113-L125) |
| `core.py` | [`_parse_coordinate_label`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L128-L160) |
| `core.py` | [`extract_position`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L163-L166) |
| `core.py` | [`_merge_regions`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L169-L183) |
| `core.py` | [`_is_excluded`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L186-L192) |
| `core.py` | [`_NexusScanner`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L195-L271) |
| `core.py` | [`_nexus_syntax`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L274-L283) |
| `core.py` | [`_matrix_is_transposed`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L286-L297) |
| `core.py` | [`_reject_indexed_metadata`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L338-L377) |
| `core.py` | [`_resolve_dimension`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L380-L389) |
| `core.py` | [`_update_dimension`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L392-L442) |
| `core.py` | [`_write_outputs_atomically`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L445-L557) |
| `core.py` | [`_counts_tsv`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L560-L577) |
| `core.py` | [`_sha256_bytes`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L580-L581) |
| `core.py` | [`_sha256_text`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L584-L585) |
| `core.py` | [`_sha256_file`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L588-L596) |
| `core.py` | [`filter_nexus_text`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L599-L779) |
| `core.py` | [`_run_report`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L782-L820) |
| `core.py` | [`filter_nexus_file`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/core.py#L823-L896) |
| `snippy_cli.py` | [`main`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy_cli.py#L10-L42) |
| `snippy.py` | [`SnippyRegion`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy.py#L17-L19) |
| `snippy.py` | [`SnippyResult`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy.py#L23-L29) |
| `snippy.py` | [`_read`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy.py#L32-L37) |
| `snippy.py` | [`_reference`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy.py#L40-L59) |
| `snippy.py` | [`_coordinate`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy.py#L62-L65) |
| `snippy.py` | [`_regions`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy.py#L68-L98) |
| `snippy.py` | [`filter_snippy_file`](https://github.com/RhysWhite/nexcision/blob/v0.3.0/src/nexcision/snippy.py#L101-L224) |

When reviewing a later release, compare the changed functions against this source snapshot and regenerate the walkthrough or explicitly label it as historical. The released source is authoritative if the documentation and implementation differ.
