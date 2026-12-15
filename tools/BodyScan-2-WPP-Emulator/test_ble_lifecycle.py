import asyncio
import io
import logging
from types import SimpleNamespace
from dbus_next import Variant, DBusError
from ble_lifecycle import PeerSession, AdvertisingRecovery
from connection_log import ConnectionLog
from simulator import Characteristic

async def main():
    emitted=[];refreshes=[]
    char=Characteristic(5, tls_factory=lambda:None)
    char.emit_properties_changed=lambda value:emitted.append(value)
    session=PeerSession(char.reset_session,lambda:refreshes.append(True))
    char.session=session
    peer='/org/bluez/hci0/dev_PRIVATE_A';other='/org/bluez/hci0/dev_PRIVATE_B'
    options={'device':Variant('o',peer)}
    session.bind(options)
    try:session.bind({'device':Variant('o',other)})
    except ValueError:pass
    else:raise AssertionError('Second peer accepted')
    assert session.handshake_expired(session.started+46)
    session.protocol_ready=True
    assert not session.handshake_expired(session.started+1000)
    class Engine:
        external=None
        closed=False
        def close(self):self.closed=True
    Characteristic.StartNotify.__wrapped__(char)
    old_sender,old_poller=char.sender,char.poller
    engine=Engine();char.engine=engine;char.failed=True
    char.queue.put_nowait(b'stale encrypted bytes')
    session.disconnected(other,1)
    assert char.engine is engine
    # Owner disconnect with no StopNotify must still clear everything.
    session.disconnected(peer,0)
    await asyncio.sleep(0)
    assert engine.closed and char.engine is None and not char.failed and not char.notifying
    assert char.queue.empty() and old_sender.done() and old_poller.done()
    assert session.peer is None and refreshes
    session.bind({'device':Variant('o',other)})
    Characteristic.StartNotify.__wrapped__(char)
    sender=char.sender
    Characteristic.StartNotify.__wrapped__(char)
    assert sender is char.sender
    char.failed=True
    Characteristic.StartNotify.__wrapped__(char)
    assert not char.failed and char.sender is not sender
    Characteristic.StopNotify.__wrapped__(char)
    await asyncio.sleep(0)
    assert not char.notifying
    log=ConnectionLog('/org/bluez/hci0',session.disconnected)
    log.properties(other,'org.bluez.Device1',{'Connected':Variant('b',True)})
    log.message(SimpleNamespace(interface='org.freedesktop.DBus.ObjectManager',member='InterfacesRemoved',body=[other,['org.bluez.Device1']]))
    assert not log.connected and session.peer is None
    class Manager:
        registered=False
        calls=0
        async def call_register_advertisement(self,path,options):
            self.calls+=1
            if self.registered: raise DBusError('org.bluez.Error.AlreadyExists','already registered')
            self.registered=True
        async def call_unregister_advertisement(self,path):self.registered=False
    manager=Manager();recovery=AdvertisingRecovery(manager,'/example/advert')
    await recovery.ensure();await recovery.ensure()
    assert manager.calls==1
    await recovery.refresh()
    assert manager.calls==2 and recovery.registered
    manager.registered=False;recovery.released()
    await recovery.pending
    assert manager.calls==3 and recovery.registered
    await recovery.close()
    recovery.released();await asyncio.sleep(0)
    assert not manager.registered and manager.calls==3
    manager=Manager();manager.registered=True
    recovery=AdvertisingRecovery(manager,'/example/advert')
    await recovery.ensure()
    assert recovery.registered  # AlreadyExists is benign.
    await recovery.close()

asyncio.run(main())
print('PASS owner disconnect without StopNotify, stale queue/TLS cleanup, retry, second-peer exclusion, initial-handshake timeout policy, device removal and advertisement recovery/shutdown')
