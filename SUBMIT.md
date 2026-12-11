# Submission — P2: Rider COD Cash Reconciliation

## How to run
Run `python3 app.py` and open `http://127.0.0.1:8000` in your browser.

## My first prompt
Tool: Gemini
Prompt: "Your problem for this morning's AI build round is P2, Rider COD cash reconciliation. The statement is attached, with both data files you need. Read it fully before you start. It is deliberately incomplete, and the assumptions you make are part of what is being assessed. i uploaded now i need you to help me and my git hub link is https://github.com/poki7nituva"

## Assumptions I made
- Difference formula: `total_collected - total_expected` (negative = short, positive = excess); both `CASH` and `UPI` count toward `total_collected`.
- `SF3022`: Stripped the comma in `"1,250"` to parse as `1250`; credited `1250` to `R1` (flagged as wrong rider + amount mismatch) and flagged `SF3022` as uncollected (`-299`) under assigned rider `R3`.
- `SF3100`: `expected_amount = 0` with no collection row is treated as prepaid and not flagged as a mismatch under `R2`.
- `SF3005`: Two identical rows (`R1`, `2100`, `UPI`, `2026-12-05 20:06`) are deduplicated to a single `2100` entry as a sync retry and logged separately.
- `SF3009`: Two `CASH` entries of `299` for `R5` six hours apart (`12:56` and `19:00`) are both kept (`598`) and flagged as a duplicate over-collection (`+299`).
- `SF3007`: `R3`'s `799` matches expected; `R4`'s `-200` (`UPI`, `18:00`) is excluded from `R4`'s collected total and flagged for finance review.
- `SF3999`: `R3`'s `650` (`CASH`) is included in `R3`'s collected total and flagged as not present in `p2_expected_cod.csv`.
- `SF3003`: Flagged under `R4` as short collection (`-100`, `399` collected vs `499` expected).
- `SF3023`, `SF3024`: Flagged as missing collections (`-299` each) under `R4` and `R5`.

## One thing the AI got wrong and how I caught it
Initially, the AI suggested PowerShell commands for Windows instead of Linux bash commands. I caught it immediately on my Fedora Linux terminal, switched to pure bash, and verified rider `R5`'s totals manually to confirm `SF3009` (`+299`) and `SF3024` (`-299`) were both flagged even though `R5`'s net difference is `0`.

## One bug I hit and how I fixed it
When pushing Commit 1 from the Linux terminal, `git commit` failed with `fatal: unable to auto-detect email address (got 'noel@fedora.(none)')` and GitHub rejected cached password auth. I fixed it by setting local `git config user.name` and `user.email`, then authenticating with a GitHub Personal Access Token.

## What I would do with more time
- Add CSV upload support in the browser so finance can load any day's files without restarting the server.
- Add filters by rider, payment mode (`CASH` vs `UPI`), and mismatch type, plus one-click CSV export of exception rows.
- Add automated `pytest` unit tests covering every edge case (`SF3005`, `SF3007`, `SF3009`, `SF3022`, `SF3100`, `SF3999`).
