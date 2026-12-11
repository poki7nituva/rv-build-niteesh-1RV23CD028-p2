# Assumptions — P2: Rider COD Cash Reconciliation

## Global Rules
1. **Difference convention:** `difference = total_collected - total_expected`. Negative means the rider is short; positive means excess collection.
2. **Payment modes:** Both `CASH` and `UPI` are valid COD collection modes and count toward `total_collected`.
3. **Number formatting (`SF3022`):** Strip thousands separators before parsing so `"1,250"` in `p2_collections.csv` for `SF3022` is parsed as `1250`.

## Row-Specific Calls
4. **Prepaid / zero-COD shipment (`SF3100`):** `SF3100` (assigned to `R2`) has `expected_amount = 0` and no collection row. Treated as prepaid and not flagged as a mismatch.
5. **Exact duplicate collection (`SF3005`):** `p2_collections.csv` contains two identical rows for `SF3005` (`R1`, `2100`, `UPI`, `2026-12-05 20:06`). Treated as a sync retry: deduplicated to a single `2100` entry for `R1` and logged as deduplicated rather than an over-collection.
6. **Non-identical duplicate collection (`SF3009`):** `R5` has two `CASH` entries of `299` for `SF3009` at different timestamps (`12:56` and `19:00`). Both are retained (`598` collected) and `SF3009` is flagged under `R5` as a duplicate / over-collection (`+299`).
7. **Negative amount on another rider's shipment (`SF3007`):** `R3` collected the expected `799` (`UPI`, `19:47`), so `SF3007` is matched for `R3`. The separate row by `R4` for `-200` (`UPI`, `18:00`) is treated as an invalid negative / wrong-rider entry: excluded from `R4`'s `total_collected` and flagged under `R4` for review.
8. **Rider and amount mismatch (`SF3022`):** Expected `299` under `R3`, but `R1` collected `1250` (`CASH`, `15:30`). Credited to `R1`'s `total_collected` (since `R1` holds the cash) and flagged under `R1` as wrong rider + amount mismatch, and also flagged under `R3` as uncollected (`-299`).
9. **Unexpected shipment (`SF3999`):** `R3` collected `650` (`CASH`, `14:10`) for `SF3999`, which is absent from `p2_expected_cod.csv`. Included in `R3`'s `total_collected` and flagged under `R3` as an unexpected shipment (`+650`).
10. **Short collection (`SF3003`):** `R4` collected `399` (`CASH`) against expected `499`. Flagged under `R4` as a short collection (`-100`).
11. **Missing collections (`SF3023`, `SF3024`):** Neither `SF3023` (`R4`, `299`) nor `SF3024` (`R5`, `299`) appears in `p2_collections.csv`. Both are treated as uncollected (`0`) and flagged as missing collections (`-299` each).
