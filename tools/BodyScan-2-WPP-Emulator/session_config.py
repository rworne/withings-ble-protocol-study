"""Bounded, connection-local simulated session reception. Never log contents."""
import json
import struct

class SessionConfiguration:
    def __init__(self):
        self.buffer = bytearray()
        self.document = None

    def reply(self, payload):
        try:
            offset = 0
            complete = False
            additions = bytearray()
            while offset < len(payload):
                if offset + 4 > len(payload): raise ValueError()
                tag, size = struct.unpack_from('>HH', payload, offset)
                offset += 4
                if offset + size > len(payload) or complete: raise ValueError()
                value = memoryview(payload)[offset:offset+size]
                offset += size
                if tag == 0x0112 and size >= 1 and value[0] == size-1:
                    additions.extend(value[1:])
                elif tag == 0x0100 and size == 0:
                    complete = True
                else: raise ValueError()
            if not payload or len(self.buffer)+len(additions)>65536: raise ValueError()
            if not self.buffer and additions: self.document = None
            self.buffer.extend(additions)
            if not complete: return None
            raw = bytes(self.buffer)
            if raw.endswith(b'\0'): raw = raw[:-1]  # Firmware supports a terminal NUL.
            document = json.loads(raw.decode('utf-8'))
            if not isinstance(document, dict) or not isinstance(document.get('body'), dict):
                raise ValueError()
            self.document = document
            self.buffer.clear()
            # 1831 0x0804A978 completion path -> null direct reply helper.
            return bytes.fromhex('01010d0000')
        except (ValueError, UnicodeError, RecursionError):
            self.buffer.clear()
            self.document = None
            raise ValueError('Invalid or oversized session document; contents omitted') from None
