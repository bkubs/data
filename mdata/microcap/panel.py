"""Build a point-in-time, survivorship-free daily panel of U.S. common stocks.

Output: data/microcap/panel.parquet, one row per issue-day:
  key        issue id that survives ticker changes (SEC CIK; ticker if no CIK)
  ticker     symbol on that day
  exchange   primary exchange of the matched reference row (XNAS/XASE/XNYS)
  open/high/low/close/volume/vwap   UNADJUSTED
  share_mult shares held per share held the previous day (1.0 except split days;
             0.1 for a 1-for-10 reverse split). Product over a holding period
             converts an unadjusted price path into position value.
  split_ok   for split days: did the price move confirm the recorded ratio
  jump_flag  overnight move > 3x or < 1/3 with no split record within +-3 days
             (possible unrecorded split or bad print)
  last_day   True on the issue's final trading day in the data
"""
from __future__ import annotations

import polars as pl

from ..config import DATA_DIR

MC = DATA_DIR / "microcap"
MAX_GAP = 30  # calendar days without a print that ends a series
BAD_NAME = r"(?i)\b(warrant|wts?|units?|rights?|preferred|pfd|depositary sh.*pref|notes?|debentures?|etf|fund|trust|etn|acquisition corp|spac)\b"


def load_ref() -> pl.DataFrame:
    t = pl.read_parquet(MC / "tickers.parquet")
    t = t.with_columns(
        pl.col("delisted_utc").str.slice(0, 10).str.to_date().alias("delisted"),
    )
    keep = (
        (pl.col("type") == "CS")
        | (pl.col("type").is_null() & ~pl.col("name").fill_null("").str.contains(BAD_NAME))
    ) & pl.col("primary_exchange").is_in(["XNAS", "XASE", "XNYS"])
    t = t.filter(keep).filter(~pl.col("ticker").str.contains(r"[.\-a-z]"))
    # forward asof key: first reference row whose delisting date >= trade date
    return t.select("ticker", "name", "primary_exchange", "cik", "type",
                    pl.col("delisted").fill_null(pl.date(2100, 1, 1)).alias("ref_end"))


def relocate_splits(bars: pl.DataFrame) -> pl.DataFrame:
    """Move a split whose recorded date shows no matching price move to the day
    within +-3 sessions where the move did happen; drop it if there is none
    (cancelled split or bad record). Returns bars with split_ok recomputed."""
    g = (pl.col("open") / pl.col("prev_close")).log()
    bars = bars.with_row_index("rid").with_columns(g.alias("lg"))
    bad = bars.filter(pl.col("split_day") & ~pl.col("split_ok").fill_null(False))
    moves = []
    for k in range(-3, 4):
        if k == 0:
            continue
        cand = bars.select(pl.col("rid") - k, "key", pl.col("lg").alias("lg2"),
                           pl.col("rid").alias("to_rid"))
        m = bad.join(cand, on=["rid", "key"]).filter(
            (pl.col("lg2") + pl.col("share_mult").log()).abs() < 0.3
        ).select("rid", "to_rid", "share_mult", pl.lit(abs(k)).alias("dist"))
        moves.append(m)
    mv = pl.concat(moves).sort("dist").unique("rid", keep="first")
    mv = mv.unique("to_rid", keep="first")
    sm = bars["share_mult"].to_numpy().copy()
    sd = bars["split_day"].to_numpy().copy()
    bad_rids = bad["rid"].to_numpy()
    sm[bad_rids] = 1.0
    sd[bad_rids] = False
    sm[mv["to_rid"].to_numpy()] = mv["share_mult"].to_numpy()
    sd[mv["to_rid"].to_numpy()] = True
    print(f"splits unconfirmed {len(bad_rids)}, relocated {mv.height}, dropped {len(bad_rids)-mv.height}")
    bars = bars.with_columns(pl.Series("share_mult", sm), pl.Series("split_day", sd))
    return bars.with_columns(
        pl.when(pl.col("split_day"))
        .then((pl.col("lg") + pl.col("share_mult").log()).abs() < 0.3).alias("split_ok")
    ).drop("rid", "lg")


