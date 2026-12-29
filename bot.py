"""Telegram bot for the flower card. Python 3.10+, standard library only."""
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
            chunks.extend([(f'--{boundary}\r\nContent-Disposition: form-data; name="video"; '
                            'filename="flowers.mp4"\r\nContent-Type: video/mp4\r\n\r\n').encode(),
                           upload.read_bytes(), f'\r\n--{boundary}--\r\n'.encode()])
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

    def video(self, chat):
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
        elif self.url:
            self.api.call('sendMessage',chat_id=chat,text=CAPTION,parse_mode='HTML',
                          reply_markup=self.keyboard(True))
        else:
            self.api.call('sendMessage',chat_id=chat,text='Видео временно недоступно.')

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
            self.api.call('answerCallbackQuery',callback_query_id=query['id'])
            if query.get('data') == 'open' and chat.get('type') == 'private':
                self.video(chat['id'])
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
            self.api.call('sendMessage',chat_id=chat_id,text=CAPTION,parse_mode='HTML',
                          reply_markup=self.keyboard(True))


def load_env():
    path = BASE / '.env'
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            if line.strip() and not line.lstrip().startswith('#') and '=' in line:
                key,val=line.split('=',1)
                os.environ.setdefault(key.strip(),val.strip().strip('"').strip("'"))


def config():
    load_env()
    token = os.getenv('BOT_TOKEN','').strip()
    if not token and sys.stdin.isatty():
        token = getpass.getpass('Токен от @BotFather (ввод скрыт): ').strip()
    if not re.fullmatch(r'\d+:[A-Za-z0-9_-]{20,}', token):
        raise SystemExit('Укажите корректный BOT_TOKEN в файле .env или в переменной окружения.')
    url = os.getenv('WEBAPP_URL','').strip()
    if url and (urlsplit(url).scheme!='https' or not urlsplit(url).hostname):
        raise SystemExit('Для WEBAPP_URL нужна публичная HTTPS-ссылка на открытку.')
    if not url and not VIDEO.is_file():
        raise SystemExit('Добавьте flowers.mp4 рядом с bot.py или задайте WEBAPP_URL.')
    return Telegram(token), url, os.getenv('MAIN_APP','0')=='1'


def run():
    api,url,main = config()
    identity = api.call('getMe')
    if api.call('getWebhookInfo')['url']:
        raise SystemExit('На этом токене уже работает webhook. Используйте отдельного бота.')
    bot = Bot(api,identity['username'],url,main,identity.get('supports_inline_queries',False))
    api.call('setMyCommands',commands=[
        {'command':'start','description':'Открыть послание'},
        {'command':'share','description':'Отправить открытку'}])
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
