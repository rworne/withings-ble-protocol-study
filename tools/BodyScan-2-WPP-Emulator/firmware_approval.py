"""Verify genuine challenge-bound approvals. No firmware installation is implemented."""
from pathlib import Path
import re
import struct
import subprocess
import tempfile


def identity_mac_ascii(frame):
    # Identity TLV starts after the five-byte WPP and four-byte TLV headers.
    data = frame[9:69]
    if len(data) != 60 or len(data) < 5:
        raise ValueError('Missing supported identity for firmware approval')
    offset = 5 + data[4]  # Skip four-byte prefix and length-prefixed name.
    if offset >= len(data) or data[offset] != 17:
        raise ValueError('Unsupported identity address field')
    address = data[offset + 1:offset + 18]
    if not re.fullmatch(rb'[0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5}', address):
        raise ValueError('Unsupported identity address encoding')
    return address


def identity_mac(frame):
    address = identity_mac_ascii(frame)
    return bytes.fromhex(address.decode('ascii').replace(':', ''))


class FirmwareApproval:
    def __init__(self, public_key=None):
        self.public_key = Path(public_key) if public_key else Path(__file__).with_name('firmware-approval-public-key.pem')
        self.approved_hash = None

    def reset(self):
        self.approved_hash = None

    def response(self, payload, challenge, identity):
        self.reset()
        if len(payload) != 134 or payload[:5] != bytes.fromhex('09d4008240') or payload[69] != 64:
            raise ValueError('Unsupported firmware-approval layout; no approval sent')
        digest, signature = payload[5:69], payload[70:134]
        if challenge is None:
            status = 3
        else:
            if len(challenge) != 32:
                raise ValueError('Invalid local update-challenge state')
            if identity is None:
                raise ValueError('Firmware approval requires configured device identity')
            message = digest + identity_mac(identity) + challenge
            if not self.public_key.is_file():
                raise ValueError('Firmware-approval public key file is missing')
            with tempfile.TemporaryDirectory(prefix='bs2-approval-') as directory:
                root = Path(directory)
                for name, data in [('message', message), ('signature', signature)]:
                    path = root / name
                    path.write_bytes(data)
                    path.chmod(0o600)
                result = subprocess.run(['openssl', 'pkeyutl', '-verify', '-pubin', '-rawin',
                    '-inkey', str(self.public_key), '-in', str(root/'message'), '-sigfile', str(root/'signature')],
                    stdin=subprocess.DEVNULL, capture_output=True, timeout=5)
            if result.returncode == 0:
                status = 0
                self.approved_hash = digest
            elif b'Signature Verification Failure' in result.stdout or b'Signature Verification Failure' in result.stderr:
                status = 2
            else:
                raise ValueError('Firmware-approval verifier failed; no approval sent')
        fields = struct.pack('>HHI', 0x0918, 4, status)
        return struct.pack('>BHH', 1, 0x09c2, len(fields)) + fields
