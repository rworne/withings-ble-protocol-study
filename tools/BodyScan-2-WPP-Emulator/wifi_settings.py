"""Volatile SIMULATED onboarding settings. No host network changes or secret storage."""
import struct


def frame(command, payload=b''):
    return struct.pack('>BHH', 1, command, len(payload)) + payload


def tlv(tag, value):
    return struct.pack('>HH', tag, len(value)) + value


def fields(payload):
    offset = 0
    result = {}
    while offset < len(payload):
        if offset + 4 > len(payload):
            raise ValueError('Malformed Wi-Fi request; contents omitted')
        tag, size = struct.unpack_from('>HH', payload, offset)
        offset += 4
        if offset + size > len(payload) or tag in result:
            raise ValueError('Malformed or duplicate Wi-Fi field; contents omitted')
        result[tag] = memoryview(payload)[offset:offset + size]
        offset += size
    return result


class SimulatedWiFi:
    def __init__(self):
        self.country = b''
        self.ssid = None
        self.locale = None
        self.interface_settings = None
        self.enabled = True

    def reply(self, command, payload):
        if command == 0x011a:
            items = fields(payload)
            if set(items) != {0x0121}:
                raise ValueError('Unsupported language configuration fields')
            value = items[0x0121]
            if not value or not 1 <= value[0] <= 64 or len(value) != value[0] + 1:
                raise ValueError('Malformed language configuration')
            self.locale = bytes(value[1:])
            # 1831 0x080479A0 explicitly appends the empty completion TLV.
            return frame(command, tlv(0x0100, b''))
        if command == 0x0109:
            items = fields(payload)
            if not items or not set(items) <= {0x010d, 0x010e}:
                raise ValueError('Unsupported interface-control fields')
            if 0x010d in items and len(items[0x010d]) != 6:
                raise ValueError('Malformed interface settings')
            if 0x010e in items and (len(items[0x010e]) != 1 or items[0x010e][0] not in (0, 1)):
                raise ValueError('Unsupported simulated Wi-Fi enable value')
            if 0x010d in items:
                self.interface_settings = bytes(items[0x010d])
            if 0x010e in items:
                self.enabled = bool(items[0x010e][0])
                if not self.enabled:
                    self.ssid = None
            # 1831 interface-control path 0x08048CB0 passes a null structure
            # to the direct reply helper: a header-only acknowledgement.
            return frame(command)
        if command == 0x0108:
            items = fields(payload)
            if set(items) != {0x0108}:
                raise ValueError('Unsupported Wi-Fi country fields')
            value = items[0x0108]
            if len(value) < 3 or value[2] > 3 or len(value) != 3 + value[2]:
                raise ValueError('Malformed Wi-Fi country structure')
            mode = value[0]
            if mode == 0:
                code = bytes(value[3:])
                if code and (not code.isascii() or not code.isalpha()):
                    raise ValueError('Unsupported Wi-Fi country encoding')
                self.country = code
            elif mode == 2:
                self.country = b''
            elif mode != 1:
                raise ValueError('Unsupported Wi-Fi country operation')
            result = bytes([mode, 0, len(self.country)]) + self.country
            return frame(command, tlv(0x0108, result))
        if command == 0x0103:
            items = fields(payload)
            if set(items) != {0x0104}:
                raise ValueError('Only the observed Wi-Fi credentials request is supported')
            value = items[0x0104]
            if not value or not 1 <= value[0] <= 32:
                raise ValueError('Invalid Wi-Fi name length; contents omitted')
            end = 1 + value[0]
            if end >= len(value) or value[end] > 64 or end + 1 + value[end] != len(value):
                raise ValueError('Invalid Wi-Fi credential lengths; contents omitted')
            # Retain only SSID for volatile query responses. Password is neither
            # decoded, copied to settings, logged nor written to disk.
            self.ssid = bytes(value[1:end])
            # 0x0106: 3 status bytes, length-prefixed endpoint, 2 status bytes,
            # uint32 result. Documentation-only TEST-NET address is synthetic.
            status = b'\0\0\0' + b'\x04\xc0\x00\x02\x01' + b'\0\0' + struct.pack('>I', 0)
            # 0x010A is a length-prefixed six-byte link value; synthetic here.
            link = b'\x06\x02\x00\x00\x00\x00\x01'
            return frame(command, tlv(0x0106, status) + tlv(0x010a, link))
        if command == 0x0104 and not payload:
            if self.ssid is None:
                return frame(command)
            return frame(command, tlv(0x0104, bytes([len(self.ssid)]) + self.ssid + b'\0'))
        return None
