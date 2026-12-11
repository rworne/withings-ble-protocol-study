"""Bounded WPP and TLS-header diagnostics. Never log field values."""
import os
import struct
SIMULATED_FIRMWARE_VERSION = 1831
NAMES = {0x0101:'Identity', 0x0128:'Association authentication', 0x0111:'Connection reason',
         0x0105:'Battery', 0x09b2:'Device proof', 0x09c1:'Secure-update negotiation',
         0x09c2:'Firmware approval', 0x0104:'Wi-Fi settings query', 0x0102:'Wi-Fi scan', 0x0103:'Wi-Fi configuration', 0x0108:'Wi-Fi country', 0x0109:'Interface/Wi-Fi controls', 0x011a:'Language configuration',
         0x0152:'Custom-screen content transfer',
         0x0134:'Association credentials', 0x010d:'Session configuration', 0x09c3:'Feature configuration',
         0x050d:'Menu capabilities', 0x0131:'Unresolved setup query', 0x050c:'Structured menus', 0x050c:'Screen list', 0x0110:'Disconnect',
         0x0112:'Setup stage', 0x0113:'Setup completion'}
class WPPDecoder:
    def __init__(self, on_frame=None):
        self.buffer=bytearray()
        self.on_frame=on_frame
    def feed(self, data):
        if len(self.buffer)+len(data)>131080:
            self.buffer.clear(); raise ValueError('WPP receive limit exceeded')
        self.buffer.extend(data); events=[]
        while len(self.buffer)>=5:
            version,command,size=struct.unpack('>BHH',self.buffer[:5])
            if version!=1:
                self.buffer.clear(); raise ValueError('Unsupported WPP frame version')
            if len(self.buffer)<size+5:break
            payload=bytes(self.buffer[5:size+5]);del self.buffer[:size+5]
            events.append(f'WPP RX 0x{command:04X} {NAMES.get(command,"Unmapped command")}; {size} payload bytes')
            offset=0
            while offset<len(payload):
                if offset+4>len(payload):
                    events.append('WPP payload has a non-TLV/truncated tail; values omitted');break
                tag,count=struct.unpack('>HH',payload[offset:offset+4]);offset+=4
                if offset+count>len(payload):
                    events.append('WPP TLV extends beyond frame; values omitted');break
                events.append(f'  TLV 0x{tag:04X}, {count} bytes (value omitted)')
                offset+=count
            if self.on_frame:
                events.extend(self.on_frame(command, payload))
            else:
                events.append('WPP response not implemented; no fabricated acknowledgement sent')
        return events

class TLSObserver:
    def __init__(self, direction):self.buffer=bytearray();self.direction=direction
    def feed(self,data):
        self.buffer.extend(data);events=[]
        while len(self.buffer)>=5:
            kind,version,size=struct.unpack('>BHH',self.buffer[:5])
            if size>18432 or kind not in [20,21,22,23] or version>>8!=3:
                self.buffer.clear();return events+['TLS record diagnostic framing mismatch; bytes omitted']
            if len(self.buffer)<size+5:break
            payload=bytes(self.buffer[5:size+5]);del self.buffer[:size+5]
            if kind==21 and len(payload)==2:
                names={0:'close_notify',10:'unexpected_message',20:'bad_record_mac',40:'handshake_failure',42:'bad_certificate',47:'illegal_parameter',50:'decode_error',70:'protocol_version',80:'internal_error',110:'unsupported_extension',116:'certificate_required'}
                events.append(f'TLS {self.direction} alert: level={payload[0]}, description={payload[1]} ({names.get(payload[1],"unmapped")})')
            elif kind==20:
                events.append(f'TLS {self.direction} ChangeCipherSpec compatibility record ({size} bytes)')
        return events

