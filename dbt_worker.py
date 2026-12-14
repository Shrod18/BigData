"""One dbt worker per project; publish dashboard cache only after successful build/export."""
import argparse
import fcntl
import json
import os
import signal
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
DBT = PROJECT / '.venv-dbt/bin/dbt'
DBT_PROJECT = PROJECT / 'dbt_bigdata'
STATE = Path.home() / '.local/state/bigdata'
CACHE = STATE / 'dashboard_cache'
STATUS = CACHE / 'dbt_status.json'
DATA = CACHE / 'dbt_data.json'
REQUEST = STATE / 'dbt.request'
PID = STATE / 'dbt-worker.pid'
LOG = STATE / 'dbt-worker.log'
STOP = False
CHILD = None


def now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, obj):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False), encoding='utf-8')
    tmp.replace(path)


def read_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def running_pid():
    try:
        pid = int(PID.read_text())
        args = Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
        if str(PROJECT / 'dbt_worker.py').encode() in args and (b'--loop' in args or b'--once' in args):
            return pid
    except (OSError, ValueError):
        pass
    return None


def terminate_child():
    if CHILD is not None:
        try:
            os.killpg(CHILD.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            CHILD.wait(timeout=15)
        except subprocess.TimeoutExpired:
            pass
        # Also terminate remaining Spark JVM descendants in this process group.
        try:
            os.killpg(CHILD.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        CHILD.wait()


def on_stop(*_):
    global STOP
    STOP = True
    if CHILD is not None:
        try:
            os.killpg(CHILD.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass


def command(args, env):
    global CHILD
    if STOP:
        raise RuntimeError('Arrêt demandé')
    # Separate process group includes the Spark JVM. No output accumulated in RAM.
    output = STATE / 'dbt-command.tmp'
    with output.open('w') as stream:
        CHILD = subprocess.Popen([str(DBT), '--no-use-colors', '--log-format', 'text', *args], cwd=DBT_PROJECT,
                                 env=env, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
        while CHILD.poll() is None and not STOP:
            time.sleep(0.5)
        if STOP:
            terminate_child()
        code = CHILD.wait()
        CHILD = None
    # Keep a bounded diagnostic log, omit the potentially large export payload.
    marker = None
    from collections import deque
    tail = deque(maxlen=400)
    with output.open(errors='replace') as stream:
        for line in stream:
            if 'DBT_DASHBOARD_JSON:' in line:
                marker = line.split('DBT_DASHBOARD_JSON:', 1)[1].strip()
            else:
                tail.append(line[-4000:])
    with LOG.open('a') as stream:
        stream.write(f'\n[{now()}] {args}\n' + ''.join(tail))
    output.unlink(missing_ok=True)
    if STOP or code:
        raise RuntimeError(f'{args[0]} interrompu ou en erreur (code {code})')
    return marker


def available_mb():
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'):
            return int(line.split()[1]) // 1024
    return 0


def batch_active():
    try:
        pid = int((STATE / 'spark-export.pid').read_text())
        return b'spark_dashboard_export.py' in Path(f'/proc/{pid}/cmdline').read_bytes()
    except (OSError, ValueError):
        return False


def run_build(min_ram):
    status = {'started_at': now(), 'status': 'running'}
    if available_mb() < min_ram or batch_active():
        write_json(STATUS, {**status, 'status': 'deferred', 'message': 'RAM disponible insuffisante ou export Spark actif. Réessayer après libération des ressources.', 'available_mb': available_mb()})
        return False
    write_json(STATUS, status)
    LOG.write_text('')
    env = os.environ.copy()
    java = '/usr/lib/jvm/java-17-openjdk-amd64'
    env.update(JAVA_HOME=java, PATH=f'{java}/bin:{PROJECT}/.venv-dbt/bin:' + env.get('PATH',''),
               SPARK_LOCAL_IP='127.0.0.1', SPARK_LOCAL_HOSTNAME='localhost',
               PYSPARK_SUBMIT_ARGS='--driver-memory 1g pyspark-shell', VIRTUAL_ENV=str(PROJECT / '.venv-dbt'),
               PYSPARK_PYTHON=str(PROJECT / '.venv-dbt/bin/python'))
    env.pop('PYTHONHOME', None)
    try:
        command(['build', '--threads', '1'], env)
        results = read_json(DBT_PROJECT / 'target/run_results.json')
        manifest = read_json(DBT_PROJECT / 'target/manifest.json')
        marker = command(['run-operation', 'export_dashboard'], env)
        tables = json.loads(marker) if marker else None
        if not isinstance(tables, dict) or set(tables) != {'dim_sessions', 'mart_opencode_daily_activity'}:
            raise RuntimeError('Export dbt incomplet : cache précédent conservé')
        nodes = {**manifest.get('sources', {}), **manifest.get('nodes', {})}
        lineage = [{'name': node.get('name'), 'kind': node.get('resource_type'),
                    'parents': [nodes.get(p, {}).get('name', p) for p in node.get('depends_on', {}).get('nodes', [])]}
                   for node in nodes.values() if node.get('resource_type') in ('model', 'source')]
        tests = [{'name': nodes.get(r.get('unique_id'), {}).get('name', r.get('unique_id')), 'kind': nodes.get(r.get('unique_id'), {}).get('resource_type'), 'status': r.get('status'), 'seconds': r.get('execution_time')} for r in results.get('results', [])]
        write_json(DATA, {'generated_at': now(), 'tables': tables, 'results': tests, 'lineage': lineage})
        write_json(STATUS, {**status, 'status': 'success', 'finished_at': now()})
        return True
    except Exception as exc:
        write_json(STATUS, {**status, 'status': 'stopped' if STOP else 'error', 'message': str(exc), 'finished_at': now()})
        return False


def main():
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--loop', action='store_true')
    mode.add_argument('--once', action='store_true')
    mode.add_argument('--stop', action='store_true')
    p.add_argument('--interval', type=int, default=3600, help='0 = manual only')
    p.add_argument('--min-ram', type=int, default=1500)
    args = p.parse_args()
    STATE.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    if args.stop:
        pid = running_pid()
        if pid:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                return 0
            for _ in range(50):
                if running_pid() is None:
                    return 0
                time.sleep(0.5)
            return 1
        return 0
    if args.interval < 0 or args.min_ram < 0:
        p.error('interval/min-ram doivent être positifs ou nuls')
    with (STATE / 'dbt-worker.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('Worker dbt déjà actif. Utiliser le dashboard pour demander un build.')
            return 1
        PID.write_text(str(os.getpid()))
        signal.signal(signal.SIGTERM, on_stop)
        signal.signal(signal.SIGINT, on_stop)
        try:
            if args.once:
                return 0 if run_build(args.min_ram) else 1
            due = time.monotonic() + 120
            while not STOP:
                requested = REQUEST.exists()
                if requested or (args.interval and time.monotonic() >= due):
                    REQUEST.unlink(missing_ok=True)
                    run_build(args.min_ram)
                    due = time.monotonic() + max(args.interval, 60)
                for _ in range(5):
                    if STOP:
                        break
                    time.sleep(1)
            return 0
        finally:
            terminate_child()
            PID.unlink(missing_ok=True)
            REQUEST.unlink(missing_ok=True)


if __name__ == '__main__':
    raise SystemExit(main())
