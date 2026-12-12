"""Run one audit in a disposable process; parent enforces a wall-clock deadline."""
import asyncio
import json
import secrets
import sys
from pathlib import Path

AUDIT_TIMEOUT = 90

class WorkerError(Exception):
    pass

async def run_child(command, payload, timeout):
    proc = await asyncio.create_subprocess_exec(
        *command, stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
    )
    task = asyncio.create_task(proc.communicate(payload))
    try:
        out, _ = await asyncio.wait_for(asyncio.shield(task), timeout)
    except BaseException:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
        await asyncio.shield(task)
        raise
    if proc.returncode != 0:
        raise WorkerError('Audit worker stopped unexpectedly.')
    return out

async def execute_audit(args, root, timeout=AUDIT_TIMEOUT):
    token = secrets.token_urlsafe(32)
    path = Path(root) / (token + '.xlsx')
    complete = False
    try:
        payload = json.dumps({'args': args, 'token': token}).encode()
        if len(payload) > 65536:
            raise WorkerError('Audit request too large.')
        try:
            out = await run_child([sys.executable, '-m', 'worker_runner'], payload, timeout)
        except TimeoutError:
            raise WorkerError('Audit exceeded the execution time limit. Try a smaller export.') from None
        try:
            envelope = json.loads(out)
            if not envelope['ok']:
                raise WorkerError(envelope['error'])
            result = envelope['result']
        except (ValueError, KeyError, TypeError):
            raise WorkerError('Invalid audit worker response.') from None
        if not isinstance(result, dict) or not path.is_file():
            raise WorkerError('Audit worker did not produce a report.')
        complete = True
        return result
    finally:
        if not complete:
            path.unlink(missing_ok=True)

def main():
    from audit import AuditError
    from server import run
    try:
        payload = json.loads(sys.stdin.buffer.read(65537))
        result = run(payload['args'], token=payload['token'])
        print(json.dumps({'ok': True, 'result': result}, allow_nan=False))
    except AuditError as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}))
    except Exception:
        print(json.dumps({'ok': False, 'error': 'Audit could not complete safely. Check the export or contact the administrator.'}))

if __name__ == '__main__':
    main()
