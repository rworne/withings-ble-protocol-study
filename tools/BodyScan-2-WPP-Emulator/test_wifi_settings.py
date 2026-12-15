import struct
from wifi_settings import SimulatedWiFi, frame, tlv, fields
from wpp import IdentityResponder, WPPDecoder
from openssl_transport import OpenSSLClient
r=SimulatedWiFi()
assert r.reply(0x0104,b'')==frame(0x0104)
country=tlv(0x0108,b'\0\xff\x02US')
assert r.reply(0x0108,country)==frame(0x0108,tlv(0x0108,b'\0\0\x02US'))
assert r.reply(0x0108,tlv(0x0108,b'\x01\0\0'))==frame(0x0108,tlv(0x0108,b'\x01\0\x02US'))
ssid=b'Example';password=b'not-a-real-password'
credentials=tlv(0x0104,bytes([len(ssid)])+ssid+bytes([len(password)])+password)
response=r.reply(0x0103,credentials)
assert len(response)==34
items=fields(response[5:])
assert set(items)=={0x0106,0x010a}
assert len(items[0x0106])==14 and bytes(items[0x0106][:3])==b'\0'*3
assert bytes(items[0x010a])==bytes.fromhex('06020000000001')
assert r.ssid==ssid and password not in repr(vars(r)).encode()
assert r.reply(0x0104,b'')==frame(0x0104,tlv(0x0104,b'\x07Example\0'))
assert password not in response
for bad in [b'',credentials[:-1],credentials+credentials,tlv(0x0104,b'\x40x')]:
 try:r.reply(0x0103,bad)
 except ValueError:pass
 else:raise AssertionError('Malformed credentials accepted')
for bad in [tlv(0x0108,b'\0\0\x04TEST'),tlv(0x0108,b'\x03\0\0')]:
 try:r.reply(0x0108,bad)
 except ValueError:pass
 else:raise AssertionError('Malformed country accepted')
transport=OpenSSLClient.__new__(OpenSSLClient);transport.responder=IdentityResponder();transport.writes=bytearray()
logs=transport.on_wpp_frame(0x0103,credentials)
assert 'SIMULATED' in logs[0] and 'password not retained' in logs[0]
assert 'Example' not in '\n'.join(logs) and password.decode() not in '\n'.join(logs)
assert transport.writes==response
print('PASS simulated country/set/get, join structure, malformed requests, volatile SSID only and redacted logs')

assert r.reply(0x011a, tlv(0x0121,b'\x02en')) == bytes.fromhex('01011a000401000000')
assert r.locale == b'en'
control = tlv(0x010d,bytes.fromhex('000000000000')) + tlv(0x010e,b'\x01')
assert r.reply(0x0109,control) == bytes.fromhex('0101090000')
assert r.enabled and r.interface_settings == b'\0'*6
assert r.reply(0x0109,tlv(0x010e,b'\0')) == bytes.fromhex('0101090000')
assert not r.enabled and r.ssid is None
for cmd,bad in [(0x011a,tlv(0x0121,b'\x03en')),(0x0109,tlv(0x010e,b'\x02')),(0x0109,tlv(0x010d,b'x'))]:
 try:r.reply(cmd,bad)
 except ValueError:pass
 else:raise AssertionError('Malformed settings accepted')
for cmd,request in [(0x011a,tlv(0x0121,b'\x02en')),(0x0109,control)]:
 transport.writes.clear()
 log=transport.on_wpp_frame(cmd,request)
 assert log and 'WPP TX queued' in log[0] and transport.writes
print('PASS language completion marker, header-only interface ack, simulated state, malformed input and transport dispatch')
