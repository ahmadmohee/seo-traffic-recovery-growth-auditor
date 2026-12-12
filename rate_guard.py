"""Constant-memory, process-wide request admission for a single ASGI worker."""
import math
import time

class TokenBucket:
    def __init__(self, per_minute, burst, clock=time.monotonic):
        self.rate = per_minute / 60.0
        self.burst = float(burst)
        self.tokens = self.burst
        self.clock = clock
        self.last = clock()

    def take(self):
        now = self.clock()
        self.tokens = min(self.burst, self.tokens + max(0.0, now - self.last) * self.rate)
        self.last = now
        if self.tokens >= 1:
            self.tokens -= 1
            return 0
        return max(1, math.ceil((1 - self.tokens) / self.rate))

class RateGuard:
    def __init__(self, app, clock=time.monotonic):
        self.app = app
        self.mcp = TokenBucket(60, 15, clock)
        self.reports = TokenBucket(30, 8, clock)
        self.health = TokenBucket(60, 10, clock)

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        path = scope.get('path', '')
        bucket = self.health if path == '/health' else self.reports if path.startswith('/reports/') else self.mcp
        delay = bucket.take()
        if not delay:
            return await self.app(scope, receive, send)
        body = b'Too many requests. Retry later.'
        await send({'type': 'http.response.start', 'status': 429, 'headers': [(b'content-type', b'text/plain; charset=utf-8'), (b'content-length', str(len(body)).encode()), (b'retry-after', str(delay).encode()), (b'cache-control', b'no-store')]})
        await send({'type': 'http.response.body', 'body': b'' if scope.get('method') == 'HEAD' else body})
