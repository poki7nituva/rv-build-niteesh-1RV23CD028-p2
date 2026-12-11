import csv
import html
import json
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
EXPECTED_FILE = BASE_DIR / "p2_expected_cod.csv"
COLLECTIONS_FILE = BASE_DIR / "p2_collections.csv"


def parse_amount(raw):
    return float(raw.strip().replace(",", ""))


def fmt_num(val):
    if val == int(val):
        return f"{int(val):,}"
    return f"{val:,.2f}"


def fmt_diff(val):
    if val > 0:
        return f"+{fmt_num(val)}"
    if val < 0:
        return f"-{fmt_num(abs(val))}"
    return "0"


def build_report():
    expected_by_shipment = {}
    riders = set()

    with open(EXPECTED_FILE, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            sid = row["shipment_id"].strip()
            rid = row["rider_id"].strip()
            amt = parse_amount(row["expected_amount"])
            expected_by_shipment[sid] = {
                "shipment_id": sid,
                "rider_id": rid,
                "expected_amount": amt,
            }
            riders.add(rid)

    seen_exact = set()
    collections = []
    deduplicated_notes = defaultdict(list)

    with open(COLLECTIONS_FILE, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rid = row["rider_id"].strip()
            sid = row["shipment_id"].strip()
            raw_amt = row["amount"].strip()
            amt = parse_amount(raw_amt)
            mode = row["mode"].strip().upper()
            ts = row["collected_at"].strip()
            riders.add(rid)

            key = (rid, sid, amt, mode, ts)
            if key in seen_exact:
                exp_amt = (
                    expected_by_shipment[sid]["expected_amount"]
                    if sid in expected_by_shipment
                    else 0.0
                )
                deduplicated_notes[rid].append(
                    {
                        "shipment_id": sid,
                        "expected": exp_amt,
                        "collected": amt,
                        "difference": 0.0,
                        "reason": f"Exact duplicate sync row ignored ({mode} at {ts}, amount {fmt_num(amt)})",
                    }
                )
                continue

            seen_exact.add(key)
            collections.append(
                {
                    "rider_id": rid,
                    "shipment_id": sid,
                    "amount": amt,
                    "mode": mode,
                    "collected_at": ts,
                }
            )

    rider_expected = defaultdict(float)
    rider_collected = defaultdict(float)
    rider_cash = defaultdict(float)
    rider_upi = defaultdict(float)
    rider_mismatches = defaultdict(list)

    for exp in expected_by_shipment.values():
        rider_expected[exp["rider_id"]] += exp["expected_amount"]

    col_by_shipment = defaultdict(list)
    for c in collections:
        col_by_shipment[c["shipment_id"]].append(c)

    all_shipments = sorted(set(expected_by_shipment.keys()) | set(col_by_shipment.keys()))

    for sid in all_shipments:
        exp = expected_by_shipment.get(sid)
        cols = col_by_shipment.get(sid, [])

        if exp is None:
            for c in cols:
                rid = c["rider_id"]
                if c["amount"] < 0:
                    rider_mismatches[rid].append(
                        {
                            "shipment_id": sid,
                            "expected": 0.0,
                            "collected": c["amount"],
                            "difference": 0.0,
                            "reason": f"Unexpected shipment with invalid negative amount ({fmt_num(c['amount'])}, {c['mode']} at {c['collected_at']}); excluded from total",
                        }
                    )
                else:
                    rider_collected[rid] += c["amount"]
                    if c["mode"] == "CASH":
                        rider_cash[rid] += c["amount"]
                    else:
                        rider_upi[rid] += c["amount"]
                    rider_mismatches[rid].append(
                        {
                            "shipment_id": sid,
                            "expected": 0.0,
                            "collected": c["amount"],
                            "difference": c["amount"],
                            "reason": f"Unexpected shipment not in expected COD list ({c['mode']} at {c['collected_at']})",
                        }
                    )
            continue

        exp_rid = exp["rider_id"]
        exp_amt = exp["expected_amount"]

        if exp_amt == 0 and not cols:
            continue

        if not cols:
            rider_mismatches[exp_rid].append(
                {
                    "shipment_id": sid,
                    "expected": exp_amt,
                    "collected": 0.0,
                    "difference": -exp_amt,
                    "reason": "Missing collection (no payment recorded)",
                }
            )
            continue

        own_cols = [c for c in cols if c["rider_id"] == exp_rid]
        other_cols = [c for c in cols if c["rider_id"] != exp_rid]

        for c in other_cols:
            other_rid = c["rider_id"]
            if c["amount"] < 0:
                rider_mismatches[other_rid].append(
                    {
                        "shipment_id": sid,
                        "expected": 0.0,
                        "collected": c["amount"],
                        "difference": 0.0,
                        "reason": f"Invalid negative amount ({fmt_num(c['amount'])}) logged on {exp_rid}'s shipment ({c['mode']} at {c['collected_at']}); excluded from total",
                    }
                )
            else:
                rider_collected[other_rid] += c["amount"]
                if c["mode"] == "CASH":
                    rider_cash[other_rid] += c["amount"]
                else:
                    rider_upi[other_rid] += c["amount"]
                reason = f"Wrong rider (assigned to {exp_rid}, expected {fmt_num(exp_amt)})"
                if c["amount"] != exp_amt:
                    reason += f" and amount mismatch (collected {fmt_num(c['amount'])} via {c['mode']})"
                rider_mismatches[other_rid].append(
                    {
                        "shipment_id": sid,
                        "expected": 0.0,
                        "collected": c["amount"],
                        "difference": c["amount"],
                        "reason": reason,
                    }
                )

        if not own_cols:
            other_rids = ", ".join(sorted({c["rider_id"] for c in other_cols}))
            rider_mismatches[exp_rid].append(
                {
                    "shipment_id": sid,
                    "expected": exp_amt,
                    "collected": 0.0,
                    "difference": -exp_amt,
                    "reason": f"Uncollected by assigned rider (logged under {other_rids} instead)",
                }
            )
            continue

        valid_own = []
        for c in own_cols:
            if c["amount"] < 0:
                rider_mismatches[exp_rid].append(
                    {
                        "shipment_id": sid,
                        "expected": exp_amt,
                        "collected": c["amount"],
                        "difference": 0.0,
                        "reason": f"Invalid negative amount ({fmt_num(c['amount'])}, {c['mode']} at {c['collected_at']}); excluded from total",
                    }
                )
            else:
                valid_own.append(c)
                rider_collected[exp_rid] += c["amount"]
                if c["mode"] == "CASH":
                    rider_cash[exp_rid] += c["amount"]
                else:
                    rider_upi[exp_rid] += c["amount"]

        own_total = sum(c["amount"] for c in valid_own)
        diff = own_total - exp_amt

        if len(valid_own) > 1:
            times = ", ".join(c["collected_at"] for c in valid_own)
            rider_mismatches[exp_rid].append(
                {
                    "shipment_id": sid,
                    "expected": exp_amt,
                    "collected": own_total,
                    "difference": diff,
                    "reason": f"Duplicate non-identical collection ({len(valid_own)} entries at {times})",
                }
            )
        elif diff < 0:
            rider_mismatches[exp_rid].append(
                {
                    "shipment_id": sid,
                    "expected": exp_amt,
                    "collected": own_total,
                    "difference": diff,
                    "reason": f"Short collection (expected {fmt_num(exp_amt)}, collected {fmt_num(own_total)})",
                }
            )
        elif diff > 0:
            rider_mismatches[exp_rid].append(
                {
                    "shipment_id": sid,
                    "expected": exp_amt,
                    "collected": own_total,
                    "difference": diff,
                    "reason": f"Over-collection (expected {fmt_num(exp_amt)}, collected {fmt_num(own_total)})",
                }
            )

    report = []
    for rid in sorted(riders):
        exp_t = rider_expected[rid]
        col_t = rider_collected[rid]
        diff_t = col_t - exp_t
        mismatches = rider_mismatches[rid]
        if diff_t == 0 and not mismatches:
            status = "Matched"
        elif diff_t == 0 and mismatches:
            status = "Net 0 (Offsetting Mismatches)"
        elif diff_t < 0:
            status = "Short"
        else:
            status = "Excess"
        report.append(
            {
                "rider_id": rid,
                "total_expected": exp_t,
                "total_collected": col_t,
                "cash_collected": rider_cash[rid],
                "upi_collected": rider_upi[rid],
                "difference": diff_t,
                "status": status,
                "mismatches": mismatches,
                "deduplicated": deduplicated_notes[rid],
            }
        )
    return report


def render_html(report):
    total_exp = sum(r["total_expected"] for r in report)
    total_col = sum(r["total_collected"] for r in report)
    total_cash = sum(r["cash_collected"] for r in report)
    total_upi = sum(r["upi_collected"] for r in report)
    total_diff = total_col - total_exp

    summary_rows = []
    for r in report:
        diff_cls = "pos" if r["difference"] > 0 else ("neg" if r["difference"] < 0 else "zero")
        summary_rows.append(
            f"<tr>"
            f"<td><a href='#{html.escape(r['rider_id'])}'><strong>{html.escape(r['rider_id'])}</strong></a></td>"
            f"<td class='num'>{fmt_num(r['total_expected'])}</td>"
            f"<td class='num'>{fmt_num(r['total_collected'])}</td>"
            f"<td class='num'>{fmt_num(r['cash_collected'])}</td>"
            f"<td class='num'>{fmt_num(r['upi_collected'])}</td>"
            f"<td class='num {diff_cls}'>{fmt_diff(r['difference'])}</td>"
            f"<td class='num'>{len(r['mismatches'])}</td>"
            f"<td>{html.escape(r['status'])}</td>"
            f"</tr>"
        )

    detail_sections = []
    for r in report:
        rid = html.escape(r["rider_id"])
        section = [
            f"<section id='{rid}' class='card'>",
            f"<h2>Rider {rid} — Expected: {fmt_num(r['total_expected'])} | Collected: {fmt_num(r['total_collected'])} | Difference: {fmt_diff(r['difference'])} ({html.escape(r['status'])})</h2>",
        ]
        if r["mismatches"]:
            section.append(
                "<table><thead><tr><th>Shipment ID</th><th class='num'>Expected</th><th class='num'>Collected</th><th class='num'>Difference</th><th>Reason</th></tr></thead><tbody>"
            )
            for m in r["mismatches"]:
                d_cls = "pos" if m["difference"] > 0 else ("neg" if m["difference"] < 0 else "zero")
                section.append(
                    f"<tr>"
                    f"<td>{html.escape(m['shipment_id'])}</td>"
                    f"<td class='num'>{fmt_num(m['expected'])}</td>"
                    f"<td class='num'>{fmt_num(m['collected'])}</td>"
                    f"<td class='num {d_cls}'>{fmt_diff(m['difference'])}</td>"
                    f"<td>{html.escape(m['reason'])}</td>"
                    f"</tr>"
                )
            section.append("</tbody></table>")
        else:
            section.append("<p>No mismatched shipments.</p>")

        if r["deduplicated"]:
            notes = "".join(
                f"<li><strong>{html.escape(d['shipment_id'])}</strong>: {html.escape(d['reason'])}</li>"
                for d in r["deduplicated"]
            )
            section.append(f"<p class='note'><strong>Deduplicated exact sync retries:</strong></p><ul>{notes}</ul>")

        section.append("</section>")
        detail_sections.append("\n".join(section))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Rider COD Cash Reconciliation</title>
<style>
body {{ font-family: system-ui, -apple-system, sans-serif; margin: 24px auto; max-width: 1050px; padding: 0 16px; color: #111; }}
h1 {{ margin-bottom: 4px; }}
p.sub {{ color: #555; margin-top: 0; }}
table {{ border-collapse: collapse; width: 100%; margin: 12px 0 20px; }}
th, td {{ border: 1px solid #d0d7de; padding: 8px 10px; text-align: left; }}
th {{ background: #f6f8fa; }}
tfoot td {{ font-weight: bold; background: #f6f8fa; }}
.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
.pos {{ color: #0a6c3a; font-weight: 600; }}
.neg {{ color: #b42318; font-weight: 600; }}
.zero {{ color: #333; }}
.card {{ border: 1px solid #d0d7de; border-radius: 6px; padding: 14px 16px; margin-bottom: 16px; }}
.card h2 {{ margin: 0 0 10px; font-size: 1.05rem; }}
.note {{ color: #444; margin-bottom: 4px; }}
</style>
</head>
<body>
<h1>Rider COD Cash Reconciliation</h1>
<p class="sub">Difference = Total Collected &minus; Total Expected (negative = short, positive = excess). Prepaid shipment SF3100 (expected 0) is excluded from mismatches.</p>
<table>
<thead>
<tr>
<th>Rider</th>
<th class="num">Total Expected</th>
<th class="num">Total Collected</th>
<th class="num">Cash</th>
<th class="num">UPI</th>
<th class="num">Difference</th>
<th class="num">Mismatches</th>
<th>Status</th>
</tr>
</thead>
<tbody>
{''.join(summary_rows)}
</tbody>
<tfoot>
<tr>
<td>Total</td>
<td class="num">{fmt_num(total_exp)}</td>
<td class="num">{fmt_num(total_col)}</td>
<td class="num">{fmt_num(total_cash)}</td>
<td class="num">{fmt_num(total_upi)}</td>
<td class="num">{fmt_diff(total_diff)}</td>
<td class="num">{sum(len(r['mismatches']) for r in report)}</td>
<td></td>
</tr>
</tfoot>
</table>
{''.join(detail_sections)}
</body>
</html>"""


class ReconciliationHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        report = build_report()
        if self.path == "/api/report":
            payload = json.dumps(report, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        body = render_html(report).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


def main():
    host = "127.0.0.1"
    port = 8000
    server = HTTPServer((host, port), ReconciliationHandler)
    print(f"Serving Rider COD Reconciliation at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
