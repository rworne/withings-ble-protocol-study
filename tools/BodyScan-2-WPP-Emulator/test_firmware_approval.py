import os
import struct
import subprocess
import tempfile
from pathlib import Path
from firmware_approval import FirmwareApproval, identity_mac
from wpp import IdentityResponder
from openssl_transport import OpenSSLClient

def run(args):
    return subprocess.run(['openssl']+args, check=True, capture_output=True)

def make_identity(address=b'02:00:00:00:00:01'):
    value = b'\0'*4 + b'\x0bBody Scan 2' + b'\x11' + address
    value = value.ljust(60, b'\0')
    return b'\x01\x01\x01\x00\x45\x01\x01\x00\x3c' + value + bytes.fromhex('012c000100')

with tempfile.TemporaryDirectory() as directory:
    root=Path(directory); private=root/'private.pem'; public=root/'public.pem'
    run(['genpkey','-algorithm','ED25519','-out',str(private)])
    run(['pkey','-in',str(private),'-pubout','-out',str(public)])
    identity=make_identity(); nonce=os.urandom(32); digest=os.urandom(64)
    assert identity_mac(identity)==bytes.fromhex('020000000001')
    (root/'message').write_bytes(digest+identity_mac(identity)+nonce)
    signature=run(['pkeyutl','-sign','-rawin','-inkey',str(private),'-in',str(root/'message')]).stdout
    payload=bytes.fromhex('09d4008240')+digest+b'\x40'+signature
    verifier=FirmwareApproval(public)
    def status(result):
        assert len(result)==13 and result[:9]==bytes.fromhex('0109c2000809180004')
        return int.from_bytes(result[-4:],'big')
    assert status(verifier.response(payload,nonce,identity))==0
    assert verifier.approved_hash==digest
    for changed_payload,changed_nonce,changed_identity in [
        (payload,os.urandom(32),identity),
        (payload,nonce,make_identity(b'02:00:00:00:00:02')),
        (payload[:5]+bytes([digest[0]^1])+payload[6:],nonce,identity),
        (payload[:-1]+bytes([payload[-1]^1]),nonce,identity)]:
        assert status(verifier.response(changed_payload,changed_nonce,changed_identity))==2
        assert verifier.approved_hash is None
    assert status(verifier.response(payload,None,identity))==3
    for bad in [b'',payload[:-1],payload+b'\0',payload[:69]+b'\x3f'+payload[70:]]:
        try:verifier.response(bad,nonce,identity)
        except ValueError:pass
        else:raise AssertionError('Bad layout accepted')
    responder=IdentityResponder();responder.approval=verifier;responder.identity=identity
    responder.update_challenge=nonce
    transport=OpenSSLClient.__new__(OpenSSLClient);transport.responder=responder;transport.writes=bytearray()
    events=transport.on_wpp_frame(0x09c2,payload)
    assert status(bytes(transport.writes))==0 and 'status 0' in events[0]
    assert nonce.hex() not in events[0] and digest.hex() not in events[0]
    responder.reply(0x09c1,b'')
    assert responder.approval.approved_hash is None
print('PASS approval signature, exact response, wrong hash/MAC/challenge/signature rejection, missing challenge, malformed input, state reset and redacted transport')
