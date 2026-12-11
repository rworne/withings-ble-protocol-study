#!/usr/bin/env python3
"""Linux BlueZ BS2 onboarding simulator. No payload-value logging."""
import argparse
import asyncio
import logging
import json
from pathlib import Path
import signal
import ssl
from tls_transport import TLSClient
from dbus_next import Variant, BusType, DBusError, Message
from connection_log import ConnectionLog
from dbus_next.aio import MessageBus
from dbus_next.service import ServiceInterface, method, dbus_property
from dbus_next.constants import PropertyAccess
from instance_lock import InstanceLock
from ble_lifecycle import PeerSession, AdvertisingRecovery

ROOT = '/org/local/bs2sim'
SERVICE = '00000000-0000-5749-5448-494e47530000'
LOG = logging.getLogger('bs2sim')

class Application(ServiceInterface):
    def __init__(self, objects):
        super().__init__('org.freedesktop.DBus.ObjectManager')
        self.objects = objects

    @method()
    def GetManagedObjects(self) -> 'a{oa{sa{sv}}}':
        return {path: {obj.name: obj.properties()} for path, obj in self.objects}

class Service(ServiceInterface):
    def __init__(self):
        super().__init__('org.bluez.GattService1')

    def properties(self):
        return {'UUID': Variant('s', SERVICE), 'Primary': Variant('b', True)}

    @dbus_property(access=PropertyAccess.READ)
    def UUID(self) -> 's': return SERVICE

    @dbus_property(access=PropertyAccess.READ)
    def Primary(self) -> 'b': return True

