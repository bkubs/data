"""Per-ticker results of the frozen quote model (k=1.5, before noon) on validate and holdout.
Usage: PYTHONPATH=. python mdata/studies/quotes_rank.py"""
import polars as pl, lightgbm as lgb, glob, os, math
from mdata.studies import quotes as Q, common
from mdata.studies.quotes_holdout import MODEL, simulate
from mdata import config as C
files=[p for p in glob.glob(str(Q.QDIR/'*.parquet')) if os.path.getsize(p)>400]
lo_v,_=common.PERIODS['validate']
df=pl.concat([pl.read_parquet(p) for p in files],how='diagonal_relaxed').filter(pl.col('date')>=lo_v, pl.all_horizontal(pl.col(c).is_finite() for c in ['imb','spread_bp']))
px=pl.read_parquet(C.DAILY_PATH,columns=['ticker','date','open']).rename({'open':'px'})
df=df.join(px,on=['ticker','date'],how='left').with_columns(fee_bp=2*0.003/pl.col('px')*1e4)
df=df.with_columns(p=pl.Series(lgb.Booster(model_file=str(MODEL)).predict(df.select(Q.FEATS).to_numpy())))
dep=pl.read_parquet  # placeholder
depth={'OKLO':3056,'IONQ':3719,'CRWV':6787,'QBTS':11396,'INTC':12530,'MPWR':12690,'APP':13172,'AAPL':13835,'GOOGL':13846,'AVGO':14045,'TSLA':14726,'NFLX':15506,'MSFT':20932,'AMZN':24772,'META':27205,'GEV':36866,'LLY':45751}
hi_v=common.PERIODS['validate'][1]
rows=[]
for per,(a,b) in {'val':common.PERIODS['validate'],'hold':common.PERIODS['holdout']}.items():
    t=simulate(df.filter(pl.col('date').is_between(a,b)),1.5)
    ndays=df.filter(pl.col('date').is_between(a,b)).group_by('ticker').agg(pl.col('date').n_unique().alias('days'))
    for tk,g in t.group_by('ticker'):
        tk=tk[0]; dd=g.group_by('date').agg(pl.col('pnl').sum()); nd=ndays.filter(pl.col('ticker')==tk)['days'][0]
        # pad no-trade days with 0
        s=dd['pnl'].to_list()+[0.0]*(nd-dd.height)
        m=sum(s)/len(s); sd=(sum((x-m)**2 for x in s)/(len(s)-1))**.5
        rows.append({'ticker':tk,'per':per,'trades_day':round(g.height/nd,1),'net_bp':round(g['pnl'].mean(),2),'t':round(m/sd*math.sqrt(len(s)),2) if sd>0 else None,
                     'usd_day_10k':round(min(10000,depth[tk])*m/1e4)})
r=pl.DataFrame(rows)
w=r.filter(pl.col('per')=='val').drop('per').join(r.filter(pl.col('per')=='hold').drop('per'),on='ticker',suffix='_hold')
w=w.join(df.group_by('ticker').agg(pl.col('px').median().round(0).alias('price'),pl.col('spread_bp').median().round(1).alias('quoted_bp'),pl.col('eff_spread_bp').median().round(1).alias('eff_bp')),on='ticker')
w=w.with_columns(depth_usd=pl.col('ticker').replace_strict(depth)).sort('usd_day_10k_hold',descending=True)
pl.Config.set_tbl_rows(20); pl.Config.set_tbl_width_chars(220); pl.Config.set_tbl_cols(20)
print(w)
