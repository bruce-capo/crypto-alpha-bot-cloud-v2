
import time
from typing import Optional, Dict, Any
import ccxt
def make_exchange(ex_id: str, key: str = '', secret: str = '', timeout=5000):
    klass = getattr(ccxt, ex_id)
    ex = klass({'enableRateLimit': True, 'timeout': timeout, 'apiKey': key or None, 'secret': secret or None})
    ex.load_markets()
    return ex
def place_order(ex, symbol: str, side: str, qty: float, price: Optional[float] = None, dry_run=True) -> Dict[str,Any]:
    if dry_run: return {'id': f'dry-{int(time.time()*1000)}', 'symbol': symbol, 'side': side, 'qty': qty, 'price': price}
    try:
        if price is None: o = ex.create_market_order(symbol, side, qty)
        else: o = ex.create_limit_order(symbol, side, qty, price)
        return dict(o)
    except Exception as e:
        return {'error': str(e), 'symbol': symbol, 'side': side, 'qty': qty, 'price': price}
