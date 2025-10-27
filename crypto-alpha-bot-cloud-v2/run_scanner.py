
import os, yaml, pandas as pd, ccxt
from dotenv import load_dotenv
from tools.scoring import compute_features, composite_score
from tools.ext_signals import headlines_bump, reddit_bump
load_dotenv(); CFG = yaml.safe_load(open('config.yaml'))
OUT = CFG['scanner'].get('out_watchlist','out/watchlist.csv'); TF = CFG['scanner'].get('timeframe','5m'); LIMIT = int(CFG['scanner'].get('limit',300))
EXS = CFG['scanner'].get('exchanges',['coinbase','kraken']); USE_EXT = bool(CFG['scanner'].get('use_external_signals',True)); EXT_SRC = CFG['scanner'].get('external_sources',{'news':True,'reddit':True})
os.makedirs('out', exist_ok=True)
SYMS = {'coinbase':['BTC/USD','ETH/USD','SOL/USD','DOGE/USD','PEPE/USD'], 'kraken':['XBT/USD','ETH/USD','SOL/USD','DOGE/USD','PEPE/USDT']}
NEWSAPI_KEY = os.getenv('NEWSAPI_KEY',''); UA = os.getenv('REDDIT_USER_AGENT','crypto-alpha-bot/0.1'); NAMES={'BTC':'Bitcoin','ETH':'Ethereum','SOL':'Solana','DOGE':'Dogecoin','PEPE':'Pepe coin'}
def asset(sym): return (sym.split('/')[0].replace('XBT','BTC')).upper()
def fetch_df(ex, sym):
    try:
        data = ex.fetch_ohlcv(sym, timeframe=TF, limit=LIMIT)
        if not data: return None
        df = pd.DataFrame(data, columns=['ts','open','high','low','close','volume'])
        df['timestamp'] = pd.to_datetime(df['ts'], unit='ms')
        return df.set_index('timestamp')[['open','high','low','close','volume']].astype(float)
    except Exception: return None
rows, notes = [], []
for ex_id in EXS:
    try:
        ex = getattr(ccxt, ex_id)({'enableRateLimit': True, 'timeout': 8000}); ex.load_markets()
    except Exception as e: notes.append(f'[{ex_id}] load_markets failed: {e}'); continue
    for sym in SYMS.get(ex_id, []):
        if sym not in ex.markets: continue
        df5 = fetch_df(ex, sym)
        if df5 is None or df5.empty: notes.append(f'[{ex_id}] no candles for {sym}'); continue
        feats = compute_features(df5)
        vol_q = 0.0
        try:
            t = ex.fetch_ticker(sym)
            if t:
                vol_q = float(t.get('quoteVolume') or 0.0)
                if not vol_q:
                    last = float(t.get('last') or t.get('close') or 0.0); base_vol = float(t.get('baseVolume') or 0.0)
                    vol_q = base_vol * last
        except Exception: pass
        ext_total = 0.0; base = asset(sym)
        if USE_EXT:
            if EXT_SRC.get('news',True): ext_total += min(5.0, headlines_bump(NAMES.get(base, base), newsapi_key=NEWSAPI_KEY))
            if EXT_SRC.get('reddit',True): sub = {'BTC':'Bitcoin','ETH':'ethereum','SOL':'solana','DOGE':'dogecoin','PEPE':'CryptoCurrency'}.get(base, base.lower()); ext_total += min(5.0, reddit_bump(sub, user_agent=UA))
        rows.append({'exchange':ex_id,'symbol':sym,'asset':base,'last':float(df5['close'].iloc[-1]),
                     'mom1h':feats.get('mom1h'),'mom4h':feats.get('mom4h'),'mom24h':feats.get('mom24h'),
                     'volatility':feats.get('vol'),'trend_quality':feats.get('trend'),'mr_z':feats.get('mr_z'),
                     'volume_q':vol_q,'ext_signal':ext_total})
df = pd.DataFrame(rows)
if df.empty:
    out = pd.DataFrame([{'exchange':'coinbase','symbol':'BTC/USD','asset':'BTC','last':0,'mom1h':0,'mom4h':0,'mom24h':0,'volatility':0,'trend_quality':0,'mr_z':0,'volume_q':0,'ext_signal':0,'score':0}])
else:
    p95 = {'mom1h':df['mom1h'].abs().quantile(0.95) if 'mom1h' in df else 1, 'mom4h':df['mom4h'].abs().quantile(0.95) if 'mom4h' in df else 1, 'mom24h':df['mom24h'].abs().quantile(0.95) if 'mom24h' in df else 1, 'volume_q':df['volume_q'].quantile(0.95) if 'volume_q' in df else 1, 'vol':df['volatility'].quantile(0.95) if 'volatility' in df else 1}
    scores = []
    for _, r in df.iterrows():
        row={'mom1h':r.get('mom1h'),'mom4h':r.get('mom4h'),'mom24h':r.get('mom24h'),'volume_q':r.get('volume_q'),'trend':r.get('trend_quality'),'mr_z':r.get('mr_z'),'vol':r.get('volatility')}
        scores.append(composite_score(row, p95, ext_bump=r.get('ext_signal',0.0)))
    df['score']=scores; out = df.sort_values('score', ascending=False)
max_rows = int(CFG['scanner'].get('max_rows',100)); os.makedirs('out',exist_ok=True)
out.head(max_rows).to_csv(OUT, index=False); df.to_csv('out/scan_full.csv', index=False)
print(f'✅ Watchlist saved: {OUT} ({min(len(out),max_rows)} rows)'); 
[print(' -', n) for n in notes] if notes else None
