import struct
from onboarding import Onboarding
from wifi_settings import frame, tlv, fields
from wpp import IdentityResponder
from openssl_transport import OpenSSLClient
r=Onboarding()
assert r.reply(0x0131,b'')==bytes.fromhex('010100000a011000060131fffffffd')
association=tlv(0x0135,struct.pack('>I',1001)+b'\x20'+b'A'*32)+tlv(0x0136,b'\x20'+b'B'*32)
assert r.reply(0x0134,association)==frame(0x0134,tlv(0x0100,b''))
assert r.association is not None
caps=r.reply(0x050d,b'')
assert caps==bytes.fromhex('01050d000d02060004000000100961000101')
feature=lambda identifier,value:tlv(0x09d5,struct.pack('>IIHH',0,0,identifier,value))
assert r.reply(0x09c3,tlv(0x0145,struct.pack('>I',1001))+feature(1,1)) is None
assert not r.features
assert r.reply(0x09c3,feature(2,0)+tlv(0x0145,struct.pack('>I',1002))+feature(3,1)) is None
assert r.reply(0x09c3,feature(4,1)+tlv(0x0100,b''))==frame(0x09c3,tlv(0x0100,b''))
assert [x[2] for x in r.features[1001]]==[1,2]
assert [x[2] for x in r.features[1002]]==[3,4]
# A new target block replaces just that target's settings.
r.reply(0x09c3,tlv(0x0145,struct.pack('>I',1001))+feature(5,1))
r.reply(0x09c3,tlv(0x0100,b''))
assert [x[2] for x in r.features[1001]]==[5] and 1002 in r.features
menu=tlv(0x0516,struct.pack('>IIIIBB',1,1001,0,0,1,0))
assert r.reply(0x050c,menu) is None and not r.screens
assert r.reply(0x050c,tlv(0x0100,b''))==frame(0x050c)
assert len(r.screens)==1
unit=tlv(0x0119,struct.pack('>BbHH',0,-1,0,0x12))
assert r.reply(0x0112,unit)==frame(0x0112,tlv(0x0119,struct.pack('>BbHH',0,0,0,0x12)))
assert r.unit_values[0]==0x12
query=tlv(0x0119,struct.pack('>BbHH',1,0,0,0))
assert bytes(fields(r.reply(0x0112,query)[5:])[0x0119])==struct.pack('>BbHH',1,0,0,0x12)
assert r.reply(0x0113,b'')==frame(0x0113) and r.completed
assert r.reply(0x0110,b'')==frame(0x0110)
for cmd,bad in [(0x0134,association[:-1]),(0x09c3,feature(1,1)),(0x050c,tlv(0x0516,b'x')),(0x0112,b'bad')]:
 try:Onboarding().reply(cmd,bad)
 except ValueError:pass
 else:raise AssertionError('Malformed request accepted')
transport=OpenSSLClient.__new__(OpenSSLClient);transport.responder=IdentityResponder();transport.writes=bytearray()
logs=[]
for command,payload in [(0x0134,association),(0x0131,b''),(0x050d,b''),
 (0x09c3,tlv(0x0145,struct.pack('>I',1001))+feature(1,1)),(0x09c3,tlv(0x0100,b'')),
 (0x050c,menu),(0x050c,tlv(0x0100,b'')),(0x0112,unit),(0x0113,b'')]:
 logs.extend(transport.on_wpp_frame(command,payload))
assert 'unimplemented' not in '\n'.join(logs)
assert 'AAAA' not in '\n'.join(logs) and '1001' not in '\n'.join(logs)
print('PASS association layout, capabilities, cross-frame feature targets, atomic menu commit, unit get/set, completion/disconnect, malformed input and redacted transport')

# Custom-screen completion acknowledges only the empty logical transfer.
custom = IdentityResponder()
assert custom.reply(0x0152, tlv(0x0100, b'')) == bytes.fromhex('010152000401000000')
assert custom.reply(0x0152, tlv(0x095D, b'\x01\x10\x10')) is None
assert custom.reply(0x0152, tlv(0x0100, b'')) is None
print('PASS exact empty custom-screen completion and unsupported nonempty content')
