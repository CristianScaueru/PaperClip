"""Single-owner SQLite store. No normal-start path creates a database."""
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import time
import uuid

from .telemetry import Telemetry


class Problem(Exception):
    def __init__(self, status, code, detail, errors=None):
        self.status, self.code, self.detail, self.errors = status, code, detail, errors
        super().__init__(detail)


def storage_error(exc):
    code = getattr(exc, 'sqlite_errorcode', 0) & 255
    if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
        return Problem(503, 'database_busy', 'Database busy. Retry after recovery.')
    if code == sqlite3.SQLITE_FULL:
        return Problem(507, 'storage_full', 'Storage is full. Contact the operator.')
    return Problem(503, 'storage_unavailable', 'Storage unavailable. Contact the operator.')


SCHEMA = [
    'CREATE TABLE metadata (id TEXT PRIMARY KEY)',
    'CREATE TABLE health (id INTEGER PRIMARY KEY CHECK(id=1), value INTEGER NOT NULL)',
    '''CREATE TABLE folders (id TEXT PRIMARY KEY, name TEXT NOT NULL,
       folded TEXT NOT NULL UNIQUE, revision INTEGER NOT NULL,
       createdAt TEXT NOT NULL, updatedAt TEXT NOT NULL)''',
    '''CREATE TABLE notes (id TEXT PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL,
       folderId TEXT REFERENCES folders(id), revision INTEGER NOT NULL,
       createdAt TEXT NOT NULL, updatedAt TEXT NOT NULL,
       titleFold TEXT NOT NULL, contentFold TEXT NOT NULL)''',
    'CREATE INDEX notes_created ON notes(createdAt, id)',
    'CREATE INDEX notes_updated ON notes(updatedAt DESC, id)',
    'CREATE INDEX notes_folder ON notes(folderId, updatedAt DESC, id)',
    '''CREATE TABLE replays (scope TEXT NOT NULL, key TEXT NOT NULL, payload TEXT NOT NULL,
       response TEXT NOT NULL, created REAL NOT NULL, PRIMARY KEY(scope, key))''',
]


