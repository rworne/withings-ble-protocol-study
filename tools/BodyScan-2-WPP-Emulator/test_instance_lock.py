import tempfile
from pathlib import Path
from instance_lock import InstanceLock
with tempfile.TemporaryDirectory() as directory:
    with InstanceLock('hci0', directory):
        try:
            with InstanceLock('hci0', directory): raise AssertionError('Duplicate instance entered')
        except RuntimeError: pass
        with InstanceLock('hci1', directory): pass
    with InstanceLock('hci0', directory): pass  # Existing file is not a stale lock.
    try:
        with InstanceLock('hci0', directory): raise ValueError('synthetic failure')
    except ValueError: pass
    with InstanceLock('hci0', directory): pass
    try: InstanceLock('../bad', directory)
    except RuntimeError: pass
    else: raise AssertionError('Unsafe adapter accepted')
print('PASS duplicate exclusion, separate adapters, stale file/restart and exception cleanup')
