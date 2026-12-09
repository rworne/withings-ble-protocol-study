import ssl
import struct
import sys
from tls_transport import TLSClient

def preamble():
    context = b'account:synthetic'
    payload = b'\x09\x61\x00\x01\x01' + struct.pack('>HHB', 0x0207, len(context)+1, len(context)) + context
    wpp = b'\x01\x09\xbf' + struct.pack('>H',len(payload)) + payload
    return b'\x16\x03\x03' + struct.pack('>H',len(wpp)) + wpp

client = TLSClient(insecure=True)
p = preamble()
assert client.feed(p[:3]) == (b'', [])
hello, events = client.feed(p[3:])
assert hello[0] == 22 and events
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.minimum_version = ssl.TLSVersion.TLSv1_3
ctx.load_cert_chain(sys.argv[1], sys.argv[2])
rx, tx = ssl.MemoryBIO(), ssl.MemoryBIO()
server = ctx.wrap_bio(rx,tx,server_side=True)
rx.write(hello)
server_done = False
for _ in range(20):
    try: server.do_handshake(); server_done=True
    except ssl.SSLWantReadError: pass
    output = tx.read()
    for offset in range(0,len(output),20):
        reply, events = client.feed(output[offset:offset+20])
        if reply: rx.write(reply)
    if client.complete and server_done: break
assert client.complete and server_done
server.write(b'private synthetic WPP data')
reply, events = client.feed(tx.read())
assert any('plaintext bytes' in e for e in events)
assert all('private synthetic' not in e for e in events)
for invalid in [b'\x00\x03\x03\x00\x00', b'\x16\x03\x03\xff\xff']:
    try: TLSClient(insecure=True).feed(invalid)
    except ValueError: pass
    else: raise AssertionError('Invalid preamble accepted')
print('PASS fragmented preamble, TLS 1.3 handshake, fragmented TLS input, plaintext redaction, malformed input')
