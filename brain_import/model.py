"""Dataset-independent reader contract. All onsets are relative to recording start."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np


@dataclass
class Channel:
    name: str
    kind: str
    hz: float
    unit: str | None = None
    gain: float = 1.0
    offset: float = 0.0
    mapped: str | None = None
    details: dict = field(default_factory=dict)
    unit_source: str = "unknown"
    unit_confidence: str = "unknown"
    unit_reference: str | None = None


@dataclass
class Event:
    seconds: float
    code: str
    label: str | None = None
    duration: float | None = None
    details: dict = field(default_factory=dict)


@dataclass
class Recording:
    subject: str  # local-only token, pseudonymized by the writer
    part: str
    channels: list[Channel]
    # Each chunk is (first channel index, samples x contiguous channels).
    chunks: Iterable[tuple[int, np.ndarray]]
    events: list[Event] = field(default_factory=list)
    partition: str | None = None
    session: str | None = None
    run: str | None = None
    reference: str | None = None
    filters: str | None = None
    origin: str = "human"
    details: dict = field(default_factory=dict)
    companions: tuple[Path, ...] = ()


def matrix(x, width):
    x = np.asarray(x)
    if x.ndim != 2 or x.shape[1] != width:
        raise ValueError(f"Expected samples x {width}, got {x.shape}")
    return x


def named(names, kind, hz, unit=None):
    return [Channel(str(n).strip(), kind, float(hz), unit) for n in names]
