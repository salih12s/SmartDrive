"""Local Mission Control simulator and read-only simulation telemetry."""

import argparse
import csv
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sqlite3
import threading
import time

import engine
import insights
import hall
import hall_scene
import production
from planner import AISLES, DOCKS, SECONDS

WEB = Path(__file__).parent / 'web'


REPLAYS = WEB.parents[2] / 'docs/learning/results/v5'
SOURCES = ('gazebo', 'stm32-pty', 'transfer')


def snapshot(root, source):
    if source not in SOURCES:
        return {'live': False}
    try:
        data = json.loads((root / source / 'latest.json').read_bytes())
        age = time.time() - data['at']
        valid = len(data['robots']) == 3 if source == 'transfer' else len(data['pose']) == 5
        if data['source'] == source and 0 <= age < 1.5 and valid:
            return {'live': True, 'frame': data}
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return {'live': False}


class Control:
    def __init__(self, path, *, plant=False, studio=False):
        self.sim = hall if studio else production if plant else engine
        self.record = 3 if studio else 2 if plant else 1
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute('CREATE TABLE IF NOT EXISTS factory (id INTEGER PRIMARY KEY, data TEXT NOT NULL)')
        row = self.db.execute('SELECT data FROM factory WHERE id=?', (self.record,)).fetchone()
        self.state = json.loads(row[0]) if row else self.sim.initial()
        if plant:
            insights.initialize(self.state)
        self.state['running'] = False  # operator must explicitly resume after restart
        self.error = None
        self.save()

    def save(self):
        with self.db:
            self.db.execute(
                'REPLACE INTO factory VALUES (?,?)',
                (
                    self.record,
                    json.dumps(self.state, allow_nan=False),
                ),
            )

    def update(self, body=None):
        with self.lock:
            if body is None and not self.state['running']:
                return
            if self.error:
                raise ValueError(self.error)
            try:
                if body is not None:
                    self.sim.command(self.state, body)
                else:
                    self.sim.step(self.state)
                    if (
                        self.sim is engine
                        and all(
                            not r['path'] and r['mode'] == 'idle' and r['wh'] >= engine.Battery.reserve
                            for r in self.state['robots']
                        )
                        and not any(j['state'] == 'queued' for j in self.state['jobs'])
                    ):
                        self.state['running'] = False
                self.save()
            except Exception as exc:
                self.state = json.loads(
                    self.db.execute('SELECT data FROM factory WHERE id=?', (self.record,)).fetchone()[0]
                )
                if body is None or not isinstance(exc, ValueError):
                    self.state['running'] = False
                    self.error = 'Simülasyon durdu. Kayıtları inceleyin.'
                raise

    def view(self):
        with self.lock:
            if self.sim in (production, hall):
                return json.dumps(
                    dict(**self.sim.view(self.state), error=self.error), allow_nan=False
                ).encode()
            return json.dumps(
                dict(
                    **self.state,
                    metrics=engine.metrics(self.state),
                    aisles=sorted(AISLES),
                    docks=DOCKS,
                    error=self.error,
                ),
                allow_nan=False,
            ).encode()

    def export(self):
        buf = io.StringIO()
        with self.lock:
            writer = csv.DictWriter(
                buf,
                fieldnames=[
                    'id',
                    'source',
                    'target',
                    'priority',
                    'state',
                    'robot',
                    'created_s',
                    'started_s',
                    'finished_s',
                    'confidence',
                ],
                extrasaction='ignore',
            )
            writer.writeheader()
            for job in self.state['jobs']:
                times = {
                    key + '_s': job[key] * SECONDS for key in ('created', 'started', 'finished') if key in job
                }
                writer.writerow(dict(**job, **times, confidence=job.get('vision', {}).get('confidence')))
        return buf.getvalue().encode()


