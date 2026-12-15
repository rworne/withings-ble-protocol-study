"""BlueZ connection-state logging without addresses, names or payloads."""
import logging
LOG = logging.getLogger('bs2sim')
class ConnectionLog:
    def __init__(self, adapter, on_disconnect=None):
        self.on_disconnect = on_disconnect
        self.adapter = adapter
        self.connected = set()
        self.ever_connected = False
        self.reported_initial = False

    def properties(self, path, interface, changed):
        if not path or not path.startswith(self.adapter + '/'): return
        if interface != 'org.bluez.Device1': return
        # Paths identify devices internally, but are never printed.
        if 'Connected' in changed:
            value = changed['Connected'].value
            if value:
                self.connected.add(path); self.ever_connected = True
                LOG.info('Bluetooth link connected; %d peer(s) currently connected on this adapter', len(self.connected))
            else:
                was_connected = path in self.connected
                self.connected.discard(path)
                if was_connected:
                    LOG.info('Bluetooth link disconnected; %d peer(s) remain', len(self.connected))
                if self.on_disconnect: self.on_disconnect(path, len(self.connected))
        if 'ServicesResolved' in changed:
            LOG.info('BlueZ peer ServicesResolved=%s (peer state, not proof of our GATT discovery)', changed['ServicesResolved'].value)

    def message(self, message):
        if message.interface == 'org.freedesktop.DBus.Properties' and message.member == 'PropertiesChanged':
            if len(message.body) == 3: self.properties(message.path, message.body[0], message.body[1])
        elif message.interface == 'org.freedesktop.DBus.ObjectManager' and message.member == 'InterfacesAdded':
            if len(message.body) == 2:
                interfaces = message.body[1]
                if 'org.bluez.Device1' in interfaces:
                    self.properties(message.body[0], 'org.bluez.Device1', interfaces['org.bluez.Device1'])
        elif message.interface == 'org.freedesktop.DBus.ObjectManager' and message.member == 'InterfacesRemoved':
            if len(message.body) == 2 and 'org.bluez.Device1' in message.body[1]:
                path = message.body[0]
                if path in self.connected:
                    self.connected.discard(path)
                    if self.on_disconnect: self.on_disconnect(path, len(self.connected))
        return False

    def heartbeat(self):
        if self.connected:
            LOG.info('Waiting: Bluetooth link present; %d peer(s). Check for identity reads, subscriptions or writes above.', len(self.connected))
        elif self.ever_connected:
            LOG.info('Waiting: no current Bluetooth link; an earlier link disconnected')
        else:
            LOG.info('Waiting: no Bluetooth connection observed since startup')
