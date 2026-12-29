"""One Python web service for a hosting platform with an HTTPS reverse proxy."""
from pathlib import Path
import os
import threading
import sys
from waitress import create_server

import bot

# No directory browsing, access to .env or arbitrary filesystem paths.
WEB = Path(__file__).resolve().parent / 'web'
TYPES = {
    'index.html':'text/html; charset=utf-8',
    'bloom.js':'text/javascript; charset=utf-8',
    'player.js':'text/javascript; charset=utf-8',
    'song.m4a':'audio/mp4',
    'petals.png':'image/png',
}
FILES = {'/'+name: (ctype,(WEB/name).read_bytes()) for name,ctype in TYPES.items()}
FILES['/'] = FILES['/index.html']
FILES['/health'] = ('text/plain',b'ok')


def application(env, start_response):
    status = '200 OK'
    path = env['PATH_INFO']
    method = env['REQUEST_METHOD']
    if method not in ('GET','HEAD'):
        status = '405 Method Not Allowed'
        mime, data = 'text/plain',b'Method not allowed'
    elif path not in FILES:
        status = '404 Not Found'
        mime, data = 'text/plain',b'Not found'
    else:
        mime, data = FILES[path]
    headers = [('Content-Type',mime),('Content-Length',str(len(data))),
               ('Referrer-Policy','no-referrer'),('X-Content-Type-Options','nosniff'),
               ('Cache-Control','no-cache' if path in ('/','/index.html') else 'public, max-age=300')]
    start_response(status,headers)
    return [b'' if method=='HEAD' else data]


def main(allow_video_only=False):
    bot.load_env()
    port = int(os.getenv('PORT','3000'))
    server = create_server(application,host='0.0.0.0',port=port)
    print(f'Открытка запущена на порту {port}.',flush=True)
    if not os.getenv('BOT_TOKEN') or (not os.getenv('WEBAPP_URL') and not allow_video_only):
        print('Работает сайт. Для запуска бота задайте BOT_TOKEN и WEBAPP_URL.',flush=True)
        server.run()
        return
    worker = threading.Thread(target=server.run,daemon=True)
    worker.start()
    try:
        bot.run()
    except (bot.ApiError,OSError,ValueError) as err:
        print(f'Ошибка запуска Telegram ({type(err).__name__}). Проверьте токен и соединение.',file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        pass
    finally:
        server.close()


if __name__=='__main__':
    main()
