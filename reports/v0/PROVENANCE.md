# Provenance for v0 report

This directory contains the v0 Sandbox Universe report, copied from the
original run in the Aeonik Ingrain repo (commit prior to the split).

## What changed during the move

1. **Absolute filesystem paths rewritten to relative.**

   Original paths like `/Users/benlloyd/Desktop/REPO/ingrain/docs/evidence/sandbox-universe-v0/raw/<lane>/<universe>.txt`
   were rewritten to `reports/v0/raw/<lane>/<universe>.txt` in
   `results.json`, `graph.json`, `providers.json`, and `results.csv`. This is
   cosmetic — the scorer reads file contents, not paths.

2. **Local home-directory paths redacted.**

   `/Users/benlloyd/.hermes/hermes-agent/...` and similar paths in the
   subprocess command logs under `commands/` were replaced with
   `<redacted-local-path>` to avoid leaking the original author's directory
   structure.

3. **No raw provider outputs were modified.** Files under `raw/` are byte-for-byte
   identical to the original run.

4. **No scores were modified.** Scores in `results.json`, `report.md`, and
   `results.csv` are exactly what the original run produced. Cross-validated
   by re-scoring all 50 (provider, universe) pairs with the extracted v0
   scorer in `src/sandbox_universe/scorer.py` against the original
   implementation — zero divergence.

## Reproducibility caveat

To exactly reproduce this run from scratch you need:

- A working Hermes Agent install (pinned commit not yet recorded; planned for v0.1.1).
- The Hindsight provider package installed against the same Hermes.
- A healthy OpenViking server at `http://127.0.0.1:1933`.
- The `aeonik-ingrain` package installed (provides `ingrain` and `ingrain-sidecar` lanes via entry points).

Until v0.1.1 records pinned versions, this directory is the authoritative v0
evidence. Independent re-runs are welcome — open an issue with your full
command log and we'll cross-check.
