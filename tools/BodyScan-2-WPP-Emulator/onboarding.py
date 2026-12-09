"""Volatile onboarding model; no physical feature activation or persistent writes."""
import struct
from wifi_settings import frame, tlv


def records(payload):
    offset = 0
    result = []
    while offset < len(payload):
        if offset+4 > len(payload): raise ValueError('Malformed onboarding TLV')
        tag, size = struct.unpack_from('>HH', payload, offset)
        offset += 4
        if offset+size > len(payload): raise ValueError('Truncated onboarding TLV')
        result.append((tag, memoryview(payload)[offset:offset+size]))
        offset += size
    return result


def unsupported(command):
    return frame(0x0100, tlv(0x0110, struct.pack('>Hi', command, -3)))


class Onboarding:
    def __init__(self):
        self.association = None
        self.features = {}
        self.feature_work = {}
        self.target = None
        self.screens = []
        self.screen_work = []
        self.unit_values = {0: 0x10, 1: 0x13}
        self.completed = False

    def reply(self, command, payload):
        if command == 0x0131:
            return unsupported(command)
        if command == 0x0134:
            values = records(payload)
            if len(values) != 2 or {tag for tag,_ in values} != {0x0135,0x0136}:
                raise ValueError('Unsupported association fields; contents omitted')
            values = dict(values)
            owner, advertiser = values[0x0135], values[0x0136]
            if len(owner)!=37 or owner[4]!=32 or len(advertiser)!=33 or advertiser[0]!=32:
                raise ValueError('Unsupported association layout; contents omitted')
            self.association = (bytes(owner),bytes(advertiser))
            return frame(command, tlv(0x0100,b''))
        if command == 0x050d and not payload:
            return frame(command, tlv(0x0206,struct.pack('>I',16))+tlv(0x0961,b'\x01'))
        if command == 0x09c3:
            try:
                values = records(payload)
                if not values: raise ValueError()
                for index,(tag,value) in enumerate(values):
                    if tag == 0x0145 and len(value)==4:
                        self.target = int.from_bytes(value,'big')
                        if self.target not in self.feature_work and len(self.feature_work)>=32: raise ValueError()
                        self.feature_work[self.target] = []
                    elif tag == 0x09d5 and len(value)==12 and self.target is not None:
                        entries = self.feature_work[self.target]
                        if len(entries)>=256: raise ValueError()
                        entries.append(struct.unpack('>IIHH',value))
                    elif tag == 0x0100 and not value and index==len(values)-1:
                        self.features.update(self.feature_work)
                        self.feature_work = {}
                        self.target = None
                        return frame(command,tlv(0x0100,b''))
                    else: raise ValueError()
                return None
            except ValueError:
                self.feature_work = {}
                self.target = None
                raise ValueError('Invalid or oversized feature transfer; contents omitted') from None
        if command == 0x050c:
            try:
                values = records(payload)
                if not values: raise ValueError()
                for index,(tag,value) in enumerate(values):
                    if tag == 0x0516 and len(value)==18:
                        if len(self.screen_work)>=512: raise ValueError()
                        self.screen_work.append(struct.unpack('>IIIIBB',value))
                    elif tag == 0x0100 and not value and index==len(values)-1:
                        # The capability count is per selected user's menu.
                        users = {}
                        for entry in self.screen_work:
                            users[entry[1]]=users.get(entry[1],0)+1
                        if any(n>16 for n in users.values()): raise ValueError()
                        self.screens = self.screen_work
                        self.screen_work = []
                        return frame(command)
                    else: raise ValueError()
                return None
            except ValueError:
                self.screen_work = []
                raise ValueError('Invalid or oversized structured menu transfer; contents omitted') from None
        if command == 0x0112:
            values = records(payload)
            if len(values)!=1 or values[0][0]!=0x0119 or len(values[0][1])!=6:
                raise ValueError('Unsupported unit-settings layout')
            operation, _, category, value = struct.unpack('>BbHH',values[0][1])
            valid = {0:{0x10,0x11,0x12},1:{0x13,0x14}}
            status = 0
            if category not in valid: status = -4
            elif operation == 0:
                if value not in valid[category]: status = -5
                else: self.unit_values[category]=value
            elif operation == 1: value=self.unit_values[category]
            else: status = -3
            return frame(command,tlv(0x0119,struct.pack('>BbHH',operation,status,category,value)))
        if command == 0x0113 and not payload:
            self.completed = True
            return frame(command)
        if command == 0x0110 and not payload:
            return frame(command)
        return None
