"""Local OpenSSL TLS client subprocess; its TCP endpoint is loopback only."""
import os
import select
import socket
import subprocess
from wpp import WPPDecoder, TLSObserver, IdentityResponder

class OpenSSLClient:
    def __init__(self, server_name, ca=None, insecure=False, cert=None, key=None, identity_response=None, connection_reason=1, battery_percent=100, proof_key=None, pairing_mode='reset-device', association_key_ascii=None):
        if bool(cert) != bool(key): raise ValueError("Supply both client certificate and key")
        listener = socket.socket()
        listener.bind(('127.0.0.1', 0))
        listener.listen(1)
        listener.settimeout(3)
        command = ['openssl', 's_client', '-connect', f'127.0.0.1:{listener.getsockname()[1]}',
                   '-servername', server_name, '-tls1_3', '-groups', 'X25519',
                   '-ciphersuites', 'TLS_CHACHA20_POLY1305_SHA256', '-sigalgs', 'ed25519',
                   '-maxfraglen', '512', '-brief', '-no_ticket', '-no_middlebox', '-nocommands']
        if cert: command += ['-cert', cert, '-key', key]
        if not insecure:
            if not ca: raise ValueError('Trusted CA required')
            command += ['-CAfile', ca, '-verify_return_error']
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            self.socket, _ = listener.accept()
        except BaseException:
            self.process.terminate(); self.process.wait(timeout=3)
            raise
        finally:
            listener.close()
        self.socket.settimeout(1)
        for pipe in [self.process.stdout, self.process.stderr]: os.set_blocking(pipe.fileno(), False)
        self.diagnostics = bytearray()
        self.complete = False
        self.closed = False
        self.responder = IdentityResponder(identity_response, connection_reason, battery_percent, proof_key, pairing_mode, association_key_ascii)
        self.writes = bytearray()
        os.set_blocking(self.process.stdin.fileno(), False)
        self.wpp = WPPDecoder(self.on_wpp_frame)
        self.incoming = TLSObserver("RX")
        self.outgoing = TLSObserver("TX")

    def on_wpp_frame(self, command, payload):
        if command == 0x0102:
            if payload:
                return ['Wi-Fi scan request has unsupported arguments; no fabricated response sent']
            if not hasattr(self, 'wifi_scan'):
                from wifi_scan import WiFiScanner
                self.wifi_scan = WiFiScanner()
            return self.wifi_scan.start()
        try:
            response = self.responder.reply(command, payload)
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            return ['WPP response failed: ' + (str(exc) if isinstance(exc, ValueError) else type(exc).__name__)]
        if response:
            self.writes.extend(response)
            response_command = int.from_bytes(response[1:3], 'big') if len(response) >= 5 else command
            if command == 0x0101 and response_command == 0x0128:
                detail = 'fresh existing-association challenge sent; values omitted'
            elif command == 0x0128 and response_command == 0x0100:
                auth = self.responder.association_auth
                detail = 'existing-association proof rejected; ' + (
                    auth.last_diagnostic if auth else 'authentication unavailable'
                )
            elif command == 0x0128:
                auth = self.responder.association_auth
                detail = 'device proof returned for app challenge; ' + (
                    auth.last_diagnostic if auth else 'authentication unavailable'
                )
            else:
                detail = {0x0131: 'unresolved setup query; explicit unsupported error -3',
                      0x0152: 'empty custom-screen transfer acknowledged with empty TLV 0x0100; nonempty content unsupported',
                      0x0134: 'association credentials accepted into connection-local simulation; contents omitted',
                      0x050d: 'menu capacity 16; structured menu protocol version 1',
                      0x050c: 'structured menu transfer complete; volatile simulated menus stored',
                      0x09c3: 'feature transfer complete; volatile settings stored; no physical features activated',
                      0x0112: 'unit-setting result returned; volatile simulator settings only',
                      0x0113: 'setup completion acknowledged; simulated state only',
                      0x0110: 'disconnect request acknowledged',
                      0x010d: 'complete session document parsed into volatile simulator state; settings application is simulated; contents omitted',
                      0x011a: 'language accepted into volatile simulator state; completion marker sent',
                      0x0109: 'simulated interface/Wi-Fi controls accepted; Pi network unchanged',
                      0x0104: 'simulated volatile Wi-Fi settings; credentials omitted',
                      0x0108: 'simulated Wi-Fi country accepted; host regulatory settings unchanged',
                      0x0103: 'SIMULATED Wi-Fi success; Pi network unchanged; password not retained',
                      0x0101: 'captured direct-identity response, values omitted',
                      0x0111: f'connection reason {self.responder.connection_reason} (TLV 0x0118)',
                      0x0105: f'simulated battery {self.responder.battery_percent}% (TLV 0x0107)',
                      0x09b2: 'fresh experimental Ed25519 proof; TLVs 0x09C3/0x09C4; values omitted',
                      0x09c1: 'secure-update negotiation; status 1 and fresh 32-byte challenge; values omitted',
                      0x09c2: f'firmware-approval status {int.from_bytes(response[-4:], "big")}; signature checked when challenge exists; firmware transfer not implemented'}.get(command, 'protocol response queued; values omitted')
            return [f'WPP TX queued 0x{response_command:04X} in response to 0x{command:04X}; {len(response)} bytes; {detail}']
        if command in (0x09c3,0x050c):
            return ['Configuration fragment buffered; awaiting final marker; contents omitted']
        if command == 0x010d:
            return ['Session configuration chunk buffered; awaiting completion marker; contents omitted']
        if command == 0x0152:
            return ['Custom-screen transfer not acknowledged; only standalone empty transfer is supported']
        if command == 0x0128:
            return ['Existing-association authentication request was malformed or outside a pending challenge; values omitted']
        if command == 0x09b2:
            return ['Device proof requires an Ed25519 signature over the host challenge and fresh device randomness; no proof key configured or signature fabricated']
        return ['WPP response not implemented; no acknowledgement sent']

    def feed(self, data):
        events = self.incoming.feed(data)
        if self.closed: return b"", events
        if data: self.socket.sendall(data)
        output = bytearray()
        readable, _, _ = select.select([self.socket, self.process.stdout, self.process.stderr], [], [], 0)
        for source in readable:
            if source is self.socket:
                block = self.socket.recv(65536)
                if block: output.extend(block)
            else:
                block = os.read(source.fileno(), 65536)
                if source is self.process.stdout and block:
                    try: events.extend(self.wpp.feed(block))
                    except ValueError as exc: events.append(str(exc))
                elif source is self.process.stderr:
                    self.diagnostics.extend(block)
                    if len(self.diagnostics)>16384: del self.diagnostics[:-16384]
        if not self.complete and b'CONNECTION ESTABLISHED' in self.diagnostics:
            self.complete = True
            events.append('TLS client handshake milestone reached; awaiting peer acceptance / WPP')
        if hasattr(self, 'wifi_scan'):
            scan_output, scan_events = self.wifi_scan.poll()
            self.writes.extend(scan_output)
            events.extend(scan_events)
        if self.writes:
            try:
                count = os.write(self.process.stdin.fileno(), self.writes)
                del self.writes[:count]
            except BlockingIOError:
                pass
        if self.process.poll() is not None:
            # Only symbolic reasons, never print arbitrary certificate/peer text.
            reason = 'OpenSSL exited'
            for marker in [b'unsolicited extension', b'alert decode error', b'alert handshake failure', b'certificate verify failed', b'alert certificate required']:
                if marker in self.diagnostics: reason = marker.decode()
            self.closed = True
            events.append('TLS subprocess ended: ' + reason)
        events.extend(self.outgoing.feed(output))
        return bytes(output), events

    def close(self):
        if hasattr(self, "wifi_scan"): self.wifi_scan.close()
        self.socket.close()
        if self.process.poll() is None:
            self.process.terminate()
            try: self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill(); self.process.wait()
        for pipe in [self.process.stdin, self.process.stdout, self.process.stderr]: pipe.close()