class IdentityResponder:
    def __init__(self, path=None, connection_reason=1, battery_percent=100, proof_key=None,
                 pairing_mode='reset-device', association_key_ascii=None):
        from device_proof import DeviceProof
        from firmware_approval import FirmwareApproval
        from wifi_settings import SimulatedWiFi
        from session_config import SessionConfiguration
        from onboarding import Onboarding
        self.proof = DeviceProof(proof_key) if proof_key else None
        if pairing_mode not in ('reset-device', 'previously-associated'):
            raise ValueError('Pairing mode must be reset-device or previously-associated')
        self.pairing_mode = pairing_mode
        self.association_key_ascii = association_key_ascii
        if not 0 <= battery_percent <= 100: raise ValueError("Battery percentage must be 0–100")
        self.battery_percent = battery_percent
        if not 0 <= connection_reason <= 65535: raise ValueError("Connection reason must fit uint16")
        self.connection_reason = connection_reason
        self.onboarding = Onboarding()
        self.session_configuration = SessionConfiguration()
        self.wifi_settings = SimulatedWiFi()
        self.approval = FirmwareApproval()
        self.update_challenge = None
        self.custom_screen_content_seen = False
        self.association_auth = None
        self.identity = None
        if path:
            import json
            from pathlib import Path
            data = bytes.fromhex(json.loads(Path(path).read_text())['identity_response_hex'])
            if len(data) != 74 or data[:5] != b'\x01\x01\x01\x00\x45':
                raise ValueError('Expected the verified 74-byte identity response')
            if data[5:9] != b'\x01\x01\x00\x3c' or data[69:73] != b'\x01\x2c\x00\x01':
                raise ValueError('Identity response TLV layout does not match captured format')
            # Fixed captured identity schema: uint32 firmware follows bootloader.
            # Preserve identity, bootloader and capabilities; do not edit the input file.
            data = bytearray(data)
            struct.pack_into(">I", data, 61, SIMULATED_FIRMWARE_VERSION)
            self.identity = bytes(data)
        if pairing_mode == 'previously-associated':
            if not self.identity:
                raise ValueError('Previously-associated mode requires the captured identity response')
            if not association_key_ascii:
                raise ValueError('Previously-associated mode requires association_key_ascii')
            from association_auth import ExistingAssociationAuth
            self.association_auth = ExistingAssociationAuth(self.identity, association_key_ascii)

    def reply(self, command, payload):
        if command == 0x0152:
            terminator = struct.pack(">HH", 0x0100, 0)
            if payload == terminator:
                if self.custom_screen_content_seen:
                    # Nonempty transfers are not implemented. Clear the
                    # transfer state, but do not acknowledge their terminator.
                    self.custom_screen_content_seen = False
                    return None
                # Firmware 1831 completes an empty custom-screen transfer
                # by replying with the same command and empty 0x0100 TLV.
                return struct.pack(">BHH", 1, command, len(terminator)) + terminator
            if payload:
                self.custom_screen_content_seen = True
            return None
        if command in (0x0131,0x0134,0x050d,0x050c,0x09c3,0x0112,0x0113,0x0110):
            return self.onboarding.reply(command,payload)
        if command == 0x0128:
            if self.association_auth:
                return self.association_auth.receive(payload)
            # Do not pretend a reset-device session has existing association state.
            from association_auth import error_response
            return error_response(command, -3)
        if command == 0x010d:
            return self.session_configuration.reply(payload)
        if command in (0x0103, 0x0104, 0x0108, 0x0109, 0x011a):
            return self.wifi_settings.reply(command, payload)
        if command == 0x09c1 and not payload:
            # Firmware 1831: 0x08041710, serializers 0x08090A66/0x08090C16.
            # This advertises the negotiation state, not accepted firmware approval.
            self.approval.reset()
            self.update_challenge = os.urandom(32)
            fields = struct.pack(">HHB", 0x0961, 1, 1)
            fields += struct.pack(">HHB", 0x09d3, 33, 32) + self.update_challenge
            return struct.pack(">BHH", 1, command, len(fields)) + fields
        if command == 0x09c2:
            return self.approval.response(payload, self.update_challenge, self.identity)
        if command == 0x09b2 and self.proof:
            return self.proof.response(payload)
        if command == 0x0105 and not payload:
            return struct.pack(">BHHHHH", 1, 0x0105, 6, 0x0107, 2, self.battery_percent)
        if command == 0x0111 and not payload:
            return struct.pack(">BHHHHH", 1, 0x0111, 6, 0x0118, 2, self.connection_reason)
        if command == 0x0101 and self.identity:
            if self.association_auth and not self.association_auth.authenticated:
                return self.association_auth.begin()
            return self.identity
        return None