class Characteristic(ServiceInterface):
    def __init__(self, number, identity=b"", tls_factory=None, chunk=20):
        super().__init__('org.bluez.GattCharacteristic1')
        self.uuid = f'0000000{number}-0000-5749-5448-494e47530000'
        self.number = number
        self.identity = identity
        self.tls_factory = tls_factory
        self.engine = None
        self.failed = False
        self.poller = None
        self.chunk = chunk
        self.queue = asyncio.Queue()
        self.sender = None
        self.label = {5: 'TLS', 6: 'control-6', 7: 'control-7', 8: 'identity'}[number]
        self.notifying = False
        self.session = None

    def reset_session(self):
        self.notifying = False
        self.failed = False
        for task in (self.poller, self.sender):
            if task: task.cancel()
        self.poller = self.sender = None
        engine, self.engine = self.engine, None
        if engine:
            try: engine.close()
            except Exception: LOG.warning('Transport cleanup encountered an error; state discarded')
        self.queue = asyncio.Queue()
        self.emit_properties_changed({'Notifying': False})

    def bind_peer(self, options):
        if self.session:
            try: self.session.bind(options)
            except ValueError:
                raise DBusError('org.bluez.Error.NotPermitted', 'Another peer owns the current session')

    def note_protocol(self, events):
        if self.session and any(event.startswith('WPP RX ') for event in events):
            self.session.protocol_ready = True

    def flags(self):
        return {5: ['write', 'write-without-response', 'notify'],
                6: ['read'], 7: ['read', 'notify'], 8: ['read']}[self.number]

    @dbus_property(access=PropertyAccess.READ)
    def Value(self) -> 'ay': return b''

    @method()
    def ReadValue(self, options: 'a{sv}') -> 'ay':
        if self.number != 8:
            raise DBusError('org.bluez.Error.NotSupported', 'Control value not yet reproduced')
        offset = options.get('offset', Variant('q', 0)).value
        if offset > len(self.identity):
            raise DBusError('org.bluez.Error.InvalidOffset', 'Offset beyond identity')
        self.bind_peer(options)
        LOG.info('Read identity characteristic')
        return self.identity[offset:]

    async def poll_tls(self):
        try:
            while self.notifying and not self.failed:
                if self.engine and self.engine.external:
                    try:
                        output, events = self.engine.feed(b'')
                        self.note_protocol(events)
                        for event in events: LOG.info('%s', event)
                        if output: self.queue.put_nowait(output)
                        if self.engine.external and self.engine.external.closed:
                            self.failed = True
                    except (ValueError, OSError) as exc:
                        LOG.error('TLS stopped: %s', str(exc) if isinstance(exc, ValueError) else type(exc).__name__)
                        self.failed = True
                        self.engine.close()
                await asyncio.sleep(0.01)
        except asyncio.CancelledError:
            pass

    async def send_pending(self):
        try:
            while self.notifying:
                data = await self.queue.get()
                sent = 0
                for offset in range(0, len(data), self.chunk):
                    if not self.notifying: break
                    fragment = data[offset:offset+self.chunk]
                    self.emit_properties_changed({'Value': fragment})
                    sent += len(fragment)
                    await asyncio.sleep(0.015)
                LOG.info('TLS TX notification submission complete: %d/%d encrypted bytes (%d-byte fragments); controller delivery not confirmed', sent, len(data), self.chunk)
                self.queue.task_done()
        except asyncio.CancelledError:
            pass

    def properties(self):
        return {'UUID': Variant('s', self.uuid),
                'Service': Variant('o', ROOT + '/service0'),
                'Flags': Variant('as', self.flags()),
                'Notifying': Variant('b', self.notifying)}

    @dbus_property(access=PropertyAccess.READ)
    def UUID(self) -> 's': return self.uuid

    @dbus_property(access=PropertyAccess.READ)
    def Service(self) -> 'o': return ROOT + '/service0'

    @dbus_property(access=PropertyAccess.READ)
    def Flags(self) -> 'as': return self.flags()

    @dbus_property(access=PropertyAccess.READ)
    def Notifying(self) -> 'b': return self.notifying

    @method()
    def WriteValue(self, value: 'ay', options: 'a{sv}'):
        if options.get('offset', Variant('q', 0)).value:
            raise DBusError('org.bluez.Error.InvalidOffset', 'Only offset zero is supported')
        LOG.info('Received %d bytes on %s; contents omitted', len(value), self.label)
        if self.number != 5:
            raise DBusError('org.bluez.Error.NotPermitted', 'Read-only characteristic')
        if not self.notifying:
            raise DBusError('org.bluez.Error.NotReady', 'Subscribe before TLS writes')
        self.bind_peer(options)
        if self.failed:
            raise DBusError("org.bluez.Error.NotReady", "TLS failed; reconnect to start a fresh session")
        try:
            if self.engine is None: self.engine = self.tls_factory()
            output, events = self.engine.feed(bytes(value))
            self.note_protocol(events)
            for event in events: LOG.info('%s', event)
            if output:
                LOG.info('Sending %d TLS bytes in %d-byte notification fragments', len(output), self.chunk)
                self.queue.put_nowait(output)
        except (ValueError, ssl.SSLError, OSError) as exc:
            LOG.error('TLS stopped: %s (%s)', type(exc).__name__, getattr(exc, 'reason', 'invalid preamble'))
            self.failed = True
            if self.engine: self.engine.close()
            # The ATT write arrived successfully; TLS itself reports failure.
            # Returning a second ATT error obscures that with a D-Bus traceback.
            return

    @method()
    def StartNotify(self):
        if self.number not in (5, 7):
            raise DBusError("org.bluez.Error.NotSupported", "Notifications not supported")
        if self.number == 5 and (not self.notifying or self.failed):
            self.reset_session()
            if self.engine: self.engine.close()
            self.engine = None
            self.failed = False
            self.queue = asyncio.Queue()
            self.notifying = True
            self.sender = asyncio.create_task(self.send_pending())
            self.poller = asyncio.create_task(self.poll_tls())
        self.notifying = True
        self.emit_properties_changed({'Notifying': True})
        LOG.info('Subscribed to %s notifications', self.label)

    @method()
    def StopNotify(self):
        self.reset_session()
        LOG.info('Unsubscribed from %s notifications; transport state cleared', self.label)

