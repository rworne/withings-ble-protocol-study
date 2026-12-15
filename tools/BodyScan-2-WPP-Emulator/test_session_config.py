import json
import struct
from session_config import SessionConfiguration
from wpp import IdentityResponder
from openssl_transport import OpenSSLClient

def chunk(data):return struct.pack('>HHB',0x0112,len(data)+1,len(data))+data
completion=bytes.fromhex('01000000')
data=json.dumps({'status':0,'body':{'sessionid':'synthetic-private-value','users':[{'name':'Example'}]}},ensure_ascii=False).encode()
s=SessionConfiguration()
for i in range(0,len(data),17):assert s.reply(chunk(data[i:i+17])) is None
assert s.reply(completion)==bytes.fromhex('01010d0000')
assert s.document['body']['sessionid']=='synthetic-private-value' and not s.buffer
transport=OpenSSLClient.__new__(OpenSSLClient);transport.responder=IdentityResponder();transport.writes=bytearray()
logs=transport.on_wpp_frame(0x010d,chunk(data))
assert 'buffered' in logs[0] and not transport.writes
logs+=transport.on_wpp_frame(0x010d,completion)
assert transport.writes==bytes.fromhex('01010d0000')
assert 'synthetic-private' not in str(logs) and 'Example' not in str(logs)
for bad in [b'',completion,chunk(b'not json')+completion,bytes.fromhex('0112000200ff')]:
 try:SessionConfiguration().reply(bad)
 except ValueError:pass
 else:raise AssertionError('Invalid session accepted')
s=SessionConfiguration()
try:
 for _ in range(260):s.reply(chunk(b'x'*255))
except ValueError:pass
else:raise AssertionError('Oversize session accepted')
assert not s.buffer and s.document is None
print('PASS fragmented session, final-only ack, malformed/oversize rejection and redaction')

s=SessionConfiguration()
assert s.reply(chunk(data+b'\0')+completion)==bytes.fromhex('01010d0000')
print('PASS terminal NUL in session document')
