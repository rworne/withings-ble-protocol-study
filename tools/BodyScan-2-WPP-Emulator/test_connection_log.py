import io,logging
from types import SimpleNamespace
from dbus_next import Variant
from connection_log import ConnectionLog
buffer=io.StringIO();logger=logging.getLogger('bs2sim');logger.setLevel(logging.INFO);handler=logging.StreamHandler(buffer);logger.addHandler(handler)
c=ConnectionLog('/org/bluez/hci0');path='/org/bluez/hci0/dev_PRIVATE'
c.message(SimpleNamespace(interface='org.freedesktop.DBus.Properties',member='PropertiesChanged',path=path,body=['org.bluez.Device1',{'Connected':Variant('b',True)},[]]))
assert c.connected=={path}
c.heartbeat()
c.properties(path,'org.bluez.Device1',{'Connected':Variant('b',False)})
assert not c.connected and c.ever_connected
c.heartbeat()
assert 'PRIVATE' not in buffer.getvalue()
assert 'link connected' in buffer.getvalue() and 'link disconnected' in buffer.getvalue()
print('PASS connection tracking, disconnection tracking, heartbeat and identifier redaction')