class Advertisement(ServiceInterface):
    def __init__(self, name, manufacturer, service_data, on_release=None):
        super().__init__('org.bluez.LEAdvertisement1')
        self.local_name, self.manufacturer = name, manufacturer
        self.service_data = service_data
        self.on_release = on_release

    @dbus_property(access=PropertyAccess.READ)
    def Type(self) -> 's': return 'peripheral'

    @dbus_property(access=PropertyAccess.READ)
    def ServiceUUIDs(self) -> 'as': return [] if self.service_data else [SERVICE]

    @dbus_property(access=PropertyAccess.READ)
    def ServiceData(self) -> 'a{sv}': return self.service_data

    @dbus_property(access=PropertyAccess.READ)
    def LocalName(self) -> 's': return self.local_name

    @dbus_property(access=PropertyAccess.READ)
    def ManufacturerData(self) -> 'a{qv}': return self.manufacturer

    @method()
    def Release(self):
        if self.on_release: self.on_release()
        else: LOG.info('Advertisement released by BlueZ')

async def run(args):
    LOG.info("BS2 simulator build 21; firmware 1831; disconnect cleanup/advertising recovery; SIMULATED Wi-Fi.")
    if not hasattr(args, 'pairing_mode'): args.pairing_mode = 'reset-device'
    if not hasattr(args, 'association_key_ascii'): args.association_key_ascii = None
    from wpp import IdentityResponder
    IdentityResponder(args.identity_response_file, args.connection_reason, args.battery_percent, args.device_proof_key, args.pairing_mode, args.association_key_ascii)  # Validate before advertising.
    identity = b""
    TLSClient(args.ca, args.insecure_tls, cert=args.client_cert, key=args.client_key, identity_response=args.identity_response_file, connection_reason=args.connection_reason, battery_percent=args.battery_percent, proof_key=args.device_proof_key, pairing_mode=args.pairing_mode, association_key_ascii=args.association_key_ascii)  # Validate trust configuration before advertising.
    if not 1 <= args.chunk <= 20: raise SystemExit("Use notification chunk 1–20 for initial compatibility test")
    if not __import__('os').environ.get('OPENSSL_CONF', '').endswith('openssl-bs2.cnf'):
        LOG.warning('Use sudo sh ./run.sh for the captured-scale TLS compatibility profile')
    manufacturer = {}
    service_data = {}
    if args.advertisement_file:
        config = json.loads(Path(args.advertisement_file).read_text())
        args.name = config["name"]
        raw_service = bytes.fromhex(config["service_data_hex"])
        if len(raw_service) != 11:
            raise SystemExit("Expected the observed 11-byte BS2 service data payload")
        identity = raw_service
        service_data["0000fd77-0000-1000-8000-00805f9b34fb"] = Variant("ay", raw_service)
    if args.manufacturer_hex:
        try:
            raw = bytes.fromhex(args.manufacturer_hex)
        except ValueError:
            raise SystemExit('Manufacturer bytes must be hexadecimal')
        if len(raw) < 2 or len(raw) > 24:
            raise SystemExit('Supply 2–24 manufacturer bytes, including the two-byte company ID')
        manufacturer[int.from_bytes(raw[:2], 'little')] = Variant('ay', raw[2:])
    elif not service_data:
        LOG.warning('No manufacturer data configured: baseline discovery test only')
    import re
    if not re.fullmatch(r'hci[0-9]+', args.adapter):
        raise SystemExit('Adapter must be an hci interface name')
    bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    manager = bus.get_proxy_object('org.bluez', '/', await bus.introspect('org.bluez', '/')).get_interface('org.freedesktop.DBus.ObjectManager')
    objects = await manager.call_get_managed_objects()
    adapter = '/org/bluez/' + args.adapter
    if adapter not in objects or not all(i in objects[adapter] for i in ['org.bluez.GattManager1', 'org.bluez.LEAdvertisingManager1']):
        raise SystemExit('Adapter lacks GATT server or advertising support. Check bluetoothctl show.')
    connections = ConnectionLog(adapter)
    bus.add_message_handler(connections.message)
    for rule in ["type='signal',sender='org.bluez',interface='org.freedesktop.DBus.Properties'",
                 "type='signal',sender='org.bluez',interface='org.freedesktop.DBus.ObjectManager'"]:
        reply = await bus.call(Message(destination='org.freedesktop.DBus', path='/org/freedesktop/DBus', interface='org.freedesktop.DBus', member='AddMatch', signature='s', body=[rule]))
        if reply.error_name: raise RuntimeError('Unable to monitor Bluetooth connection signals')
    for path, interfaces in objects.items():
        if 'org.bluez.Device1' in interfaces:
            connections.properties(path, 'org.bluez.Device1', interfaces['org.bluez.Device1'])
    proxy = bus.get_proxy_object('org.bluez', adapter, await bus.introspect('org.bluez', adapter))
    props = proxy.get_interface('org.freedesktop.DBus.Properties')
    if not objects[adapter]['org.bluez.Adapter1']['Powered'].value:
        raise SystemExit('Bluetooth is off. Run sudo bluetoothctl power on, then retry.')
    service = Service()
    entries = [(ROOT + '/service0', service)] + [(ROOT + f'/service0/char{n}', Characteristic(n, identity, lambda: TLSClient(args.ca, args.insecure_tls, backend="openssl", cert=args.client_cert, key=args.client_key, identity_response=args.identity_response_file, connection_reason=args.connection_reason, battery_percent=args.battery_percent, proof_key=args.device_proof_key, pairing_mode=args.pairing_mode, association_key_ascii=args.association_key_ascii), args.chunk)) for n in [5, 7, 6, 8]]
    bus.export(ROOT, Application(entries))
    for path, obj in entries: bus.export(path, obj)
    advert_path = ROOT + '/advertisement0'
    gatt = proxy.get_interface('org.bluez.GattManager1')
    advertising = proxy.get_interface('org.bluez.LEAdvertisingManager1')
    recovery = AdvertisingRecovery(advertising, advert_path)
    bus.export(advert_path, Advertisement(args.name, manufacturer, service_data, recovery.released))
    recovery_tasks = set()
    def schedule_refresh():
        if recovery.stopping: return
        task = asyncio.create_task(recovery.refresh())
        recovery_tasks.add(task)
        task.add_done_callback(recovery_tasks.discard)
    def reset_characteristics():
        for _, obj in entries:
            if isinstance(obj, Characteristic): obj.reset_session()
        LOG.info('Connection-local TLS, proof, scan and notification state cleared')
    session = PeerSession(reset_characteristics, schedule_refresh)
    for _, obj in entries:
        if isinstance(obj, Characteristic): obj.session = session
    connections.on_disconnect = session.disconnected
    async def recover_handshake():
        peer = session.peer
        session.reset()
        if peer:
            try:
                remote = bus.get_proxy_object('org.bluez', peer, await bus.introspect('org.bluez', peer))
                await remote.get_interface('org.bluez.Device1').call_disconnect()
                LOG.info('Disconnected stalled simulator peer before a fresh handshake')
            except Exception:
                LOG.warning('Could not disconnect stalled simulator peer; close the app connection and retry')
        await recovery.refresh()
    async def monitor_session():
        while True:
            await asyncio.sleep(2)
            failed = any(isinstance(obj, Characteristic) and obj.failed for _, obj in entries)
            if failed:
                LOG.warning("Failed TLS session detected; recovering simulator peer")
                await recover_handshake()
            elif session.handshake_expired():
                LOG.warning('No WPP reached within 45 seconds of simulator access; recovering this peer only')
                await recover_handshake()
            elif not recovery.registered:
                recovery.schedule()
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in [signal.SIGINT, signal.SIGTERM]: loop.add_signal_handler(sig, stop.set)
    async def report_waiting():
        while True:
            await asyncio.sleep(20)
            connections.heartbeat()
    heartbeat = watchdog = None
    registered = advertised = False
    try:
        await gatt.call_register_application(ROOT, {})
        registered = True
        await recovery.ensure()
        if not recovery.registered: raise RuntimeError('Initial advertisement registration failed')
        advertised = True
        LOG.info('Advertising %s; FD77 service data %s; GATT registered. Ctrl-C stops.', args.name, 'configured' if service_data else 'absent')
        LOG.info('Client certificate %s; captured Identity responder %s; onboarding response set enabled; device settings are simulated.', 'loaded' if args.client_cert else 'absent', 'enabled' if args.identity_response_file else 'disabled')
        LOG.info('Device-proof signer %s; setup completion still requires a live test.', 'enabled' if args.device_proof_key else 'disabled')
        if args.pairing_mode == 'previously-associated':
            LOG.info('Previously-associated mode selected; app-challenge 0x0128 proof response enabled. No app/account pairing state is erased.')
        else:
            LOG.info('Reset-device onboarding mode; unexpected command 0x0128 receives explicit error -3. No app/account pairing state is erased.')
        heartbeat = asyncio.create_task(report_waiting())
        watchdog = asyncio.create_task(monitor_session())
        await stop.wait()
    finally:
        recovery.stopping = True
        for task in (heartbeat, watchdog):
            if task: task.cancel()
        for task in list(recovery_tasks): task.cancel()
        await asyncio.gather(*(task for task in (heartbeat, watchdog) if task), *list(recovery_tasks), return_exceptions=True)
        session.reset()
        await recovery.close()
        if registered:
            try: await gatt.call_unregister_application(ROOT)
            except DBusError: pass
        for _, obj in entries:
            if isinstance(obj, Characteristic):
                if obj.poller: obj.poller.cancel()
                if obj.sender: obj.sender.cancel()
                if obj.engine: obj.engine.close()
        bus.disconnect()
        LOG.info('Stopped; services and advertisement removed')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', help='Single private JSON file containing captured inputs, TLS material and simulator settings')
    parser.add_argument('--advertisement-file', help='Private captured BS2 advertisement JSON')
    parser.add_argument('--identity-response-file', help='Private verified direct-identity response fixture')
    parser.add_argument('--device-proof-key', help='Opt-in experimental Ed25519 proof signing key; not automatically the TLS key')
    parser.add_argument('--battery-percent', type=int, default=100, help='Simulated battery percentage (default 100)')
    parser.add_argument('--connection-reason', type=lambda x: int(x, 0), default=1, help='Firmware-format BLE connection reason (default 1)')
    parser.add_argument('--client-cert', help='Existing PEM client certificate; never bundled or logged')
    parser.add_argument('--client-key', help='Matching existing PEM private key')
    parser.add_argument('--ca', help='Trusted PEM CA for the app TLS server certificate')
    parser.add_argument('--insecure-tls', action='store_true', help='Handshake probe only: do not authenticate the app server certificate')
    parser.add_argument('--chunk', type=int, default=20)
    parser.add_argument('--adapter', default='hci0')
    parser.add_argument('--name', default='WBS15-SIM')
    parser.add_argument('--manufacturer-hex', help='Complete manufacturer field, company ID first (little endian); never a complete advertising packet')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s')
    private_config = None
    try:
        if args.config:
            from private_config import PrivateConfig
            private_config = PrivateConfig(args.config)
            private_config.apply(args)
        with InstanceLock(args.adapter):
            asyncio.run(run(args))
    except (DBusError, RuntimeError, OSError) as exc: raise SystemExit(f'Bluetooth setup failed: {exc}')
    except ValueError as exc: raise SystemExit(f'Configuration error: {exc}')
    finally:
        if private_config: private_config.close()
