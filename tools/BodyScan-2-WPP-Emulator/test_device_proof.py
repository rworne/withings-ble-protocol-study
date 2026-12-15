import struct
import subprocess
import tempfile
from pathlib import Path
from device_proof import DeviceProof
with tempfile.TemporaryDirectory() as directory:
    root=Path(directory);key=root/'key.pem';pub=root/'pub.pem'
    subprocess.run(['openssl','genpkey','-algorithm','ED25519','-out',str(key)],check=True,capture_output=True)
    subprocess.run(['openssl','pkey','-in',str(key),'-pubout','-out',str(pub)],check=True,capture_output=True)
    signer=DeviceProof(key)
    host=bytes(range(32));request=bytes.fromhex('09c2002120')+host
    response=signer.response(request);second=signer.response(request)
    assert response!=second
    assert response[:5]==bytes.fromhex('0109b20093')
    assert response[5:9]==bytes.fromhex('09c30046')
    metadata=response[9:79]
    assert metadata[:33]==b'\x20'+host and metadata[33]==32 and metadata[-4:]==bytes.fromhex('00000807')
    assert len(response)==152 and response[-4:]==bytes.fromhex('01000000')
    assert response[79:84]==bytes.fromhex('09c4004140')
    (root/'message').write_bytes(host+metadata[34:66]);(root/'sig').write_bytes(response[84:148])
    result=subprocess.run(['openssl','pkeyutl','-verify','-pubin','-inkey',str(pub),'-rawin','-in',str(root/'message'),'-sigfile',str(root/'sig')],capture_output=True)
    assert result.returncode==0
    for bad in [b'',request[:-1],b'\x00'+request[1:]]:
        try:signer.response(bad)
        except ValueError:pass
        else:raise AssertionError('Malformed request signed')
print('PASS real Ed25519 signature verification, fresh nonce, exact response layout, malformed-request rejection')
