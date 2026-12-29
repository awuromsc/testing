"""Telegram bot for the flower card. Python 3.10+, standard library only."""
import base64
import getpass
import json
import os
import re
import secrets
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
VIDEO = BASE / 'flowers.mp4'
CAPTION = '<i>для тебя</i>'
ASSETS = {}
PUBLIC = ('index.html','player.js','bloom.js','song.m4a',*(f'f{i}.png' for i in range(7)))


def asset(name):
    if name not in PUBLIC:
        raise KeyError(name)
    if name not in ASSETS:
        ASSETS[name] = (BASE/'web'/name).read_bytes()
    return ASSETS[name]


def card_page(offline=False):
    html = asset('index.html').decode('utf-8')
    for name in ('bloom.js','player.js'):
        html = html.replace(f'<script src="{name}"></script>',
                            '<script>\n'+asset(name).decode('utf-8')+'\n</script>')
    # Embed only the opening frames in the online shell. The rest can be cached.
    for name in PUBLIC[3:]:
        if not offline and name!='f0.png':
            continue
        mime='audio/mp4' if name.endswith('.m4a') else 'image/png'
        html=html.replace(name,'data:'+mime+';base64,'+base64.b64encode(asset(name)).decode())
    return html.encode('utf-8')


def offline_card():
    return card_page(offline=True)


class ApiError(Exception):
    def __init__(self, code, retry=0):
        super().__init__(f'Ошибка Telegram API ({code})')
        self.code = code
        self.retry = retry


class Telegram:
    def __init__(self, token):
        self.url = f'https://api.telegram.org/bot{token}/'

    def call(self, method, *, upload=None, **fields):
        if upload is None:
            content = json.dumps(fields).encode()
            media = 'application/json'
        else:
            boundary = secrets.token_hex(16)
            media = 'multipart/form-data; boundary=' + boundary
            chunks = []
            for name, value in fields.items():
                data = value if isinstance(value, str) else json.dumps(value)
                chunks.append((f'--{boundary}\r\nContent-Disposition: form-data; '
                               f'name="{name}"\r\n\r\n{data}\r\n').encode())
            if method == 'sendDocument':
                field, name, mime, body = 'document', 'card.html', 'text/html', upload
            else:
                field, name, mime, body = 'video', 'flowers.mp4', 'video/mp4', upload.read_bytes()
            chunks.extend([(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; '
                            f'filename="{name}"\r\nContent-Type: {mime}\r\n\r\n').encode(),
                           body, f'\r\n--{boundary}--\r\n'.encode()])
            content = b''.join(chunks)
        req = Request(self.url + method, data=content, headers={'Content-Type':media})
        try:
            with urlopen(req, timeout=240 if upload else 50) as response:
                result = json.load(response)
        except HTTPError as error:
            try:
                result = json.load(error)
            except ValueError:
                raise ApiError(error.code) from None
        if not result.get('ok'):
            raise ApiError(result.get('error_code'), result.get('parameters',{}).get('retry_after',0))
        return result['result']


class Bot:
    def __init__(self, api, username, url='', main_app=False, inline=False):
        self.api = api
        self.url = url
        self.inline = inline
        self.video_id = None
        self.deep_link = f'https://t.me/{username}?start=gift'
        self.share_url = (f'https://t.me/{username}?startapp=gift'
                          if url and main_app else url or self.deep_link)

    def keyboard(self, private):
        button = {'text':'открыть'}
        if self.url and private:
            button['web_app'] = {'url':self.url}
        elif not self.url and private:
            button['callback_data'] = 'open'
        else:
            button['url'] = self.share_url
        return {'inline_keyboard':[[button]]}

    def greeting(self, chat):
        try:
            self.api.call('sendMessage',chat_id=chat,text=CAPTION,parse_mode='HTML',
                          reply_markup=self.keyboard(True))
        except ApiError as err:
            if err.code != 400 or not self.url:
                raise
            print('Telegram отклонил кнопку Mini App (400). Проверьте WEBAPP_URL. Отправляю запасную кнопку.',flush=True)
            self.api.call('sendMessage',chat_id=chat,text=CAPTION,parse_mode='HTML',
                          reply_markup={'inline_keyboard':[[{'text':'открыть','callback_data':'file'}]]})

    def video(self, chat, force_file=False):
        options = dict(chat_id=chat, supports_streaming=True)
        if self.video_id:
            try:
                self.api.call('sendVideo', video=self.video_id, **options)
                return
            except ApiError as err:
                if err.code != 400:
                    raise
                self.video_id = None
        if VIDEO.is_file():
            sent = self.api.call('sendVideo', upload=VIDEO, **options)
            self.video_id = sent['video']['file_id']
        elif self.url and not force_file:
            self.greeting(chat)
        else:
            self.api.call('sendDocument',chat_id=chat,upload=offline_card(),
                          caption='Скачай файл и открой его в браузере.')

    def handle(self, update):
        if 'inline_query' in update:
            query = update['inline_query']
            result = dict(type='article', id='flowers', title='для тебя',
                          description='Отправить послание',
                          input_message_content={'message_text':CAPTION,'parse_mode':'HTML'},
                          reply_markup=self.keyboard(False))
            self.api.call('answerInlineQuery',inline_query_id=query['id'],
                          results=[result],cache_time=5,is_personal=True)
            return
        if 'callback_query' in update:
            query = update['callback_query']
            chat = query.get('message',{}).get('chat',{})
            try:
                self.api.call('answerCallbackQuery',callback_query_id=query['id'])
            except ApiError as err:
                if err.code != 400:
                    raise
            if query.get('data') in ('open','file') and chat.get('type') == 'private':
                self.video(chat['id'],force_file=query['data']=='file')
            return
        message = update.get('message',{})
        chat = message.get('chat',{})
        if chat.get('type') != 'private' or not message.get('text'):
            return
        chat_id = chat['id']
        parts = message['text'].strip().split(maxsplit=1)
        command = parts[0].split('@')[0].lower() if parts else ''
        if command == '/share':
            share = 'https://t.me/share/url?' + urlencode({'url':self.share_url,'text':'для тебя'})
            keyboard = [[{'text':'Отправить ссылку','url':share}]]
            if self.inline:
                keyboard.insert(0,[{'text':'Отправить с кнопкой «открыть»','switch_inline_query':''}])
            self.api.call('sendMessage', chat_id=chat_id, text='Отправить открытку',
                          reply_markup={'inline_keyboard':keyboard})
        elif command == '/video' or (command=='/start' and parts[1:]==['gift'] and not self.url):
            self.video(chat_id)
        else:
            self.greeting(chat_id)


