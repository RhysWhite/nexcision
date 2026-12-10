# Changelog

## 0.3.0

- Add opt-in filtering of Snippy `core.tab` with its matching `core.ref.fa`,
  using contig-aware BED or 1-based inclusive TSV intervals.
- Preserve retained SNP-table bytes and sample order; optionally export FASTA
  or sequential DNA NEXUS with a mandatory reference-coordinate site map.
- Report overlap-aware per-region counts and deterministic SHA-256 provenance.
- Add regression tests for real Snippy-generated synthetic fixtures and
  malformed input, reference identity checks and output safety.
- Validate the adapter separately from the published v0.1.0 experiments.
- Keep the original NEXUS engine, Python API and existing command unchanged;
  no new runtime dependencies.

Direct full-genome or SNP-only FASTA and VCF input are not supported.

## 0.2.0 — 2026-10-14

- Reject MATRIX rows with conflicting reference-identifier components to avoid
  silently applying coordinate-only region masks to multiple reference axes.
- Add regression tests for mixed contigs, custom coordinate patterns, and
  failure without partial outputs.
- Recognize nested and multiline NEXUS bracket comments, keeping semicolons and
  structural keywords in comments from changing matrix boundaries or dimensions.
- Preserve comments attached to excluded rows and reject unbalanced NEXUS
  comments or quoted strings before writing output files.
- Add regression tests for comment-aware parsing and safe output handling.
- Preserve original NEXUS LF, CRLF, or CR line endings during file input,
  including mixed-style files, without affecting deterministic output hashes.
- Add byte-exact file-level regression tests for no-op filtering, row excision,
  mixed line endings, and SHA-256 provenance consistency.
- Reject row excision when recognized character-indexed NEXUS metadata
  (including CHARSET, CHARPARTITION, EXSET, WTSET, TYPESET, character labels,
  or CODONPOSSET) could become stale; likewise guard taxon-indexed structures
  when filtering non-transposed matrices. Metadata is never silently renumbered.
- Preserve metadata-bearing files unchanged for a true no-op filter, and add
  regression tests for declarations before/after MATRIX, quoted/comment text,
  forced-output safety, and dimension-policy bypass attempts.

- Distinguish character `MATRIX` commands in `DATA`/`CHARACTERS` blocks
  from independent matrices in `DISTANCES` blocks. Retain unrelated `TREES`
  and `DISTANCES` content unchanged; add regression tests for both block orders,
  multiple genuine character matrices, and character-indexed safety guards.

## 0.1.1 — 2026-08-10

- Synchronizes the public source with the implementation used in the formal NEXCISION validation.
- Rejects removal of every matrix row by default; `--allow-empty` permits this only when explicitly requested.
- Stages all requested outputs before committing them and rolls back partial writes if a multi-output operation fails.
- Handles invalid UTF-8 NEXUS and region files with controlled errors.
- Records the `allow_empty` setting in the deterministic JSON provenance report.
- Adds permanent regression tests for these safety behaviours.

## 0.1.0 — 2026-07-21

- Initial NEXCISION release.
- Inclusive region-based row excision with overlap-aware counts.
- Automatic `ntax` or transposed-matrix `nchar` correction.
- Strict validation and overwrite protection.
- Optional deterministic JSON provenance report with SHA-256 checksums.
- Example data, unit tests, GitHub Actions, citation metadata, and MIT licence.
