
import itertools, pandas as pd
from backtest.engine import run_backtest
def grid_search(ex_id, symbol, start_iso, end_iso, tf, fee_bps, seed, grid):
    rows=[]; keys=list(grid.keys())
    for values in itertools.product(*[grid[k] for k in keys]):
        params=dict(zip(keys, values))
        res = run_backtest(ex_id, symbol, start_iso, end_iso, fee_bps=fee_bps, tf=tf, params=params, seed_equity=seed)
        stats = res.get('stats', {}) or {}
        rows.append({**params, **stats})
    df = pd.DataFrame(rows)
    if 'return_pct' in df: df = df.sort_values(['return_pct','win_rate'], ascending=[False, False])
    return df