class Store:
    def __init__(self, directory, telemetry=None):
        self.directory = Path(directory).resolve()
        self.path = self.directory / 'paperclip.sqlite3'
        self.marker = self.directory / 'initialized.json'
        self.lock = None
        self.telemetry = telemetry or Telemetry.disabled()

    def acquire(self):
        if not self.directory.is_dir():
            raise RuntimeError('Data directory missing; provision it explicitly.')
        self.lock = open(self.directory / 'owner.lock', 'a+')
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.lock.close()
            self.lock = None
            raise RuntimeError('Another instance owns this data directory.') from None

    def close(self):
        if self.lock:
            self.lock.close()
            self.lock = None

    def connect(self, timeout=0.6):
        # mode=rw is essential: missing retained storage must never create a new DB.
        conn = sqlite3.connect(self.path.as_uri() + '?mode=rw', uri=True,
                               isolation_level=None, timeout=timeout)
        try:
            conn.row_factory = sqlite3.Row
            conn.execute('PRAGMA foreign_keys=ON')
            conn.execute('PRAGMA synchronous=FULL')
            if conn.execute('PRAGMA journal_mode').fetchone()[0] != 'wal':
                raise RuntimeError('Expected WAL database.')
            if conn.execute('PRAGMA synchronous').fetchone()[0] != 2:
                raise RuntimeError('FULL synchronization unavailable.')
            return conn
        except BaseException:
            conn.close()
            raise

    def initialize(self):
        self.acquire()
        try:
            if any(p.name != 'owner.lock' for p in self.directory.iterdir()):
                raise RuntimeError('Initialization requires an empty directory. Existing files preserved.')
            identity = str(uuid.uuid4())
            conn = sqlite3.connect(self.path, isolation_level=None)
            try:
                conn.execute('PRAGMA journal_mode=WAL')
                conn.execute('PRAGMA synchronous=FULL')
                conn.execute('BEGIN IMMEDIATE')
                for statement in SCHEMA:
                    conn.execute(statement)
                conn.execute('INSERT INTO metadata VALUES (?)', (identity,))
                conn.execute('INSERT INTO health VALUES (1,0)')
                conn.execute('PRAGMA user_version=1')
                conn.execute('COMMIT')
            finally:
                conn.close()
            with self.marker.open('x') as handle:
                json.dump({'storeId': identity, 'schema': 1}, handle)
                handle.flush()
                os.fsync(handle.fileno())
            fd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            self.close()

    def start(self):
        self.acquire()
        try:
            if not self.marker.is_file() or not self.path.is_file():
                raise RuntimeError('Initialized database or marker missing; restore the original volume. No data created.')
            marker = json.loads(self.marker.read_text())
            conn = self.connect()
            try:
                if conn.execute('PRAGMA user_version').fetchone()[0] != 1:
                    raise RuntimeError('Unsupported database schema; no migration performed.')
                if conn.execute('SELECT id FROM metadata').fetchone()[0] != marker['storeId']:
                    raise RuntimeError('Database identity does not match initialization marker.')
                if conn.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                    raise RuntimeError('Database integrity check failed; preserve storage for diagnosis.')
            finally:
                conn.close()
            self.probe()
        except BaseException:
            self.close()
            raise

    def read(self, operation):
        with self.telemetry.transaction('read') as tx:
            conn = None
            try:
                tx.attempt()
                conn = self.connect()
                conn.execute('BEGIN')
                return operation(conn)
            except sqlite3.Error as exc:
                problem = storage_error(exc)
                tx.failed(problem.code)
                raise problem from None
            finally:
                if conn:
                    conn.close()

    def write(self, operation, budget=5.0, attempts=3, kind='write'):
        deadline = time.monotonic() + budget
        with self.telemetry.transaction(kind) as tx:
            for attempt in range(attempts):
                conn = None
                committing = False
                tx.attempt()
                try:
                    conn = self.connect(timeout=min(0.6, max(0.01, deadline-time.monotonic())))
                    conn.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
                    conn.execute('BEGIN IMMEDIATE')
                    result = operation(conn)
                    if time.monotonic() >= deadline:
                        raise Problem(503, 'temporarily_unavailable', 'Mutation deadline exceeded.')
                    committing = True
                    conn.execute('COMMIT')
                    return result  # Only a successful COMMIT may acknowledge a mutation.
                except sqlite3.Error as exc:
                    if committing:
                        problem = storage_error(exc)
                        tx.failed(problem.code)
                        if problem.code == 'storage_full':
                            # Disk full at COMMIT: SQLite could not complete the write, so the
                            # transaction is not durable and nothing was acknowledged. Report 507.
                            raise problem from None
                        # Any other COMMIT failure is ambiguous: it may have reached disk. Never
                        # retry, never report retryable busy, and never imply rollback.
                        raise Problem(503, 'storage_unavailable',
                                      'Commit outcome unknown. Reconcile with GET before retrying.') from None
                    rolled_back = False
                    if conn:
                        conn.set_progress_handler(None, 0)
                        try:
                            if conn.in_transaction:
                                conn.execute('ROLLBACK')
                            rolled_back = True
                        except sqlite3.Error:
                            # Rollback failure is not evidence of absence: mark storage unhealthy.
                            tx.failed('rollback_failed')
                            raise Problem(503, 'storage_unavailable',
                                          'Rollback failed; storage unavailable. Contact the operator.') from None
                    problem = storage_error(exc)
                    tx.failed(problem.code)
                    if (not committing and rolled_back and problem.code == 'database_busy'
                            and attempt + 1 < attempts and time.monotonic()+0.1 < deadline):
                        time.sleep(0.05)
                        continue
                    raise problem from None
                finally:
                    if conn:
                        conn.close()  # rolls back any noncommitted application failure
            raise Problem(503, 'database_busy', 'Database busy.')

    def probe(self):
        def probe(conn):
            conn.execute('SELECT id FROM metadata').fetchone()
            conn.execute('UPDATE health SET value=value+1 WHERE id=1')
        self.write(probe, budget=1, attempts=1, kind='probe')
