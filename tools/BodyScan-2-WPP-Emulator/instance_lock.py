"""Kernel-held per-adapter lock. No D-Bus name or system policy changes."""
import fcntl
import os
from pathlib import Path
import re
import stat

class InstanceLock:
    def __init__(self, adapter, directory='/run/lock'):
        if not re.fullmatch(r'hci[0-9]+', adapter):
            raise RuntimeError('Adapter must be an hci interface name')
        self.path = Path(directory) / ('bs2sim-' + adapter + '.lock')
        self.fd = None

    def __enter__(self):
        flags = os.O_RDWR | os.O_CREAT | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_NOFOLLOW', 0)
        fd = os.open(self.path, flags, 0o600)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise RuntimeError('Simulator instance lock is not a regular file')
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError('Another simulator owns this adapter; stop that instance first') from None
        except BaseException:
            os.close(fd)
            raise
        self.fd = fd
        return self

    def __exit__(self, *exc):
        if self.fd is not None:
            os.close(self.fd)  # Kernel releases the lock, including on process exit.
            self.fd = None
        # Keep the empty file: unlinking a lock can create a competing-inode race.
