"""Asynchronous local 2.4 GHz scan. Never log SSIDs/BSSIDs or raw tool output."""
import concurrent.futures
import os
import re
import shutil
import struct
import subprocess


def parse_iw(output):
    networks = {}
    skipped = 0
    for block in re.split(r'(?m)^BSS ', output)[1:]:
        freq = re.search(r'(?m)^\s*freq:\s*(\d+)', block)
        signal = re.search(r'(?m)^\s*signal:\s*(-?[\d.]+)\s*dBm', block)
        ssid_match = re.search(r'(?m)^\s*SSID: ?(.*)$', block)
        if not freq or not signal or not ssid_match or not 2400 <= int(freq[1]) <= 2500:
            skipped += 1
            continue
        # iw may hex-escape unusual bytes; omit rather than invent a network name.
        ssid = ssid_match[1]
        if '\\' in ssid or '\ufffd' in ssid or any(ord(c) < 32 for c in ssid):
            skipped += 1
            continue
        encoded = ssid.encode('utf-8')
        if not 1 <= len(encoded) <= 32:
            skipped += 1
            continue
        flags = 0
        has_security = False
        for match in re.finditer(r'(?m)^\s*(WPA|RSN):', block):
            has_security = True
            rest = block[match.end():]
            # Following fields in iw security elements start with '*'.
            lines = rest.splitlines()
            fields = []
            if lines and '*' in lines[0]:
                fields.append(lines[0])
            for line in lines[1:]:
                if not line.strip().startswith('*'):
                    break
                fields.append(line)
            text = '\n'.join(fields)
            auth = re.search(r'Authentication suites:\s*(.*)', text)
            pairwise = re.search(r'Pairwise ciphers:\s*(.*)', text)
            if not auth or not pairwise or not re.search(r'\bPSK\b', auth[1]):
                continue  # No enterprise, OWE or SAE-only credential simulation.
            if match[1] == 'WPA':
                if 'TKIP' in pairwise[1]: flags |= 4
                if 'CCMP' in pairwise[1]: flags |= 8
            else:
                if 'TKIP' in pairwise[1]: flags |= 16
                if 'CCMP' in pairwise[1]: flags |= 32
        if not has_security and not re.search(r'(?m)^\s*capability:.*\bPrivacy\b', block):
            flags = 1
        if not flags:
            skipped += 1
            continue
        rssi = max(-127, min(0, round(float(signal[1]))))
        entry = (encoded, rssi, flags)
        if encoded not in networks or rssi > networks[encoded][1]:
            networks[encoded] = entry
    return sorted(networks.values(), key=lambda x: x[1], reverse=True)[:50], skipped


def scan_local():
    interface = os.environ.get('BS2_WIFI_INTERFACE', 'wlan0')
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,32}', interface):
        raise ValueError('Invalid BS2_WIFI_INTERFACE')
    executable = shutil.which('iw')
    if not executable:
        raise ValueError('iw is missing; install with sudo apt install iw')
    result = subprocess.run([executable, 'dev', interface, 'scan'],
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=18)
    if result.returncode:
        raise ValueError('Local Wi-Fi scan failed; check interface, radio state or scan availability')
    return parse_iw(result.stdout.decode('utf-8', errors='replace'))


def encode_results(networks):
    result = bytearray()
    for ssid, rssi, flags in networks:
        value = bytes([len(ssid)]) + ssid + struct.pack('>bH', rssi, flags)
        payload = struct.pack('>HH', 0x0103, len(value)) + value
        result.extend(struct.pack('>BHH', 1, 0x0102, len(payload)) + payload)
    result.extend(bytes.fromhex('010102000401000000'))
    return bytes(result)


class WiFiScanner:
    def __init__(self, runner=scan_local):
        self.runner = runner
        self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        self.future = None

    def start(self):
        if self.future is not None:
            return ['Wi-Fi scan already pending; duplicate request coalesced']
        self.future = self.pool.submit(self.runner)
        return ['Local Wi-Fi scan started asynchronously; network names omitted']

    def poll(self):
        if self.future is None or not self.future.done():
            return b'', []
        future, self.future = self.future, None
        try:
            networks, skipped = future.result()
        except ValueError as exc:
            return encode_results([]), [str(exc), 'Empty Wi-Fi scan terminator queued; scan did not succeed']
        except Exception:
            return encode_results([]), ['Local Wi-Fi scan failed or timed out; empty terminator queued; details omitted']
        return encode_results(networks), [f'Wi-Fi scan complete: {len(networks)} compatible networks, {skipped} entries omitted; names omitted']

    def close(self):
        self.pool.shutdown(wait=False, cancel_futures=True)
