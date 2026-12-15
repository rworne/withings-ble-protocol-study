"""Opt-in fresh Ed25519 device-proof experiment. Never log proof material."""
import os
import re
import struct
import subprocess
import tempfile
from pathlib import Path


SPKI_PREFIX = bytes.fromhex('302a300506032b6570032100')
# RFC 8410 PKCS#8 wrapper for a 32-byte Ed25519 seed.
PKCS8_SEED_PREFIX = bytes.fromhex('302e020100300506032b657004220420')


class DeviceProof:
    def __init__(self, key):
        path = Path(key).resolve()
        try:
            source = path.read_bytes()
        except OSError:
            raise ValueError('Device proof key file is unreadable') from None

        self.key = str(path)
        self.private_der = None
        if source.startswith(b'-----BEGIN'):
            result = subprocess.run(
                ['openssl', 'pkey', '-in', self.key, '-pubout', '-outform', 'DER'],
                stdin=subprocess.DEVNULL, capture_output=True, timeout=5,
            )
        else:
            # The supplied BS2 record is 64 bytes encoded as 128 hex digits.
            # Its second 32-byte half is the Ed25519 seed verified against
            # independently captured device-proof signatures.
            try:
                encoded = source.decode('ascii').strip()
                if not re.fullmatch(r'[0-9a-fA-F]{128}', encoded):
                    raise ValueError
                record = bytes.fromhex(encoded)
            except (UnicodeDecodeError, ValueError):
                raise ValueError('Device proof key must be an Ed25519 PEM or verified 64-byte hex record') from None
            seed = record[32:]
            self.private_der = PKCS8_SEED_PREFIX + seed
            result = subprocess.run(
                ['openssl', 'pkey', '-inform', 'DER', '-in', '/dev/stdin', '-pubout', '-outform', 'DER'],
                input=self.private_der, capture_output=True, timeout=5,
            )

        # RFC 8410 Ed25519 SubjectPublicKeyInfo, 12-byte prefix plus 32-byte key.
        if result.returncode or len(result.stdout) != 44 or not result.stdout.startswith(SPKI_PREFIX):
            raise ValueError('Device proof requires a readable Ed25519 private key')

    def response(self, payload):
        # Only the verified 32-byte host challenge request shape is supported.
        if len(payload) != 37 or payload[:5] != bytes.fromhex('09c2002120'):
            raise ValueError('Unsupported device-proof challenge layout; no signature sent')
        host = payload[5:]
        nonce = os.urandom(32)
        with tempfile.TemporaryDirectory(prefix='bs2-proof-') as directory:
            message = Path(directory) / 'challenge'
            message.write_bytes(host + nonce)
            message.chmod(0o600)
            command = ['openssl', 'pkeyutl', '-sign', '-rawin']
            if self.private_der is None:
                command += ['-inkey', self.key]
                result = subprocess.run(
                    command + ['-in', str(message)], stdin=subprocess.DEVNULL,
                    capture_output=True, timeout=5,
                )
            else:
                command += ['-keyform', 'DER', '-inkey', '/dev/stdin', '-in', str(message)]
                result = subprocess.run(
                    command, input=self.private_der, capture_output=True, timeout=5,
                )
        if result.returncode or len(result.stdout) != 64:
            raise ValueError('Ed25519 device-proof signing failed; no signature sent')
        signature = result.stdout
        metadata = b'\x20' + host + b'\x20' + nonce + struct.pack('>I', 0x0807)
        proof = b'\x40' + signature
        fields = (struct.pack('>HH', 0x09c3, len(metadata)) + metadata
                  + struct.pack('>HH', 0x09c4, len(proof)) + proof
                  + struct.pack('>HH', 0x0100, 0))
        return struct.pack('>BHH', 1, 0x09b2, len(fields)) + fields
