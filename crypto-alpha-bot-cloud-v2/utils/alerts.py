
import requests
def send_discord(webhook_url: str, text: str):
    try: requests.post(webhook_url, json={'content': text}, timeout=5)
    except Exception: pass
def send_telegram(bot_token: str, chat_id: str, text: str):
    try:
        url = f'https://api.telegram.org/bot{bot_token}/sendMessage'
        requests.post(url, data={'chat_id': chat_id, 'text': text}, timeout=5)
    except Exception: pass
def notify(config, text: str):
    a = (config or {}).get('alerts', {})
    if not a.get('enabled', False): return
    if a.get('discord_webhook'): send_discord(a['discord_webhook'], text)
    if a.get('telegram_bot_token') and a.get('telegram_chat_id'):
        send_telegram(a['telegram_bot_token'], a['telegram_chat_id'], text)
