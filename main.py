"""BotHost entry point for one Telegram bot and its HTTPS Mini App."""
import os
from urllib.parse import urlsplit

import bot
import host


def configure(env):
    if not env.get('BOT_TOKEN'):
        env['BOT_TOKEN'] = env.get('TELEGRAM_BOT_TOKEN') or env.get('API_TOKEN', '')
    if env.get('WEBAPP_URL','').strip():
        return
    domain = env.get('DOMAIN','').strip()
    if domain.lower() in ('', 'none', 'null', 'false', '0'):
        return
    parsed = urlsplit(domain if '://' in domain else 'https://' + domain)
    name = parsed.hostname
    if not name or '.' not in name or parsed.username or any(ch.isspace() for ch in name):
        print('Проверьте DOMAIN или укажите публичный адрес в WEBAPP_URL.',flush=True)
        return
    # BotHost terminates HTTPS on the public domain. PORT is internal only.
    env['WEBAPP_URL'] = 'https://' + name.rstrip('.').replace('_','-') + '/'


if __name__ == '__main__':
    bot.load_env()
    configure(os.environ)
    if os.getenv('WEBAPP_URL'):
        print('Включён режим Mini App.',flush=True)
    elif os.getenv('BOT_TOKEN'):
        print('Чтобы запустить бота, включите домен или задайте WEBAPP_URL и выполните деплой.',flush=True)
    host.main(allow_video_only=False)