def load_env():
    path = BASE / '.env'
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            if line.strip() and not line.lstrip().startswith('#') and '=' in line:
                key,val=line.split('=',1)
                os.environ.setdefault(key.strip(),val.strip().strip('"').strip("'"))


def config():
    load_env()
    token = (os.getenv('BOT_TOKEN') or os.getenv('TELEGRAM_BOT_TOKEN') or os.getenv('API_TOKEN','')).strip()
    if not token and sys.stdin.isatty():
        token = getpass.getpass('Токен от @BotFather (ввод скрыт): ').strip()
    if not re.fullmatch(r'\d+:[A-Za-z0-9_-]{20,}', token):
        raise SystemExit('Укажите корректный BOT_TOKEN в файле .env или в переменной окружения.')
    url = os.getenv('WEBAPP_URL','').strip()
    if url:
        try:
            parsed=urlsplit(url)
            if (parsed.scheme!='https' or not parsed.hostname or parsed.username or
                    '.' not in parsed.hostname or any(c.isspace() for c in url)):
                raise ValueError
        except ValueError:
            print('Некорректный WEBAPP_URL. Нужна HTTPS-ссылка. Включена отправка файла.',flush=True)
            url=''
    return Telegram(token), url, os.getenv('MAIN_APP','0')=='1'


def run(file_only=False):
    api,url,main = config()
    if file_only:
        url=''
    print('Включён режим Mini App.' if url else 'Включена отправка файла.',flush=True)
    while True:
        try:
            identity = api.call('getMe')
            if api.call('getWebhookInfo')['url']:
                raise SystemExit('У бота активен webhook. Отключите его перед запуском long polling.')
            break
        except ApiError as err:
            if err.code!=429 and (err.code or 0)<500:
                raise
            print(f'{err}. Повтор подключения.',flush=True)
            time.sleep(max(5,err.retry))
        except (OSError,ValueError):
            print('Не удалось подключиться к Telegram. Повтор через 5 секунд.',flush=True)
            time.sleep(5)
    bot = Bot(api,identity['username'],url,main,identity.get('supports_inline_queries',False))
    commands = [{'command':'start','description':'Открыть послание'},
                {'command':'share','description':'Отправить открытку'}]
    if VIDEO.is_file():
        commands.append({'command':'video','description':'Получить видео'})
    try:
        api.call('setMyCommands',commands=commands)
    except (ApiError,OSError,ValueError):
        print('Не удалось обновить меню. Приём команд продолжается.',flush=True)
    print(f"Бот @{identity['username']} запущен. Для остановки нажмите Ctrl+C.",flush=True)
    offset = 0
    while True:
        try:
            updates = api.call('getUpdates',offset=offset,timeout=30,
                               allowed_updates=['message','callback_query','inline_query'])
            for update in updates:
                offset = update['update_id']+1
                try:
                    bot.handle(update)
                    msg = update.get('message', {})
                    if msg.get('chat',{}).get('type')=='private' and msg.get('text'):
                        print('Личное сообщение обработано.',flush=True)
                except ApiError as err:
                    if err.retry:
                        time.sleep(err.retry+1)
                        bot.handle(update)
                    else:
                        print(err,flush=True)
        except ApiError as err:
            if err.code in (401,409):
                raise
            print(err,flush=True)
            time.sleep(max(4,err.retry))
        except (OSError,ValueError):
            print('Ошибка соединения с Telegram. Переподключаюсь…',flush=True)
            time.sleep(5)


if __name__ == '__main__':
    try:
        run()
    except KeyboardInterrupt:
        pass
    except ApiError as e:
        raise SystemExit(str(e) + ('. Остановите вторую копию бота.' if e.code==409
                                   else '. Проверьте токен и настройки бота.')) from None
    except (OSError,ValueError):
        raise SystemExit('Не удалось запустить бота. Проверьте файлы и доступ к Telegram API.') from None
