
import os, subprocess, yaml, pandas as pd, streamlit as st
st.set_page_config(page_title='Crypto Alpha Bot — Cloud v2', layout='wide')
st.title('🌐 Crypto Alpha Bot — Cloud v2 (Dry‑Run)')
def load_cfg():
    try: return yaml.safe_load(open('config.yaml'))
    except Exception: return {'first_run': True, 'live':{}, 'strategy':{}}
def save_cfg(cfg): yaml.safe_dump(cfg, open('config.yaml','w'))
CFG = load_cfg()

with st.expander('🧙 Quick‑Start Wizard (5‑min setup)', expanded=CFG.get('first_run', True)):
    preset = st.selectbox('Preset', ['Momentum (EMA9/21 + RVOL)','Breakout (VWAP bias + ATR)','Range (Mean Reversion)'])
    ex_sel = st.multiselect('Exchanges', ['coinbase','kraken'], default=CFG.get('scanner',{}).get('exchanges',['coinbase','kraken']))
    colA, colB = st.columns(2)
    with colA: top_n = st.number_input('Top N pairs', 1, 10, int(CFG.get('live',{}).get('top_n',3)))
    with colB: dry = st.checkbox('Dry Run (recommended)', value=bool(CFG.get('live',{}).get('dry_run', True)))
    if st.button('Apply & Save Preset'):
        import yaml
        preset_file = {'Momentum (EMA9/21 + RVOL)':'presets/momentum.yaml','Breakout (VWAP bias + ATR)':'presets/breakout.yaml','Range (Mean Reversion)':'presets/range.yaml'}[preset]
        P = yaml.safe_load(open(preset_file))
        CFG.setdefault('strategy',{}).update(P.get('strategy',{}))
        CFG.setdefault('scanner',{}); CFG['scanner']['exchanges'] = ex_sel or ['coinbase','kraken']
        CFG.setdefault('live',{}); CFG['live']['top_n']=int(top_n); CFG['live']['dry_run']=bool(dry)
        CFG['first_run'] = False; save_cfg(CFG); st.success('Preset applied. Run the Scanner next.')

st.markdown('---')
st.header('🔍 Scanner')
c1, c2 = st.columns([1,1])
with c1:
    if st.button('Run Scanner', type='primary'):
        try:
            out = subprocess.run(['python','run_scanner.py'], capture_output=True, text=True, timeout=600)
            st.code((out.stdout or '')[-4000:] + '\n' + (out.stderr or '')[-2000:])
            st.success('Scanner finished' if out.returncode == 0 else 'Scanner returned warnings (see output)')
        except Exception as e: st.error(f'Scanner failed: {e}')
with c2: st.caption('Add NEWSAPI_KEY in Streamlit Cloud Secrets to boost news signal.')

st.subheader('Watchlist')
def add_to_priority(exchange, symbol):
    import pandas as pd
    os.makedirs('out', exist_ok=True)
    try: df = pd.read_csv('out/priority.csv')
    except Exception: df = pd.DataFrame(columns=['exchange','symbol'])
    df = pd.concat([df, pd.DataFrame([{'exchange':exchange,'symbol':symbol}])], ignore_index=True)
    df.drop_duplicates(['exchange','symbol'], inplace=True)
    df.to_csv('out/priority.csv', index=False)
try:
    df = pd.read_csv('out/watchlist.csv')
    st.dataframe(df, width='stretch')
    st.caption('Click to push a pair into the Live Trader priority queue:')
    if not df.empty:
        for i, r in df.head(20).iterrows():
            c1, c2, c3, c4 = st.columns([2,3,2,1])
            with c1: st.write(f"**{r['exchange']}**")
            with c2: st.write(f"{r['symbol']} — score {r['score']:.2f}")
            with c3: st.write(f"trend={r.get('trend_quality',0):.2f} | vol={r.get('volatility',0):.4f}")
            with c4:
                if st.button('🔁 Dry‑Run', key=f'dr_{i}'):
                    add_to_priority(r['exchange'], r['symbol']); st.success(f'Queued {r["symbol"]}')
except Exception: st.info('Run the scanner to populate the watchlist.')

