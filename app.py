"""Локальный сервер учебного планировщика. Python 3, без внешних библиотек."""
import json
import os
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).parent
DB = Path(os.environ.get('TASKS_DB', ROOT / 'tasks.sqlite3'))
STAGE = int(os.environ.get('LAB_STAGE', '8'))

def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.create_function('CASEFOLD', 1, lambda s: s.casefold())
    db.execute('CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY, title TEXT NOT NULL, completed INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)')
    return db

def task(row):
    value = dict(row)
    value['completed'] = bool(value['completed'])
    return value

class Handler(BaseHTTPRequestHandler):
    def reply(self, status, value):
        data = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == '/':
            data = (ROOT / 'index.html').read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(data)
            return
        if url.path in ('/apihealth', '/api/health'):
            return self.reply(200, {'status': 'ok', 'stage': STAGE})
        with connect() as db:
            if url.path == '/api/tasks/stats':
                row = db.execute('SELECT COUNT(*) AS total, COALESCE(SUM(completed),0) AS completed FROM tasks').fetchone()
                total, done = row['total'], row['completed']
                return self.reply(200, dict(total=total, completed=done, active=total-done, completion_percent=int(100*done/total+0.5) if total else 0))
            if url.path != '/api/tasks':
                return self.reply(404, {'error': 'Маршрут не найден'})
            params = parse_qs(url.query, keep_blank_values=True)
            status = params.get('status', ['all'])[0]
            q = params.get('q', [''])[0].strip().casefold()
            try:
                page = int(params.get('page', ['1'])[0])
                limit = int(params.get('limit', ['10'])[0])
                if page < 1 or not 1 <= limit <= 50 or status not in ('all','active','completed'):
                    raise ValueError()
            except ValueError:
                return self.reply(400, {'error': 'Некорректные параметры списка'})
            where, values = ['instr(CASEFOLD(title), ?) > 0'], [q]
            if status != 'all':
                where.append('completed = ?')
                values.append(int(status == 'completed'))
            clause = ' AND '.join(where)
            total = db.execute('SELECT COUNT(*) FROM tasks WHERE '+clause, values).fetchone()[0]
            rows = db.execute('SELECT * FROM tasks WHERE '+clause+' ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?', values+[limit,(page-1)*limit]).fetchall()
            return self.reply(200, dict(items=[task(r) for r in rows],page=page,limit=limit,total=total,total_pages=(total+limit-1)//limit))

    def mutate(self, method):
        path = urlparse(self.path).path
        try:
            if method == 'POST':
                if path != '/api/tasks':
                    return self.reply(404, {'error':'Маршрут не найден'})
                ident = None
            else:
                parts = path.split('/')
                if len(parts) != 4 or parts[1:3] != ['api','tasks']:
                    return self.reply(404, {'error':'Маршрут не найден'})
                ident = int(parts[3])
            data = {} if method == 'DELETE' else json.loads(self.rfile.read(int(self.headers.get('Content-Length','0'))))
            if not isinstance(data, dict):
                raise ValueError('Ожидается объект JSON')
            if method == 'POST' and 'title' not in data:
                raise ValueError('Укажите название')
            if 'title' in data:
                if not isinstance(data['title'], str) or not 1 <= len(data['title'].strip()) <= 200:
                    raise ValueError('Название должно содержать от 1 до 200 символов')
                data['title'] = data['title'].strip()
            if 'completed' in data and type(data['completed']) is not bool:
                raise ValueError('completed должен быть логическим значением')
            if set(data)-{'title','completed'} or (method == 'PATCH' and not data):
                raise ValueError('Некорректные поля задачи')
        except (ValueError, json.JSONDecodeError) as error:
            return self.reply(400, {'error':str(error)})
        with connect() as db:
            if ident is not None and not db.execute('SELECT id FROM tasks WHERE id=?',(ident,)).fetchone():
                return self.reply(404, {'error':'Задача не найдена'})
            if method == 'POST':
                cursor = db.execute('INSERT INTO tasks(title,completed,created_at) VALUES(?,?,?)',(data['title'],int(data.get('completed',False)),datetime.now(timezone.utc).isoformat()))
                ident = cursor.lastrowid
            elif method == 'DELETE':
                db.execute('DELETE FROM tasks WHERE id=?',(ident,))
                return self.reply(200, {'deleted':ident})
            else:
                for key in ('title','completed'):
                    if key in data:
                        db.execute('UPDATE tasks SET '+key+'=? WHERE id=?',(data[key],ident))
            result = task(db.execute('SELECT * FROM tasks WHERE id=?',(ident,)).fetchone())
            return self.reply(201 if method == 'POST' else 200,result)

    def do_POST(self): self.mutate('POST')
    def do_PATCH(self): self.mutate('PATCH')
    def do_DELETE(self): self.mutate('DELETE')

if __name__ == '__main__':
    with connect(): pass
    print('Планировщик запущен на http://127.0.0.1:8765', flush=True)
    ThreadingHTTPServer(('127.0.0.1',8765), Handler).serve_forever()
