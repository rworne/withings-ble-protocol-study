"""Connection-local cleanup and advertising recovery; never log peer identities."""
import asyncio
import logging
import time
LOG = logging.getLogger('bs2sim')

class PeerSession:
    def __init__(self, reset, recover):
        self.peer = None
        self.started = None
        self.protocol_ready = False
        self.reset_callback = reset
        self.recover_callback = recover

    def bind(self, options):
        value = options.get('device')
        peer = getattr(value, 'value', value)
        if peer and self.peer and peer != self.peer:
            raise ValueError('A different peer already owns this simulator session')
        if peer and self.peer is None:
            self.peer = peer
            self.started = time.monotonic()
            self.protocol_ready = False

    def reset(self):
        self.peer = self.started = None
        self.protocol_ready = False
        self.reset_callback()

    def disconnected(self, peer, remaining=0):
        if peer == self.peer or (self.peer is None and remaining == 0):
            self.reset()
            self.recover_callback()

    def handshake_expired(self, now=None):
        now = time.monotonic() if now is None else now
        return self.peer is not None and not self.protocol_ready and self.started is not None and now-self.started > 45

class AdvertisingRecovery:
    def __init__(self, manager, path):
        self.manager, self.path = manager, path
        self.registered = False
        self.stopping = False
        self.lock = asyncio.Lock()
        self.pending = None

    async def ensure(self):
        async with self.lock:
            if self.stopping or self.registered:
                return
            try:
                await self.manager.call_register_advertisement(self.path, {})
            except Exception as exc:
                if getattr(exc, 'type', '') != 'org.bluez.Error.AlreadyExists':
                    LOG.warning('Advertising registration failed (%s); recovery will retry', type(exc).__name__)
                    return
            self.registered = True
            LOG.info('Simulator advertising registered')

    def schedule(self):
        if not self.stopping and (self.pending is None or self.pending.done()):
            self.pending = asyncio.create_task(self.ensure())

    def released(self):
        self.registered = False
        LOG.info('BlueZ released simulator advertisement')
        self.schedule()

    async def refresh(self):
        async with self.lock:
            if self.stopping:
                return
            if self.registered:
                try: await self.manager.call_unregister_advertisement(self.path)
                except Exception: pass
            self.registered = False
        await self.ensure()

    async def close(self):
        self.stopping = True
        if self.pending and not self.pending.done():
            self.pending.cancel()
            await asyncio.gather(self.pending, return_exceptions=True)
        async with self.lock:
            if self.registered:
                try: await self.manager.call_unregister_advertisement(self.path)
                except Exception: pass
            self.registered = False
