> **INVALID: lookahead bug.** These results used whole-day spread/depth/trade-count normalizers (future information). With causal features the edge disappears. See README, "Retraction".

# Holdout test plan: quote model (frozen before touching 2026-09-01 .. 2026-12-04)

- Model: `results/models/quotes_model_h300.txt` (LightGBM, trained on the 45 explore
  days only; features as in `mdata/studies/quotes.py` FEATS). No retraining.
- Universe: the same 17 tickers; every holdout trading day except half-days and each
  ticker's earnings window (-1/0/+1).
- Signals: 10-second grid; enter when |prediction| >= k spreads, k in {1.0, 1.5}, entries
  09:35-11:59:50 only; market order with 1 s delay (NBBO 1 s after the signal);
  exit at the NBBO 300 s after entry; one position per ticker at a time.
- Costs: crossing the NBBO both ways + 0.3c/share per side.
- Pass (each k): mean net per trade > 0 AND t-stat of daily summed P&L >= 2.
- Reported: trades, net/trade, daily t, % positive days, per-ticker and per-hour
  breakdown. Run once; results reported whatever they are.
