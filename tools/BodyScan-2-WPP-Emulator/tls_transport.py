"""BS2 preamble and TLS client engine, independent of Bluetooth."""
import ssl
import struct

class TLSClient:
    def __init__(self, ca=None, insecure=False, backend="python", cert=None, key=None, identity_response=None, connection_reason=1, battery_percent=100, proof_key=None, pairing_mode='reset-device', association_key_ascii=None):
        self.proof_key = proof_key
        self.pairing_mode = pairing_mode
        self.association_key_ascii = association_key_ascii
        self.battery_percent = battery_percent
        self.connection_reason = connection_reason
        self.identity_response = identity_response
        self.cert, self.key = cert, key
        if bool(cert) != bool(key): raise ValueError("Supply both client certificate and key")
        self.backend = backend
        self.ca, self.insecure = ca, insecure
        self.external = None
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.context.minimum_version = ssl.TLSVersion.TLSv1_3
        self.context.maximum_version = ssl.TLSVersion.TLSv1_3
        self.context.options |= ssl.OP_NO_TICKET
        self.context.check_hostname = False  # Account context is not a DNS identity.
        if insecure:
            self.context.verify_mode = ssl.CERT_NONE
        elif ca:
            self.context.load_verify_locations(cafile=ca)
        else:
            raise ValueError('Provide --ca or explicitly use --insecure-tls for this handshake probe')
        if cert: self.context.load_cert_chain(cert, key)
        self.buffer = bytearray()
        self.ssl = None
        self.complete = False

    def feed(self, data):
        if self.external is not None:
            return self.external.feed(data)
        events, outgoing = [], bytearray()
        if self.ssl is None:
            self.buffer.extend(data)
            if len(self.buffer) < 5: return b'', events
            kind, version, length = struct.unpack('>BHH', self.buffer[:5])
            if kind != 22 or version != 0x0303 or length > 4096:
                raise ValueError('Expected captured TLS-style preamble envelope')
            if len(self.buffer) < 5 + length: return b'', events
            payload = bytes(self.buffer[5:5+length])
            remainder = bytes(self.buffer[5+length:]); self.buffer.clear()
            if len(payload) < 5 or payload[0] != 1:
                raise ValueError('Invalid initial WPP frame')
            command, count = struct.unpack('>HH', payload[1:5])
            if command != 0x09bf or count != len(payload)-5:
                raise ValueError('Expected account-context command 0x09BF')
            fields = {}; offset = 5
            while offset < len(payload):
                if offset+4 > len(payload): raise ValueError('Truncated context TLV')
                tag, size = struct.unpack('>HH', payload[offset:offset+4]); offset += 4
                if offset+size > len(payload): raise ValueError('Truncated context value')
                fields[tag] = payload[offset:offset+size]; offset += size
            if fields.get(0x0961) != b'\x01': raise ValueError('Unsupported TLS mode')
            context = fields.get(0x0207, b'')
            if not context or context[0] != len(context)-1:
                raise ValueError('Invalid length-prefixed account context')
            server_name = context[1:].decode('ascii')
            if not server_name.startswith('account:'): raise ValueError('Unexpected account context')
            if self.backend == 'openssl':
                from openssl_transport import OpenSSLClient
                self.external = OpenSSLClient(server_name, self.ca, self.insecure, self.cert, self.key, self.identity_response, self.connection_reason, self.battery_percent, self.proof_key, self.pairing_mode, self.association_key_ascii)
                output, more = self.external.feed(remainder)
                return output, ['Account context accepted (value omitted); starting OpenSSL TLS client with max_fragment_length=512'] + more
            self.rx, self.tx = ssl.MemoryBIO(), ssl.MemoryBIO()
            self.ssl = self.context.wrap_bio(self.rx, self.tx, server_side=False, server_hostname=server_name)
            events.append('Account context accepted (value omitted); starting TLS client')
            data = remainder
        if data: self.rx.write(data)
        if not self.complete:
            try:
                self.ssl.do_handshake()
                self.complete = True
                events.append('TLS handshake complete: ' + str(self.ssl.cipher()[0]))
            except (ssl.SSLWantReadError, ssl.SSLWantWriteError): pass
        if self.complete:
            while True:
                try:
                    plain = self.ssl.read(16384)
                    if not plain:
                        events.append('TLS peer closed'); break
                    events.append(f'Received {len(plain)} encrypted-channel plaintext bytes; contents omitted; WPP replies not implemented')
                except (ssl.SSLWantReadError, ssl.SSLWantWriteError): break
        while self.tx.pending: outgoing.extend(self.tx.read())
        return bytes(outgoing), events

    def close(self):
        if self.external is not None:
            self.external.close()
            self.external = None
