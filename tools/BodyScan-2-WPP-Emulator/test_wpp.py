import struct
from wpp import WPPDecoder,TLSObserver
private=b'never-print-this'
payload=struct.pack('>HH',0x122,len(private))+private
frame=struct.pack('>BHH',1,0x128,len(payload))+payload
p=WPPDecoder();assert p.feed(frame[:4])==[]
e=p.feed(frame[4:]+b'\x01\x01\x05\x00\x00')
assert any('0x0128' in s for s in e) and any('0x0105' in s for s in e)
assert all(private.decode() not in s for s in e)
t=TLSObserver('RX');assert not t.feed(b'\x15\x03')
assert 'decode_error' in t.feed(b'\x03\x00\x02\x02\x32')[0]
assert 'close_notify' in t.feed(b'\x15\x03\x03\x00\x02\x01\x00')[0]
assert 'certificate_required' in t.feed(b'\x15\x03\x03\x00\x02\x02\x74')[0]
try:WPPDecoder().feed(b'\x02\x01\x01\x00\x00')
except ValueError:pass
else:raise AssertionError()
print('PASS fragmented/coalesced WPP, TLV metadata, redaction, TLS alert decoding, bad version')

from wpp import IdentityResponder
assert IdentityResponder().reply(0x0111,b'') == bytes.fromhex('0101110006011800020001')
assert IdentityResponder(connection_reason=9).reply(0x0111,b'') == bytes.fromhex('0101110006011800020009')
assert IdentityResponder().reply(0x0111,b'unexpected') is None
assert IdentityResponder().reply(0x09b2,b'') is None
print('PASS firmware-format connection reason response, override and unsupported request handling')

assert IdentityResponder().reply(0x0105,b'') == bytes.fromhex('0101050006010700020064')
assert IdentityResponder(battery_percent=50).reply(0x0105,b'') == bytes.fromhex('0101050006010700020032')
assert IdentityResponder().reply(0x0105,b'x') is None
print('PASS battery response format, simulated level override, invalid request handling')

# Secure-update negotiation must match firmware framing and keep fresh state.
r = IdentityResponder()
a = r.reply(0x09c1, b'')
assert len(a) == 47 and a[:5] == bytes.fromhex('0109c1002a')
assert a[5:10] == bytes.fromhex('0961000101')
assert a[10:15] == bytes.fromhex('09d3002120')
assert len(a[15:]) == 32 and a[15:] == r.update_challenge
previous = r.update_challenge
assert r.reply(0x09c1, b'bad') is None and r.update_challenge == previous
b = r.reply(0x09c1, b'')
assert a != b and b[15:] == r.update_challenge
try: r.reply(0x09c2, b'')
except ValueError: pass
else: raise AssertionError('Malformed approval accepted')
log = '\n'.join(WPPDecoder().feed(a))
assert '0x0961, 1 bytes' in log and '0x09D3, 33 bytes' in log
assert r.update_challenge.hex() not in log
print('PASS secure-update framing, fresh challenge, state, malformed request and redacted logs')

from openssl_transport import OpenSSLClient
transport = OpenSSLClient.__new__(OpenSSLClient)
transport.responder = IdentityResponder()
transport.writes = bytearray()
events = transport.on_wpp_frame(0x09c1, b'')
assert len(transport.writes) == 47
assert '47 bytes' in events[0] and 'secure-update negotiation' in events[0]
assert transport.responder.update_challenge.hex() not in events[0]
print('PASS OpenSSL transport queues negotiation and redacts challenge')

import json
import tempfile
from pathlib import Path
from firmware_approval import identity_mac
with tempfile.TemporaryDirectory() as directory:
    # Synthetic identity only, including bootloader 6 and old firmware 1781.
    value = b'\0'*4 + b'\x0bBody Scan 2' + b'\x1102:00:00:00:00:01' + b'\0'
    value += bytes.fromhex('00ffffff') + b'\x08EXAMPLE1'
    value += struct.pack('>III', 6, 1781, 0x00ffffff)
    frame = bytes.fromhex('01010100450101003c') + value + bytes.fromhex('012c000100')
    assert len(frame) == 74
    path = Path(directory)/'identity.json'
    path.write_text(json.dumps({'identity_response_hex':frame.hex()}))
    reply = IdentityResponder(path).reply(0x0101, b'')
    assert reply[:61] == frame[:61] and reply[65:] == frame[65:]
    assert struct.unpack_from('>I', reply, 61)[0] == 1831
    assert struct.unpack_from('>I', reply, 57)[0] == 6
    assert identity_mac(reply) == identity_mac(frame)
    assert json.loads(path.read_text())['identity_response_hex'] == frame.hex()
print('PASS reports firmware 1831 while preserving bootloader, identity, framing and private input file')

r = IdentityResponder()
assert r.reply(0x0104, b'') == bytes.fromhex('0101040000')
assert r.reply(0x0104, b'bad') is None
transport = OpenSSLClient.__new__(OpenSSLClient)
transport.responder = r
transport.writes = bytearray()
events = transport.on_wpp_frame(0x0104, b'')
assert transport.writes == bytes.fromhex('0101040000')
assert '5 bytes' in events[0] and 'simulated volatile Wi-Fi settings' in events[0]
assert 'Wi-Fi settings query' in WPPDecoder().feed(bytes(transport.writes))[0]
print('PASS missing Wi-Fi settings response, malformed request, transport and diagnostic label')

r=IdentityResponder()
assert r.reply(0x0128,b'anything')==bytes.fromhex('010100000a011000060128fffffffd')
transport=OpenSSLClient.__new__(OpenSSLClient);transport.responder=r;transport.writes=bytearray()
events = transport.on_wpp_frame(0x0128,b'')
assert 'explicit error -3' in events[0]
assert transport.writes == bytes.fromhex('010100000a011000060128fffffffd')
print('PASS explicit unsupported existing-association response without fake authentication')
