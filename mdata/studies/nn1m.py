"""Next-minute direction classifier (results/nn1m_plan.md).

python -m mdata.studies.nn1m                 train on explore, score validate
I_UNDERSTAND_HOLDOUT=1 python -m mdata.studies.nn1m --holdout   score frozen models on holdout
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import date

import lightgbm as lgb
import numpy as np
import polars as pl
import torch
from sklearn.metrics import roc_auc_score

from .. import config as C
from . import common

SRC = C.DATA_DIR / "nn1m"
MOD = common.RESULTS_DIR / "models"
MOD.mkdir(exist_ok=True)
ES_START = date(2026, 1, 1)
NONFEAT = {"date", "ticker", "m", "y_cc", "y_oc", "ret_cc", "ret_oc", "ret_gap", "adv"}
LABELS = ("y_cc", "y_oc")
torch.set_num_threads(4)


def load(lo, hi) -> pl.DataFrame:
    fs = [f for f in sorted(SRC.glob("*.parquet")) if lo <= date.fromisoformat(f.stem) <= hi]
    return pl.concat([pl.read_parquet(f) for f in fs], how="vertical_relaxed")


class Prep:
    def fit(self, df, feats):
        self.feats = feats
        x = df.select(feats)
        self.lo = x.quantile(0.001).row(0)
        self.hi = x.quantile(0.999).row(0)
        xc = self._clip(x)
        self.mu = np.nanmean(xc, 0)
        self.sd = np.nanstd(xc, 0) + 1e-9
        return self

    def _clip(self, x):
        a = x.to_numpy().astype(np.float32)
        return np.clip(a, np.array(self.lo, np.float32), np.array(self.hi, np.float32))

    def __call__(self, df):
        a = (self._clip(df.select(self.feats)) - self.mu) / self.sd
        return np.nan_to_num(a, nan=0.0).astype(np.float32)


def mlp(n_in, hidden=(256, 128, 64), p=0.1):
    layers, k = [], n_in
    for h in hidden:
        layers += [torch.nn.Linear(k, h), torch.nn.SiLU(), torch.nn.Dropout(p)]
        k = h
    return torch.nn.Sequential(*layers, torch.nn.Linear(k, 1))


def predict(net, X, bs=65536):
    net.eval()
    with torch.no_grad():
        return np.concatenate([torch.sigmoid(net(torch.from_numpy(X[i:i + bs]))).numpy().ravel() for i in range(0, len(X), bs)])


def fit_torch(net, Xtr, ytr, Xes, yes, epochs=20, lr=1e-3, patience=3, wd=1e-5):
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=wd)
    lossf = torch.nn.BCEWithLogitsLoss()
    Xt, yt = torch.from_numpy(Xtr), torch.from_numpy(ytr.astype(np.float32))
    best, best_state, bad = -1, None, 0
    for ep in range(epochs):
        net.train()
        perm = torch.randperm(len(Xt))
        for i in range(0, len(Xt), 8192):
            idx = perm[i:i + 8192]
            opt.zero_grad()
            lossf(net(Xt[idx]).squeeze(1), yt[idx]).backward()
            opt.step()
        auc = roc_auc_score(yes, predict(net, Xes))
        print(f"  epoch {ep} es_auc {auc:.4f}", flush=True)
        if auc > best + 1e-4:
            best, best_state, bad = auc, {k: v.clone() for k, v in net.state_dict().items()}, 0
        else:
            bad += 1
            if bad >= patience:
                break
    net.load_state_dict(best_state)
    return net, best


def score(df: pl.DataFrame, p: np.ndarray, label: str) -> dict:
    d = df.select("date", "ticker", "adv", label, "ret_oc", "ret_cc").with_columns(p=pl.Series(p))
    d = d.with_columns(hit=((pl.col("p") > 0.5).cast(pl.Int8) == pl.col(label)).cast(pl.Float64))
    dl = d.group_by("date").agg(pl.col("hit").mean() - 0.5)
    out = {"n": d.height, "auc": round(roc_auc_score(d[label], d["p"]), 4), "acc": round(d["hit"].mean(), 4),
           "t_daily": round(dl["hit"].mean() / dl["hit"].std() * math.sqrt(dl.height), 1)}
    # economics: follow the sign on the top 10% most confident; return of the next bar measured open->close (tradable part)
    conf = (d["p"] - 0.5).abs()
    top = d.filter(conf >= conf.quantile(0.9)).with_columns(
        g=pl.when(pl.col("p") > 0.5).then(1).otherwise(-1) * pl.col("ret_oc"),
        gcc=pl.when(pl.col("p") > 0.5).then(1).otherwise(-1) * pl.col("ret_cc"))
    td = top.group_by("date").agg(pl.col("g").mean())
    out.update({"top10_oc_bp": round(top["g"].mean() * 1e4, 2), "top10_oc_t": round(td["g"].mean() / td["g"].std() * math.sqrt(td.height), 1),
                "top10_cc_bp": round(top["gcc"].mean() * 1e4, 2)})
    terc = top.with_columns(tq=pl.col("adv").qcut(3, labels=["lowADV", "midADV", "highADV"])).group_by("tq").agg(
        (pl.col("g").mean() * 1e4).round(2)).sort("tq")
    out.update({f"top10_oc_bp_{r[0]}": r[1] for r in terc.iter_rows()})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--holdout", action="store_true")
    a = ap.parse_args()
    lo, _ = common.PERIODS["explore"]
    if a.holdout:
        common.confirm_holdout()
        return holdout()
    ex = load(lo, common.PERIODS["explore"][1])
    feats = [c for c in ex.columns if c not in NONFEAT]
    va = load(*common.PERIODS["validate"])
    print("rows explore", ex.height, "validate", va.height, "features", len(feats), flush=True)
    rows, res = [], {}
    for label in LABELS:
        e = ex.filter(pl.col(label).is_not_null())
        tr, es = e.filter(pl.col("date") < ES_START), e.filter(pl.col("date") >= ES_START)
        v = va.filter(pl.col(label).is_not_null())
        prep = Prep().fit(tr.sample(min(2_000_000, tr.height), seed=1), feats)
        Xtr, Xes, Xv = prep(tr), prep(es), prep(v)
        ytr, yes, yv = tr[label].to_numpy(), es[label].to_numpy(), v[label].to_numpy()
        print(label, "train", len(ytr), "es", len(yes), "validate", len(yv), flush=True)
        models = {}
        torch.manual_seed(0)
        print(" logistic", flush=True)
        models["logistic"], _ = fit_torch(torch.nn.Linear(len(feats), 1), Xtr, ytr, Xes, yes, epochs=6, lr=3e-3, patience=2)
        print(" mlp", flush=True)
        models["mlp"], _ = fit_torch(mlp(len(feats)), Xtr, ytr, Xes, yes)
        print(" lightgbm", flush=True)
        gbm = lgb.train({"objective": "binary", "learning_rate": 0.05, "num_leaves": 63, "min_data_in_leaf": 2000,
                         "feature_fraction": 0.8, "bagging_fraction": 0.5, "bagging_freq": 1, "verbose": -1, "num_threads": 4},
                        lgb.Dataset(Xtr, ytr, feature_name=feats), 1000, valid_sets=[lgb.Dataset(Xes, yes)],
                        callbacks=[lgb.early_stopping(30, verbose=False)])
        preds = {"logistic": predict(models["logistic"], Xv), "mlp": predict(models["mlp"], Xv), "lightgbm": gbm.predict(Xv)}
        for name, p in preds.items():
            r = {"label": label, "model": name, **score(v, p, label)}
            print(r, flush=True)
            rows.append(r)
        # freeze
        torch.save({"state": models["mlp"].state_dict(), "feats": feats, "prep": prep.__dict__}, MOD / f"nn1m_mlp_{label}.pt")
        gbm.save_model(str(MOD / f"nn1m_lgb_{label}.txt"))
        # per ticker (MLP)
        pt = v.select("ticker", "date", label).with_columns(
            hit=((pl.Series(preds["mlp"]) > 0.5).cast(pl.Int8) == pl.col(label)).cast(pl.Float64))
        tk = pt.group_by("ticker").agg(pl.len().alias("n"), pl.col("hit").mean().alias("acc")).filter(pl.col("n") >= 2000)
        z = (tk["acc"] - 0.5) / (0.5 / tk["n"].sqrt())
        pv = (1 - pl.Series(np.tanh(0.851 * z.to_numpy()) * 0.5 + 0.5))  # one-sided p
        tk = tk.with_columns(z=z, p=pv).sort("p").with_row_index("rk").with_columns(
            q=(pl.col("p") * pl.len() / (pl.col("rk") + 1)).reverse().cum_min().reverse())
        tk.drop("rk").write_parquet(common.RESULTS_DIR / f"nn1m_tickers_{label}.parquet")
        res[f"tickers_{label}"] = {"tested": tk.height, "fdr_sig": int((tk["q"] < 0.05).sum()),
                                   "acc_quantiles": [round(x, 4) for x in tk["acc"].quantile([0.1, 0.5, 0.9]) if False] or
                                   [round(tk["acc"].quantile(q), 4) for q in (0.1, 0.5, 0.9)],
                                   "top": tk.head(25).select("ticker", "n", pl.col("acc").round(4), pl.col("z").round(1)).rows()}
        # permutation importance (MLP) on a 1M subsample
        rng = np.random.default_rng(0)
        sub = rng.choice(len(yv), min(1_000_000, len(yv)), replace=False)
        Xs, ys = Xv[sub], yv[sub]
        base = roc_auc_score(ys, predict(models["mlp"], Xs))
        imp = {}
        for j, f in enumerate(feats):
            Xp = Xs.copy()
            Xp[:, j] = rng.permutation(Xp[:, j])
            imp[f] = round((base - roc_auc_score(ys, predict(models["mlp"], Xp))) * 1e4, 1)
        res[f"perm_importance_auc_bp_{label}"] = dict(sorted(imp.items(), key=lambda kv: -kv[1])[:15])
        g = dict(zip(feats, gbm.feature_importance("gain")))
        tot = sum(g.values())
        res[f"lgb_gain_share_{label}"] = {k: round(v / tot, 3) for k, v in sorted(g.items(), key=lambda kv: -kv[1])[:15]}
    tab = pl.DataFrame(rows)
    pl.Config.set_tbl_cols(30)
    pl.Config.set_tbl_width_chars(300)
    print(tab)
    print(json.dumps(res, indent=1, default=str))
    (common.RESULTS_DIR / "nn1m_validate.md").write_text(
        "# Next-minute classifier: validate\n\n" + common.to_markdown(tab) + "\n\n```json\n" + json.dumps(res, indent=1, default=str) + "\n```\n")
    common.log_variant("nn1m", {"period": "validate"})


def holdout() -> None:
    ho = load(*common.PERIODS["holdout"])
    rows = []
    for label in LABELS:
        v = ho.filter(pl.col(label).is_not_null())
        ck = torch.load(MOD / f"nn1m_mlp_{label}.pt", weights_only=False)
        prep = Prep()
        prep.__dict__.update(ck["prep"])
        net = mlp(len(ck["feats"]))
        net.load_state_dict(ck["state"])
        X = prep(v)
        gbm = lgb.Booster(model_file=str(MOD / f"nn1m_lgb_{label}.txt"))
        for name, p in (("mlp", predict(net, X)), ("lightgbm", gbm.predict(X))):
            r = {"label": label, "model": name, **score(v, p, label)}
            print(r, flush=True)
            rows.append(r)
    tab = pl.DataFrame(rows)
    (common.RESULTS_DIR / "nn1m_holdout.md").write_text("# Next-minute classifier: holdout (run once)\n\n" + common.to_markdown(tab))
    common.log_variant("nn1m", {"period": "holdout"})


if __name__ == "__main__":
    main()
