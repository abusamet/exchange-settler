# SPDX-License-Identifier: MIT
"""CLI: python -m exchange_settler exchanges.csv [--json] [--csv out.csv] [--strict]"""
from __future__ import annotations
import argparse, json, sys
from .core import Policy, read_csv, settle_all, summarize, results_csv

def main(argv=None):
    p = argparse.ArgumentParser(prog="exchange-settler",
        description="Audit size/colour exchanges: eligibility, who pays courier, exact settlement.")
    p.add_argument("csv_file", help="exchanges CSV (see examples/exchanges.csv)")
    p.add_argument("--window-days", type=int, default=7)
    p.add_argument("--allow-tag-missing", action="store_true")
    p.add_argument("--seller-pays-all-courier", action="store_true")
    p.add_argument("--json", action="store_true", help="print JSON instead of text")
    p.add_argument("--csv", metavar="PATH", help="also write results CSV to PATH")
    p.add_argument("--strict", action="store_true",
                   help="exit 2 if any exchange is rejected or under-collected")
    a = p.parse_args(argv)
    with open(a.csv_file, encoding="utf-8-sig") as fh:
        exchanges = read_csv(fh.read())
    policy = Policy(window_days=a.window_days, allow_tag_missing=a.allow_tag_missing,
                    customer_pays_courier_for_choice=not a.seller_pays_all_courier)
    results = settle_all(exchanges, policy)
    summary = summarize(exchanges, results)
    if a.csv:
        with open(a.csv, "w", encoding="utf-8", newline="") as fh:
            fh.write(results_csv(results))
    if a.json:
        print(json.dumps({"summary": summary,
                          "results": [r.to_dict() for r in results]},
                         ensure_ascii=False, indent=2))
    else:
        print(f"Exchange Settler — {summary['total']} exchanges, "
              f"approval {summary['approval_rate_pct']}%")
        for r in results:
            print(f"{r.exchange_id} [{r.verdict}] {r.reason} "
                  f"payable=Tk {r.customer_payable:.0f} refund=Tk {r.refund_due:.0f} "
                  f"courier={r.courier_payer} {r.settlement}"
                  + (f" flags={','.join(r.flags)}" if r.flags else ""))
            print(f"  EN: {r.draft_en}")
            print(f"  BN: {r.draft_bn}")
        print(f"Totals: payable Tk {summary['customer_payable_total']:.0f}, "
              f"refund due Tk {summary['refund_due_total']:.0f}, "
              f"seller courier Tk {summary['seller_courier_cost']:.0f}, "
              f"under-collected {summary['under_collected']}")
        if summary["top_variant_swaps"]:
            print("Top variant swaps: " + ", ".join(
                f"{k} x{v}" for k, v in summary["top_variant_swaps"]))
    bad = any(r.verdict == "REJECTED" or r.settlement == "under_collected" for r in results)
    return 2 if (a.strict and bad) else 0

if __name__ == "__main__":
    sys.exit(main())