st.markdown('---')
st.header('⚙️ Live Trading (Dry‑Run)')
PID='out/live.pid'
def is_running():
    if not os.path.exists(PID): return False
    try:
        pid=int(open(PID).read().strip()); os.kill(pid, 0); return True
    except Exception: return False
colA, colB, colC = st.columns([1,1,1])
with colA:
    if st.button('▶️ Start Live Trader'):
        if is_running(): st.warning('Already running.')
        else:
            env=os.environ.copy(); p=subprocess.Popen(['python','live_trader.py'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
            open(PID,'w').write(str(p.pid)); st.success(f'Started live trader (pid {p.pid}).')
with colB:
    if st.button('⏹ Stop Live Trader'):
        if not is_running(): st.info('Not running.')
        else:
            pid=int(open(PID).read().strip())
            try:
                import signal, time as _t; os.kill(pid, signal.SIGTERM); _t.sleep(0.5)
            except Exception: pass
            if os.path.exists(PID): os.remove(PID); st.success('Stopped live trader.')
with colC:
    if st.button('🧹 Clear Priority Queue'):
        import pandas as pd; pd.DataFrame(columns=['exchange','symbol']).to_csv('out/priority.csv', index=False); st.success('Priority queue cleared.')

st.subheader('Live Log (tail)')
try:
    import itertools
    if os.path.exists('out/live.log'):
        tail=list(itertools.islice(open('out/live.log'), 2000))[-60:]; st.code(''.join(tail) or '(empty)')
    else: st.info('No log yet. Start the live trader first.')
except Exception as e: st.error(f'Log read error: {e}')

st.markdown('---')
st.header('🧠 Optimizer (Grid Search)')
with st.expander('Show optimizer'):
    colx, coly, colz = st.columns([1,1,1])
    with colx: ex_id = st.selectbox('Exchange', ['coinbase','kraken'], index=0)
    with coly: symbol = st.text_input('Symbol', value='BTC/USD' if ex_id=='coinbase' else 'XBT/USD')
    with colz: tf = st.selectbox('Timeframe', ['5m','15m','1h'], index=0)
    col1, col2 = st.columns([1,1])
    with col1: start = st.text_input('Start (UTC, YYYY-MM-DD)', value='2025-08-01')
    with col2: end = st.text_input('End (UTC, YYYY-MM-DD)', value='2025-10-01')
    fee = st.number_input('Fee (bps)', 0, 50, 5); seed = st.number_input('Starting Equity', 1000, 1000000, 10000, step=1000)
    st.caption('Parameter ranges:')
    colp1, colp2, colp3 = st.columns([1,1,1])
    with colp1:
        ema_fast = st.multiselect('ema_fast', [7,9,12,15], [9,12])
        rvol_min = st.multiselect('rvol_min', [1.2,1.5,1.8,2.0], [1.5,1.8])
    with colp2:
        ema_slow = st.multiselect('ema_slow', [21,26,34], [21,26])
        atr_sl = st.multiselect('atr_mult_sl', [0.9,1.0,1.2], [1.2])
    with colp3:
        atr_tp = st.multiselect('atr_mult_tp', [1.2,1.5,1.8,2.0], [1.5,1.8])
        max_bars = st.multiselect('max_bars_in_trade', [36,48,60], [60])
    if st.button('Run Optimizer'):
        try:
            grid = {'ema_fast':ema_fast or [9], 'ema_slow':ema_slow or [21], 'rvol_min':rvol_min or [1.5],
                    'atr_mult_sl':atr_sl or [1.2], 'atr_mult_tp':atr_tp or [1.5], 'max_bars_in_trade':max_bars or [60]}
            from backtest.optimizer import grid_search
            dfres = grid_search(ex_id, symbol, start, end, tf, fee, seed, grid)
            if dfres.empty: st.warning('No results (insufficient history or symbol missing).')
            else:
                st.dataframe(dfres.head(100), height=360, width='stretch')
                if st.button('Use Best Params'):
                    best = dfres.iloc[0].to_dict()
                    CFG.setdefault('strategy',{}).update({k:(float(best[k]) if isinstance(best[k], (int,float)) else best[k]) for k in grid.keys()})
                    save_cfg(CFG); st.success('Saved best params to config.yaml')
st.caption('ℹ️ Dry‑run only by default. For live trading with real keys, proceed cautiously.')
