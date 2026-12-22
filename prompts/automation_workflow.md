# Automation Workflow — Nightly Exchange Audit

1. Export today's exchange requests to `exchanges.csv` (columns in
   `examples/exchanges.csv`). Keep the file local; it contains phone numbers.
2. Run: `python -m exchange_settler exchanges.csv --csv results.csv --strict`
3. Exit code 2 means at least one rejection or under-collection needs a human.
4. Send each customer the matching EN/BN draft after a human glance.
5. Weekly: read the top variant swaps (e.g. `M->L x12`). A repeated swap
   direction means the size chart is wrong — fix the chart, not the customer.
6. Track seller courier cost weekly; a rising share means packing errors,
   not customer behaviour.
