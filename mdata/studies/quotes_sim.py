"""Non-overlapping simulation of the quote model (one position per ticker, 5-min hold).
Usage: PYTHONPATH=. python mdata/studies/quotes_sim.py"""
import polars as pl, lightgbm as lgb, numpy as np, glob, os, math
from mdata.studies import quotes as Q, common
from mdata import config as C
lo,hi=common.PERIODS['explore']
df=pl.concat([pl.read_parquet(p) for p in glob.glob(str(Q.QDIR/'*.parquet')) if os.path.getsize(p)>400],how='diagonal_relaxed')
df=df.filter(pl.col('date')>hi, pl.all_horizontal(pl.col(c).is_finite() for c in ["imb","spread_bp","dmid_300"]))
px=pl.read_parquet(C.DAILY_PATH,columns=['ticker','date','open']).rename({'open':'px'})
df=df.join(px,on=['ticker','date'],how='left').with_columns(fee_bp=2*0.003/pl.col('px')*1e4)
m=lgb.Booster(model_file=str(C.CLEAN_DIR/'quotes_model_h300.txt'))
df=df.with_columns(p=pl.Series(m.predict(df.select(Q.FEATS).to_numpy()))).sort('ticker','date','tl')
pnl=np.where(df['p'].to_numpy()>0, df['long_300_d1'].to_numpy(), df['short_300_d1'].to_numpy()) - df['fee_bp'].to_numpy()
P=df['p'].to_numpy(); T=df['tl'].to_numpy(); key=(df['ticker']+df['date'].cast(pl.Utf8)).to_numpy()
hour=df['tl'].dt.hour().to_numpy()
for k in (0.75,1.0,1.5):
  for cutoff in (16,12):
    trades=[]; i=0; n=len(P)
    while i<n:
        if abs(P[i])>=k and hour[i]<cutoff and np.isfinite(pnl[i]):
            trades.append((key[i],pnl[i])); j=i+1
            while j<n and key[j]==key[i] and (T[j]-T[i])<np.timedelta64(300,'s'): j+=1
            i=j
        else: i+=1
    t=pl.DataFrame(trades,schema=['k','pnl'],orient='row').with_columns(date=pl.col('k').str.slice(-10))
    d=t.group_by('date').agg(pl.col('pnl').sum().alias('s'),pl.len().alias('n'))
    print(f"k={k} {'all day' if cutoff==16 else 'before 12:00'}: trades {t.height} ({t.height/d.height/17:.1f}/ticker/day), net/trade {t['pnl'].mean():.2f} bp, "
          f"daily sum t={d['s'].mean()/d['s'].std()*math.sqrt(d.height):.2f}, positive days {(d['s']>0).mean():.0%}")
