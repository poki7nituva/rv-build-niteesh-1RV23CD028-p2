# P2 — Rider COD Cash Reconciliation

Web app that reconciles expected COD amounts (`p2_expected_cod.csv`) against rider-recorded payments (`p2_collections.csv`) per rider.

## Run
Run `python3 app.py` and open `http://127.0.0.1:8000` in a browser (JSON output at `/api/report`).

## Test
Run `python3 -m unittest test_app.py -v`.

## Docs
- [ASSUMPTIONS.md](ASSUMPTIONS.md) — row-level reconciliation calls declared in Commit 1
- [SUBMIT.md](SUBMIT.md) — submission summary and notes
