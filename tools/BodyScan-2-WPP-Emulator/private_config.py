"""Load private simulator inputs from one JSON file without logging their values."""
import json
import os
from pathlib import Path
import re
import tempfile


class PrivateConfig:
    """Materialize inline PEM/fixture data in a private temporary directory."""

    def __init__(self, path):
        self._temp = tempfile.TemporaryDirectory(prefix="bs2-private-")
        self._root = Path(self._temp.name)
        os.chmod(self._root, 0o700)
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            self._apply(data)
        except Exception:
            self.close()
            raise

    def _write(self, name, content):
        target = self._root / name
        target.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
        os.chmod(target, 0o600)
        return str(target)

    def _apply(self, data):
        if not isinstance(data, dict) or data.get("version") != 1:
            raise ValueError("Private config must be a JSON object with version: 1")

        tls = data.get("tls", {})
        simulation = data.get("simulation", {})
        advertisement = data.get("advertisement", {})
        if not all(isinstance(x, dict) for x in (tls, simulation, advertisement)):
            raise ValueError("tls, simulation, and advertisement must be JSON objects")

        cert_pem = tls.get("client_certificate_pem")
        key_pem = tls.get("client_private_key_pem")
        ca_pem = tls.get("ca_pem")
        proof_hex = data.get("device_proof_key_hex")
        proof_pem = data.get("device_proof_private_key_pem")
        association_key = data.get("association_key_ascii")
        for label, value in (("client_certificate_pem", cert_pem),
                             ("client_private_key_pem", key_pem),
                             ("ca_pem", ca_pem),
                             ("device_proof_private_key_pem", proof_pem)):
            if value is not None and not isinstance(value, str):
                raise ValueError(f"{label} must be a PEM string")
        if bool(cert_pem) != bool(key_pem):
            raise ValueError("Include both client_certificate_pem and client_private_key_pem")
        if proof_hex and proof_pem:
            raise ValueError("Set only one of device_proof_key_hex or device_proof_private_key_pem")
        if association_key is not None:
            if not isinstance(association_key, str):
                raise ValueError("association_key_ascii must be an ASCII string")
            try:
                association_bytes = association_key.encode("ascii")
            except UnicodeEncodeError:
                raise ValueError("association_key_ascii must contain ASCII characters only") from None
            if len(association_bytes) != 32 or b"\r" in association_bytes or b"\n" in association_bytes:
                raise ValueError("association_key_ascii must be exactly 32 ASCII bytes with no line breaks")
        if cert_pem:
            self.client_cert = self._write("client-cert.pem", cert_pem)
            self.client_key = self._write("client-key.pem", key_pem)
        else:
            self.client_cert = self.client_key = None
        self.ca = self._write("ca.pem", ca_pem) if ca_pem else None
        if proof_hex:
            if not isinstance(proof_hex, str):
                raise ValueError("device_proof_key_hex must be a hexadecimal string")
            normalized = "".join(proof_hex.split())
            if not re.fullmatch(r"[0-9a-fA-F]{128}", normalized):
                raise ValueError("device_proof_key_hex must be the verified 128-character hex record")
            self.proof_key = self._write("device-proof-key.hex", normalized)
        else:
            self.proof_key = self._write("device-proof-key.pem", proof_pem) if proof_pem else None

        identity_hex = data.get("identity_response_hex")
        self.identity_response = None
        if identity_hex:
            if not isinstance(identity_hex, str):
                raise ValueError("identity_response_hex must be a hexadecimal string")
            try:
                identity = bytes.fromhex(identity_hex)
            except (TypeError, ValueError):
                raise ValueError("identity_response_hex must contain hexadecimal bytes") from None
            self.identity_response = self._write(
                "identity-response.json",
                json.dumps({"identity_response_hex": identity.hex()}),
            )

        self.advertisement_file = None
        if advertisement:
            name = advertisement.get("name")
            service_hex = advertisement.get("service_data_hex")
            if not isinstance(name, str) or not name or not isinstance(service_hex, str):
                raise ValueError("advertisement requires name and service_data_hex")
            try:
                service_data = bytes.fromhex(service_hex)
            except ValueError:
                raise ValueError("advertisement.service_data_hex must be hexadecimal") from None
            if len(service_data) != 11:
                raise ValueError("advertisement.service_data_hex must decode to 11 bytes")
            self.advertisement_file = self._write(
                "advertisement.json",
                json.dumps({"name": name, "service_data_hex": service_data.hex()}),
            )
        self.name = advertisement.get("name", "WBS15-SIM")
        self.manufacturer_hex = data.get("manufacturer_hex")
        if self.manufacturer_hex is not None and not isinstance(self.manufacturer_hex, str):
            raise ValueError("manufacturer_hex must be a hexadecimal string or null")

        mode = data.get("pairing_mode", "reset-device")
        if mode not in ("reset-device", "previously-associated"):
            raise ValueError("pairing_mode must be reset-device or previously-associated")
        self.pairing_mode = mode
        if mode == "previously-associated" and association_key is None:
            raise ValueError("previously-associated mode requires association_key_ascii")
        self.association_key_ascii = association_key

        self.ca_arg = self.ca
        self.insecure_tls = tls.get("insecure_tls", False)
        if not isinstance(self.insecure_tls, bool):
            raise ValueError("tls.insecure_tls must be true or false")
        if not self.insecure_tls and not self.ca_arg:
            raise ValueError("Provide tls.ca_pem, or explicitly set tls.insecure_tls to true for a probe")
        self.battery_percent = simulation.get("battery_percent", 100)
        self.connection_reason = simulation.get("connection_reason", 1)
        self.chunk = simulation.get("chunk", 20)
        self.adapter = simulation.get("adapter", "hci0")
        for label, value in (("battery_percent", self.battery_percent),
                             ("connection_reason", self.connection_reason),
                             ("chunk", self.chunk)):
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"simulation.{label} must be an integer")
        if not isinstance(self.adapter, str):
            raise ValueError("simulation.adapter must be a string")

    def apply(self, args):
        args.advertisement_file = self.advertisement_file
        args.identity_response_file = self.identity_response
        args.device_proof_key = self.proof_key
        args.battery_percent = self.battery_percent
        args.connection_reason = self.connection_reason
        args.client_cert = self.client_cert
        args.client_key = self.client_key
        args.ca = self.ca_arg
        args.insecure_tls = self.insecure_tls
        args.chunk = self.chunk
        args.adapter = self.adapter
        args.name = self.name
        args.manufacturer_hex = self.manufacturer_hex
        args.pairing_mode = self.pairing_mode
        args.association_key_ascii = self.association_key_ascii

    def close(self):
        if self._temp:
            self._temp.cleanup()
            self._temp = None