def build() -> None:
    bars = pl.scan_parquet(MC / "grouped" / "*.parquet").select(
        "ticker", "date", "open", "high", "low", "close", "volume", "vwap"
    ).filter((pl.col("close") > 0) & (pl.col("volume") > 0)).collect()
    ref = load_ref()
    bars = bars.sort("date").join_asof(
        ref.sort("ref_end"), left_on="date", right_on="ref_end", by="ticker",
        strategy="forward",
    ).filter(pl.col("ref_end").is_not_null())
    # Rows whose ref was delisted far earlier than this bar were already excluded
    # by the forward asof; drop rows where the matched ref row is a different
    # (later) issue that reused the symbol is handled by ref_end ordering.
    bars = bars.with_columns(
        pl.col("cik").fill_null(pl.lit("T:") + pl.col("ticker")).alias("key0")
    )
    n_per = bars.group_by("key0", "date").agg(pl.len().alias("n"))
    bars = bars.join(n_per, on=["key0", "date"]).with_columns(
        pl.when(pl.col("n") > 1).then(pl.col("key0") + "|" + pl.col("ticker"))
        .otherwise(pl.col("key0")).alias("key")
    ).drop("n", "key0")

    # splits -> share multiplier on execution date
    sp = pl.read_parquet(MC / "splits.parquet").with_columns(
        (pl.col("split_to") / pl.col("split_from")).alias("r")
    ).filter(pl.col("r").is_finite() & (pl.col("r") > 0))
    sp = sp.group_by("ticker", "execution_date").agg(pl.col("r").first())
    bars = bars.join(sp, left_on=["ticker", "date"], right_on=["ticker", "execution_date"],
                     how="left").sort("key", "date")
    # Break a series where it stops trading for > MAX_GAP calendar days: that is a
    # delisting (or a recycled symbol / reference mismatch), never a held position.
    bars = bars.with_columns(
        ((pl.col("date") - pl.col("date").shift(1).over("key")).dt.total_days()
         .fill_null(0) > MAX_GAP).cast(pl.Int32).cum_sum().over("key").alias("seg")
    ).with_columns((pl.col("key") + "#" + pl.col("seg").cast(pl.Utf8)).alias("key")
                   ).drop("seg").sort("key", "date")
    bars = bars.with_columns(
        pl.col("close").shift(1).over("key").alias("prev_close"),
        pl.col("ticker").shift(1).over("key").alias("prev_ticker"),
        pl.col("date").shift(1).over("key").alias("prev_date"),
        pl.col("r").fill_null(1.0).alias("share_mult"),
        pl.col("r").is_not_null().alias("split_day"),
    )
    g = (pl.col("open") / pl.col("prev_close")).log()
    bars = bars.with_columns(
        # recorded split confirmed if the overnight move ~ 1/r (within ~35%)
        pl.when(pl.col("split_day"))
        .then((g + pl.col("share_mult").log()).abs() < 0.3).alias("split_ok"),
        (g.abs() > 1.0986).alias("big_gap"),
    )
    bars = relocate_splits(bars)
    # big gap with no split record within +-3 rows of the same issue
    near = pl.col("split_day").cast(pl.Int8)
    win = sum(near.shift(k).over("key").fill_null(0) for k in range(-3, 4))
    bars = bars.with_columns(
        (pl.col("big_gap") & (win == 0)).alias("jump_flag"),
        (pl.col("date").shift(-1).over("key").is_null()).alias("last_day"),
        # unexplained up-gap that looks like an unrecorded reverse split or a
        # post-bankruptcy relisting: >= 20x, or >= 4.5x within 4% of an integer
        (pl.col("big_gap") & (win == 0) & (
            (pl.col("open") / pl.col("prev_close") >= 20)
            | ((pl.col("open") / pl.col("prev_close") >= 4.5)
               & ((pl.col("open") / pl.col("prev_close")
                   / (pl.col("open") / pl.col("prev_close")).round() - 1).abs() < 0.04))
        )).alias("data_break"),
    ).drop("r", "big_gap", "ref_end")
    bars.write_parquet(MC / "panel.parquet")
    s = bars.filter(pl.col("split_day"))
    print("rows", bars.height, "issues", bars["key"].n_unique(),
          "split days", s.height, "split_ok", s["split_ok"].mean(),
          "jump_flag days", bars["jump_flag"].sum(), "data_break", bars["data_break"].sum())


if __name__ == "__main__":
    build()