HALL_FILES = {
    '/': (WEB / 'hall.html', 'text/html'),
    '/hall': (WEB / 'hall.html', 'text/html'),
    '/icon.svg': (WEB / 'icon.svg', 'image/svg+xml'),
    '/hall.css': (WEB / 'hall.css', 'text/css'),
    '/hall.js': (WEB.parents[2] / 'build/v8/hall.js', 'text/javascript'),
    '/revf2.glb': (WEB.parents[1] / 'web/public/models/revf2.glb', 'model/gltf-binary'),
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, content, kind='application/json', code=200):
        self.send_response(code)
        self.send_header('Content-Type', kind + '; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(content)))
        self.send_header(
            'Content-Security-Policy',
            "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if getattr(self.server, 'studio', False):
            if self.path == '/api/hall':
                return self.reply(self.server.control.view())
            if self.path == '/api/layout':
                return self.reply(self.server.layout)
            if self.path not in HALL_FILES:
                return self.send_error(404)
            path, mime = HALL_FILES[self.path]
            return self.reply(path.read_bytes(), mime)
        if self.path == '/api/production':
            return self.reply(self.server.plant.view())
        if self.path == '/api/state':
            return self.reply(self.server.control.view())
        if self.path == '/jobs.csv':
            return self.reply(self.server.control.export(), 'text/csv')
        for source in SOURCES:
            if self.path == f'/api/twin/{source}/live':
                return self.reply(json.dumps(snapshot(self.server.twin, source)).encode())
            if self.path == f'/api/twin/{source}/replay':
                path = self.server.twin / source / 'replay.json'
                if not path.is_file():
                    path = REPLAYS / f'{source}-replay.json'
                if not path.is_file():
                    return self.send_error(404)
                return self.reply(path.read_bytes())
        assets = {
            '/production': ('production.html', 'text/html'),
            '/insights.js': ('insights.js', 'text/javascript'),
            '/insights.css': ('insights.css', 'text/css'),
            '/production.js': ('production.js', 'text/javascript'),
            '/production.css': ('production.css', 'text/css'),
            '/twin': ('twin.html', 'text/html'),
            '/twin.css': ('twin.css', 'text/css'),
            '/twin.js': ('twin.js', 'text/javascript'),
            '/': ('index.html', 'text/html'),
            '/fleet.css': ('fleet.css', 'text/css'),
            '/fleet.js': ('fleet.js', 'text/javascript'),
        }
        if self.path not in assets:
            return self.send_error(404)
        name, mime = assets[self.path]
        self.reply((WEB / name).read_bytes(), mime)

    def do_POST(self):
        allowed = (
            ('/api/hall',) if getattr(self.server, 'studio', False) else ('/api/command', '/api/production')
        )
        if self.path not in allowed:
            return self.send_error(404)
        if (
            self.headers.get('Host')
            not in (f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}')
            or self.headers.get('X-SmartDrive') != 'fleet'
            or self.headers.get_content_type() != 'application/json'
        ):
            return self.send_error(403)
        try:
            n = int(self.headers.get('Content-Length', 0))
            if not 0 < n <= 2048:
                raise ValueError('Geçersiz istek boyutu')
            body = json.loads(self.rfile.read(n))
            if not isinstance(body, dict):
                raise ValueError('Geçersiz istek')
            control = self.server.plant if self.path == '/api/production' else self.server.control
            # A command receipt must reflect its own order, even with multiple tabs.
            with control.lock:
                control.update(body)
                receipt = control.view()
            self.reply(receipt)
        except ValueError as exc:
            self.reply(json.dumps(dict(error=str(exc))).encode(), code=400)


def serve(path, port, interval, twin=Path('build/v5'), *, studio=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    server.twin = twin
    server.studio = studio
    server.control = Control(path, studio=studio)
    controls = [server.control]
    if studio:
        server.layout = json.dumps(dict(**hall_scene.layout(), interval=interval)).encode()
    else:
        server.plant = Control(path, plant=True)
        controls.append(server.plant)
    stop = threading.Event()

    def worker(control):
        while not stop.wait(interval):
            control.update()

    threads = [threading.Thread(target=worker, args=(c,), daemon=True) for c in controls]
    for thread in threads:
        thread.start()
    page = 'hall' if studio else 'production'
    print(f'Mission Control · http://127.0.0.1:{server.server_port}/{page}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        for thread in threads:
            thread.join()
        server.server_close()
        for control in controls:
            control.db.close()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db', type=Path, default=Path('build/v4/fleet.sqlite3'))
    p.add_argument('--port', type=int, default=3009)
    p.add_argument('--interval', type=float, default=0.65, help='Wall seconds per 4 s simulation tick')
    p.add_argument('--twin-dir', type=Path, default=Path('build/v5'))
    p.add_argument('--hall', action='store_true')
    args = p.parse_args()
    if not 0.02 <= args.interval <= 10:
        p.error('interval must be 0.02–10')
    serve(args.db, args.port, args.interval, args.twin_dir, studio=args.hall)
