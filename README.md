<p align="center"><img src="assets/banner.svg" alt="Exchange Settler banner" width="100%"></p>

<h1 align="center">Exchange Settler</h1>
<p align="center"><strong>Decide every size/colour exchange by one fair rule — and settle every taka.</strong></p>

<p align="center">
<img src="https://img.shields.io/badge/license-MIT-c9a227" alt="License MIT">
<img src="https://img.shields.io/github/actions/workflow/status/abusamet/exchange-settler/ci.yml?label=CI" alt="CI">
<img src="https://img.shields.io/badge/version-0.1.0-123a6d" alt="Version 0.1.0">
<img src="https://img.shields.io/badge/python-3.9%2B-123a6d" alt="Python 3.9+">
<img src="https://img.shields.io/badge/PRs-welcome-c9a227" alt="PRs Welcome">
</p>

## Why This Exists

For Bangladesh clothing and shoe pages, the exchange is where trust and margin
collide: wrong size is the most common reason a parcel comes back, buyers
expect a size exchange, and the argument is always the same — how many days,
what condition, and who pays the courier. When the answer changes per
customer, the page gets refused parcels and angry comments. Exchange Settler
applies one written policy to every request and computes the exact money:
courier payer, price difference, refund, and what is still under-collected.

## Key Features

- **Eligibility verdicts** — `APPROVED`, `APPROVED_SELLER_PAYS`,
  `WAITLIST_OUT_OF_STOCK`, `NEEDS_INFO`, `REJECTED`, each with machine-readable flags
- **Fair courier rule** — seller fault (wrong/damaged/defective/not as
  described) means the shop pays; size/colour/change-of-mind means the customer pays
- **Exact settlement** — price difference, cheaper-replacement refund netted
  against courier owed, under/over-collection detection
- **Policy guards** — exchange window (default 7 days), worn/washed/tag-missing
  condition rules, one-exchange-per-order limit, replacement stock check
- **Size-chart insight** — top variant swaps (e.g. `M->L`) expose a wrong size chart
- **Bilingual drafts** — ready-to-send English and Bangla customer messages
- **Privacy** — phone numbers masked in every output; fully offline, stdlib only

## Architecture

<p align="center"><img src="assets/architecture.svg" alt="Architecture flow" width="100%"></p>

CSV in → policy engine (window, condition, stock, repeat limit) → settlement
(courier payer, price difference, refund netting) → verdict with EN/BN draft,
as text, JSON, or CSV, with a `--strict` exit code for automation.

## Quick Start

```bash
git clone https://github.com/abusamet/exchange-settler.git
cd exchange-settler
python -m exchange_settler examples/exchanges.csv
```

Output (abridged):

```text
Exchange Settler — 6 exchanges, approval 50.0%
EX-1 [APPROVED] size payable=Tk 100 refund=Tk 0 courier=customer settled
EX-2 [APPROVED_SELLER_PAYS] wrong_color_sent payable=Tk 0 refund=Tk 0 courier=seller settled
EX-3 [REJECTED] size payable=Tk 0 refund=Tk 0 courier=customer not_applicable flags=out_of_window
EX-4 [WAITLIST_OUT_OF_STOCK] color payable=Tk 130 refund=Tk 0 courier=customer not_applicable flags=replacement_out_of_stock
```

Options: `--window-days N`, `--allow-tag-missing`,
`--seller-pays-all-courier`, `--json`, `--csv results.csv`, `--strict`
(exit 2 when any exchange is rejected or under-collected). Input columns are
documented by `examples/exchanges.csv`; sample data is fictional.

## Agentic Prompts & Automation

- `prompts/system_agent.md` — system prompt for an exchange-desk AI agent that
  never promises before checking and never changes an amount
- `prompts/automation_workflow.md` — nightly audit workflow, including the
  weekly variant-swap review that fixes size charts at the source

## Roadmap

- Per-category windows (shoes vs clothing vs electronics)
- Courier exchange-parcel tracking import
- Exchange-rate-by-SKU report joined with the size chart

## Limitations

Exchange Settler applies the policy you configure; it is not legal advice and
does not know your courier's current exchange terms — confirm them in your
merchant panel. It does not message customers or move money.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Run `python -m pytest tests/ -q`.

## License

MIT — Copyright (c) 2026 Abu Samet Ibna Haque. See [LICENSE](LICENSE).
