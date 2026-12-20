"""Process-local, bounded cache of immutable public waveform blocks."""

from collections import OrderedDict
from threading import Lock

import numpy as np


class BlockCache:
    """Store calibrated blocks by scan, channel and native first sample.

    The caller still checks the scan's policy on each HTTP request. No signal
    data goes to a filesystem cache. Neighbouring eight-second HTTP windows
    often occupy the same MariaDB block, especially at lower sampling rates.
    """

    def __init__(self, limit=96 * 1024 * 1024):
        self.limit = limit
        self.used = 0
        self.blocks = OrderedDict()
        self.index = {}
        self.lock = Lock()

    def put(self, rid, ordinal, first, samples):
        key = (rid, ordinal, first)
        with self.lock:
            if key in self.blocks:
                self.blocks.move_to_end(key)
                return
            samples.flags.writeable = False
            self.blocks[key] = samples
            self.index.setdefault((rid, ordinal), set()).add(first)
            self.used += samples.nbytes
            while self.used > self.limit:
                gone, arr = self.blocks.popitem(last=False)
                self.used -= arr.nbytes
                starts = self.index[gone[:2]]
                starts.remove(gone[2])
                if not starts:
                    del self.index[gone[:2]]

    def copy(self, rid, ordinal, first, dest):
        """Copy consecutive hits into dest and return the first missing sample."""
        position = first
        stop = first + len(dest)
        with self.lock:
            for base in sorted(self.index.get((rid, ordinal), ())):
                if base > position or position >= stop:
                    break
                key = (rid, ordinal, base)
                samples = self.blocks[key]
                end = min(stop, base + len(samples))
                if end <= position:
                    continue
                np.copyto(
                    dest[position - first : end - first], samples[position - base : end - base]
                )
                position = end
                self.blocks.move_to_end(key)
        return position
