import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from worker_runner import run_child

class WorkerTests(unittest.IsolatedAsyncioTestCase):
    async def test_child_success(self):
        out = await run_child([sys.executable, '-c', 'import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())'], b'hello', 10)
        self.assertEqual(out, b'hello')

    async def test_child_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            pidfile = Path(d) / 'pid'
            code = 'import os,time,pathlib; pathlib.Path(%r).write_text(str(os.getpid())); time.sleep(60)' % str(pidfile)
            with self.assertRaises(TimeoutError):
                await run_child([sys.executable, '-c', code], b'', 3)
            pid = int(pidfile.read_text())
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)

    async def test_child_cancel(self):
        with tempfile.TemporaryDirectory() as d:
            pidfile = Path(d) / 'pid'
            code = 'import os,time,pathlib; pathlib.Path(%r).write_text(str(os.getpid())); time.sleep(60)' % str(pidfile)
            task = asyncio.create_task(run_child([sys.executable, '-c', code], b'', 30))
            try:
                for _ in range(100):
                    if pidfile.exists() and pidfile.read_text(): break
                    await asyncio.sleep(.05)
                pid = int(pidfile.read_text())
            finally:
                task.cancel()
                with self.assertRaises(asyncio.CancelledError): await task
            with self.assertRaises(ProcessLookupError): os.kill(pid, 0)
