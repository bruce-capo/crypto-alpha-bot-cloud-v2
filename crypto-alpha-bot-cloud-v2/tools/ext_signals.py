
import time, math, requests, feedparser
from typing import Optional
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
_an = SentimentIntensityAnalyzer()
def _sent_score(text:str)->float:
    if not text: return 0.0
    s = _an.polarity_scores(text)['compound']
    return float(max(0.0, s) * 5.0)
def headlines_bump(query: str, cap: float = 5.0, timeout=4, newsapi_key: Optional[str] = None) -> float:
    if not newsapi_key: return 0.0
    try:
        url = 'https://newsapi.org/v2/everything'
        params = {'q': query, 'language': 'en', 'sortBy': 'publishedAt', 'pageSize': 20}
        headers = {'X-Api-Key': newsapi_key}
        r = requests.get(url, params=params, headers=headers, timeout=timeout)
        if r.status_code != 200: return 0.0
        data = r.json(); arts = data.get('articles', [])[:20]
        score = 0.0
        for a in arts:
            title = (a.get('title') or '') + ' ' + (a.get('description') or '')
            score += _sent_score(title)
        return float(min(cap, math.log1p(len(arts)) + score/20.0))
    except Exception: return 0.0
def reddit_bump(sub_query: str, cap: float = 5.0, timeout=4, user_agent: Optional[str] = None) -> float:
    try:
        url = f'https://www.reddit.com/r/{sub_query}/.rss'
        headers = {'User-Agent': user_agent or 'crypto-alpha-bot/0.1'}
        fp = feedparser.parse(url, request_headers=headers)
        entries = fp.get('entries', []) or []
        recent = 0; score = 0.0; now = time.time()
        for e in entries:
            pp = e.get('published_parsed')
            if pp and now - time.mktime(pp) <= 86400:
                recent += 1; score += _sent_score(e.get('title',''))
        return float(min(cap, math.log1p(recent) + score/10.0))
    except Exception: return 0.0
