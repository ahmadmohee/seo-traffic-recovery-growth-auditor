import unittest
from rate_guard import TokenBucket, RateGuard

class Clock:
    def __init__(self): self.now = 0.0
    def __call__(self): return self.now

class BucketTests(unittest.TestCase):
    def test_burst_and_refill(self):
        c = Clock(); b = TokenBucket(6, 2, c)
        self.assertEqual([b.take(), b.take(), b.take()], [0, 0, 10])
        c.now = 5; self.assertEqual(b.take(), 5)
        c.now = 10; self.assertEqual(b.take(), 0)
        self.assertEqual(b.take(), 10)
    def test_idle_capacity_bounded(self):
        c = Clock(); b = TokenBucket(60, 3, c)
        c.now = 10000
        self.assertEqual([b.take() for _ in range(4)], [0, 0, 0, 1])

class GuardTests(unittest.IsolatedAsyncioTestCase):
    async def test_route_buckets_and_retry_header(self):
        c = Clock()
        async def backend(scope, receive, send):
            await send({'type':'http.response.start','status':200,'headers':[]})
            await send({'type':'http.response.body','body':b'ok'})
        guard = RateGuard(backend, c)
        async def request(path, method='GET'):
            out=[]
            async def send(msg): out.append(msg)
            async def receive(): raise AssertionError('No body read expected')
            await guard({'type':'http','path':path,'method':method},receive,send)
            return out
        for _ in range(15): self.assertEqual((await request('/mcp','POST'))[0]['status'],200)
        out = await request('/mcp','POST')
        self.assertEqual(out[0]['status'],429)
        self.assertEqual(dict(out[0]['headers'])[b'retry-after'],b'1')
        self.assertEqual((await request('/health'))[0]['status'],200)
        for _ in range(8): self.assertEqual((await request('/reports/abc'))[0]['status'],200)
        out=await request('/reports/abc','HEAD')
        self.assertEqual(out[0]['status'],429)
        self.assertEqual(out[1]['body'],b'')
        c.now=1
        self.assertEqual((await request('/mcp'))[0]['status'],200)
    async def test_lifespan_passthrough(self):
        calls=[]
        async def backend(scope, receive, send): calls.append(scope['type'])
        await RateGuard(backend)({'type':'lifespan'},None,None)
        self.assertEqual(calls,['lifespan'])
