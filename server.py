"""Учебный HTTP API планировщика. Запуск python3 server.py --stage 8."""
import argparse
import json
import math
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent


class TaskStore:
    def __init__(self, path):
        self.path = path
        self.memory = []
        self.next_id = 1
        self.lock = threading.RLock()
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            with self.connection() as db:
                db.execute('''CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    completed INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )''')

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.create_function('CASEFOLD', 1, str.casefold)
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def item(row):
        value = dict(row)
        value['completed'] = bool(value['completed'])
        return value

    def listing(self, query='', status='all', page=None, limit=None):
        if self.path is None:
            with self.lock:
                return list(reversed(self.memory)), len(self.memory)
        clauses = ['instr(CASEFOLD(title), ?) > 0']
        values = [query.casefold()]
        if status != 'all':
            clauses.append('completed = ?')
            values.append(int(status == 'completed'))
        condition = ' AND '.join(clauses)
        with self.connection() as db:
            total = db.execute('SELECT COUNT(*) FROM tasks WHERE '+condition, values).fetchone()[0]
            sql = 'SELECT * FROM tasks WHERE '+condition+' ORDER BY created_at DESC, id DESC'
            if page is not None:
                sql += ' LIMIT ? OFFSET ?'
                values += [limit, (page-1)*limit]
            rows = db.execute(sql, values).fetchall()
            return [self.item(row) for row in rows], total

    def create(self, data):
        created_at = datetime.now(timezone.utc).isoformat()
        if self.path is None:
            with self.lock:
                item = dict(id=self.next_id, title=data['title'],
                            completed=data.get('completed', False), created_at=created_at)
                self.next_id += 1
                self.memory.append(item)
                return item
        with self.connection() as db:
            result = db.execute(
                'INSERT INTO tasks(title,completed,created_at) VALUES(?,?,?)',
                (data['title'], int(data.get('completed', False)), created_at))
            return self.item(db.execute('SELECT * FROM tasks WHERE id=?', (result.lastrowid,)).fetchone())

    def change(self, ident, data=None, delete=False):
        with self.connection() as db:
            if not db.execute('SELECT id FROM tasks WHERE id=?', (ident,)).fetchone():
                return None
            if delete:
                db.execute('DELETE FROM tasks WHERE id=?', (ident,))
                return {'deleted': ident}
            for name in ('title', 'completed'):
                if name in data:
                    db.execute('UPDATE tasks SET '+name+'=? WHERE id=?', (data[name], ident))
            return self.item(db.execute('SELECT * FROM tasks WHERE id=?', (ident,)).fetchone())

    def statistics(self):
        with self.connection() as db:
            row = db.execute('SELECT COUNT(*), COALESCE(SUM(completed),0) FROM tasks').fetchone()
            total, completed = row
        return dict(total=total, completed=completed, active=total-completed,
                    completion_percent=math.floor(100*completed/total+0.5) if total else 0)


class RequestError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


class Handler(BaseHTTPRequestHandler):
    def json_reply(self, status, value):
        raw = json.dumps(value, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        try:
            path = urlparse(self.path)
            features = self.server.features
            if path.path in ('/', '/index.html'):
                raw = (ROOT / 'client.html').read_bytes()
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            if path.path in ('/apihealth', '/api/health'):
                return self.json_reply(200, dict(status='ok', stage=self.server.stage, features=features))
            if path.path == '/api/tasks/stats' and features['stats']:
                return self.json_reply(200, self.server.store.statistics())
            if path.path != '/api/tasks':
                raise RequestError('Маршрут не найден', 404)
            params = parse_qs(path.query, keep_blank_values=True)
            query, status = '', 'all'
            if features['search']:
                query = params.get('q', [''])[0].strip()
                status = params.get('status', ['all'])[0]
                if status not in ('all', 'active', 'completed'):
                    raise RequestError('status должен быть all, active или completed')
            page = limit = None
            if features['pagination']:
                page = self.positive_integer(params, 'page', 1)
                limit = self.positive_integer(params, 'limit', 10)
                if limit > 50:
                    raise RequestError('limit должен быть от 1 до 50')
            items, total = self.server.store.listing(query, status, page, limit)
            if features['pagination']:
                return self.json_reply(200, dict(items=items, page=page, limit=limit,
                                                total=total, total_pages=(total+limit-1)//limit))
            return self.json_reply(200, items)
        except RequestError as error:
            self.json_reply(error.status, {'error': str(error)})

    @staticmethod
    def positive_integer(params, name, default):
        raw = params.get(name, [str(default)])[0]
        if not raw.isascii() or not raw.isdecimal() or int(raw) < 1:
            raise RequestError(name+' должен быть целым числом от 1')
        return int(raw)

    def read_data(self, creating):
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if size < 1 or size > 65536:
                raise ValueError()
            data = json.loads(self.rfile.read(size).decode('utf-8'))
        except (ValueError, UnicodeDecodeError):
            raise RequestError('Ожидается корректный JSON-объект')
        if not isinstance(data, dict):
            raise RequestError('Ожидается JSON-объект')
        if set(data)-{'title', 'completed'} or not data:
            raise RequestError('Переданы некорректные поля задачи')
        if creating and 'title' not in data:
            raise RequestError('Укажите название задачи')
        if 'title' in data:
            if not isinstance(data['title'], str) or not 1 <= len(data['title'].strip()) <= 200:
                raise RequestError('Название должно содержать от 1 до 200 символов')
            data['title'] = data['title'].strip()
        if 'completed' in data and type(data['completed']) is not bool:
            raise RequestError('completed должен быть логическим значением')
        return data

    def do_POST(self):
        try:
            if urlparse(self.path).path != '/api/tasks':
                raise RequestError('Маршрут не найден', 404)
            self.json_reply(201, self.server.store.create(self.read_data(True)))
        except RequestError as error:
            self.json_reply(error.status, {'error': str(error)})

    def mutate(self, delete=False):
        try:
            parts = urlparse(self.path).path.split('/')
            if (self.server.stage < 5 or len(parts) != 4 or parts[1:3] != ['api', 'tasks']
                    or not parts[3].isascii() or not parts[3].isdecimal()):
                raise RequestError('Маршрут не найден', 404)
            data = None if delete else self.read_data(False)
            result = self.server.store.change(int(parts[3]), data, delete)
            if result is None:
                raise RequestError('Задача не найдена', 404)
            self.json_reply(200, result)
        except RequestError as error:
            self.json_reply(error.status, {'error': str(error)})

    def do_PATCH(self):
        self.mutate()

    def do_DELETE(self):
        self.mutate(True)


def make_server(stage, port, db_path, feature_file=None):
    features = dict(search=stage in (6, 8), pagination=stage in (6, 8), stats=stage in (6, 8))
    if feature_file:
        features.update(json.loads(feature_file.read_text('utf-8')))
    httpd = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    httpd.stage = stage
    httpd.features = features
    httpd.store = TaskStore(db_path if stage >= 5 else None)
    return httpd


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Планировщик дефектолога')
    parser.add_argument('--stage', type=int, choices=range(4, 9), default=8)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--db', type=Path, default=ROOT/'data'/'tasks.sqlite3')
    parser.add_argument('--features', type=Path)
    args = parser.parse_args()
    app = make_server(args.stage, args.port, args.db, args.features)
    print(f'Практическая {args.stage}. http://127.0.0.1:{args.port}', flush=True)
    try:
        app.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.server_close()
