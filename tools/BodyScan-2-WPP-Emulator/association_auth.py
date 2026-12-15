"""WPP 0x0128 existing-association challenge/response support."""
import hashlib
import hmac
import os
import struct


def _tlvs(payload):
    fields = []
    offset = 0
    while offset < len(payload):
        if offset + 4 > len(payload):
            raise ValueError("Truncated WPP TLV header")
        tag, size = struct.unpack_from(">HH", payload, offset)
        offset += 4
        if offset + size > len(payload):
            raise ValueError("Truncated WPP TLV value")
        fields.append((tag, payload[offset:offset + size]))
        offset += size
    return fields


def _tlv(tag, value):
    return struct.pack(">HH", tag, len(value)) + value


def _frame(command, payload=b""):
    return struct.pack(">BHH", 1, command, len(payload)) + payload


def _pstring(value):
    if len(value) > 255:
        raise ValueError("Association field is too long")
    return bytes((len(value),)) + value


def _read_pstring(data, offset):
    if offset >= len(data):
        raise ValueError("Truncated length-prefixed association field")
    size = data[offset]
    start = offset + 1
    end = start + size
    if end > len(data):
        raise ValueError("Truncated length-prefixed association value")
    return data[start:end], end


def _challenge_fields(value, expected_mac):
    mac, offset = _read_pstring(value, 0)
    nonce, offset = _read_pstring(value, offset)
    if offset != len(value):
        raise ValueError("Unexpected trailing bytes in 0x0122 challenge")
    if mac != expected_mac:
        raise ValueError("0x0122 challenge MAC does not match the configured identity")
    if len(nonce) != 16:
        raise ValueError("Unexpected 0x0122 association challenge layout")
    return nonce


def error_response(command, code):
    error = struct.pack(">HHHi", 0x0110, 6, command, code)
    return _frame(0x0100, error)


class ExistingAssociationAuth:
    """Connection-local 0x0128 authenticator for a previously associated BS2."""

    def __init__(self, identity_frame, kl_ascii):
        from firmware_approval import identity_mac_ascii

        if not isinstance(kl_ascii, str):
            raise ValueError("Association KL must be supplied as ASCII text")
        try:
            self.kl = kl_ascii.encode("ascii")
        except UnicodeEncodeError:
            raise ValueError("Association KL must be ASCII text") from None
        if len(self.kl) != 32 or b"\r" in self.kl or b"\n" in self.kl:
            raise ValueError("Association KL must be exactly 32 ASCII bytes")
        self.identity_frame = bytes(identity_frame)
        self.mac_ascii = identity_mac_ascii(identity_frame)
        self.pending_device_challenge = None
        self.authenticated = False
        self.last_diagnostic = "no association response received"

    def begin(self):
        self.pending_device_challenge = os.urandom(16)
        value = _pstring(self.mac_ascii) + _pstring(self.pending_device_challenge)
        return _frame(0x0128, _tlv(0x0122, value))

    def receive(self, payload):
        try:
            fields = _tlvs(payload)
            proofs = [value for tag, value in fields if tag == 0x0123]
            app_challenges = [value for tag, value in fields if tag == 0x0122]
            if len(proofs) != 1 or len(app_challenges) != 1:
                self.last_diagnostic = f"field counts: 0x0123={len(proofs)}, 0x0122={len(app_challenges)}"
                raise ValueError("Unexpected 0x0128 response fields")
            if self.pending_device_challenge is None:
                self.last_diagnostic = "0x0128 arrived without a pending device challenge"
                return error_response(0x0128, -6)
            proof = proofs[0]
            app_nonce = _challenge_fields(app_challenges[0], self.mac_ascii)
            if proof == b"\x00":
                host_proof_status = "app 0x0123 marker=0x00"
            elif len(proof) == 21 and proof[0] == 20:
                if self.pending_device_challenge is None:
                    self.last_diagnostic = "received 20-byte host proof without a pending device challenge"
                    return error_response(0x0128, -6)
                expected = hashlib.sha1(
                    self.pending_device_challenge + self.mac_ascii + self.kl
                ).digest()
                if not hmac.compare_digest(proof[1:], expected):
                    self.last_diagnostic = "20-byte host proof failed SHA-1 validation"
                    self.pending_device_challenge = None
                    return error_response(0x0128, -6)
                host_proof_status = "20-byte host proof verified"
            else:
                self.last_diagnostic = f"unexpected 0x0123 proof field length={len(proof)}"
                raise ValueError("Unexpected 0x0123 association proof layout")

            device_proof = hashlib.sha1(app_nonce + self.mac_ascii + self.kl).digest()
            identity_size = int.from_bytes(self.identity_frame[3:5], "big")
            identity_payload = self.identity_frame[5:5 + identity_size]
            if len(identity_payload) != identity_size:
                raise ValueError("Configured identity response is truncated")
            # The observed scale reply to the app's 0x0128 is command 0x0101,
            # carrying its identity/status TLVs plus the reciprocal proof.
            response_payload = identity_payload + _tlv(0x0123, _pstring(device_proof))
            self.pending_device_challenge = None
            self.authenticated = True
            self.last_diagnostic = f"{host_proof_status}; returned device proof in identity response"
            return _frame(0x0101, response_payload)
        except ValueError as exc:
            if not self.last_diagnostic.startswith("field counts:") and not self.last_diagnostic.startswith("unexpected 0x0123"):
                self.last_diagnostic = str(exc)
            self.pending_device_challenge = None
            return error_response(0x0128, -4)
