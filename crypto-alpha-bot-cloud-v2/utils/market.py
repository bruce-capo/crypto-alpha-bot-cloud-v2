
def best_spread_bps(orderbook) -> float:
    try:
        bid = orderbook['bids'][0][0]; ask = orderbook['asks'][0][0]
        return float((ask - bid) / ((ask + bid) / 2.0) * 10000)
    except Exception: return 999999.0
def depth_within_band_usd(orderbook, band_bps=100) -> float:
    try:
        bids = orderbook.get('bids', []); asks = orderbook.get('asks', [])
        if not bids or not asks: return 0.0
        mid = (bids[0][0] + asks[0][0]) / 2.0; band = (band_bps / 10000.0) * mid
        total = 0.0
        for p, q in bids:
            if p >= mid - band: total += p * q
        for p, q in asks:
            if p <= mid + band: total += p * q
        return float(total)
    except Exception: return 0.0
