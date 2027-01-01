"""Offline inert-v1 comparison of synthetic normalized facts and bounded wire bytes.

No HTTP, authentication, extraction, execution or authority. Never supply live inputs.
"""
import base64
from dataclasses import dataclass, fields
import hashlib
import re
import struct
import zlib

# Independent golden vector from the literal ZIP32 specification.
GOLD = base64.b64decode(
    "UEsDBBQAAAAAAAAAIQCA/Ew/JgAAACYAAAAJAAAAcHJvYmUudHh0QmluZHJ1bmUgTTFhIGluZXJ0"
    "IHRyYW5zcG9ydCBwcm9iZSB2MQpQSwECFAMUAAAAAAAAACEAgPxMPyYAAAAmAAAACQAAAAAAAAAA"
    "AAAAgIEAAAAAcHJvYmUudHh0UEsFBgAAAAABAAEANwAAAE0AAAAAAA==")
NAME = b"bindrune-rehearsal-v1.zip"
DAY = 86400 * 10**9


def require(ok):
    if not ok:
        raise ValueError("inert transfer refused")


def positive(value):
    return type(value) is int and 0 < value < 2**63


@dataclass(frozen=True)
class Pin:
    sha: str
    workflow: int
    workflow_digest: str
    run: int
    job: int
    artifact: int
    digest: str
    size: int
    start: int
    created: int
    end: int
    expires: int
    repository: int = 1503681681
    owner: int = 22893356
    attempt: int = 1
    branch: str = "refs/heads/main"


@dataclass(frozen=True)
class Snapshot:
    pin: Pin
    tip: str
    name: str
    listing: tuple
    now: int  # exact UTC nanoseconds
    # Independently normalized assertions for one synthetic attempt.
    admitted: bool
    protected: bool
    complete_listing: bool
    sole_attempt: bool
    sole_upload: bool
    job_success: bool
    cleaned: bool
    expired: bool


def check_snapshot(expected, seen):
    require(type(seen) is Snapshot and type(seen.pin) is Pin)
    for f in fields(Pin):
        value = getattr(expected, f.name)
        actual = getattr(seen.pin, f.name)
        require(type(actual) is type(value) and actual == value)
    require(type(seen.tip) is str and seen.tip == expected.sha)
    require(type(seen.name) is str and
            seen.name == f"bindrune-inert-v1-{expected.sha}-{expected.run}-1")
    require(type(seen.listing) is tuple and seen.listing == (expected.artifact,)
            and positive(seen.listing[0]))
    require(all(v is True for v in (seen.admitted, seen.protected, seen.complete_listing,
                                    seen.sole_attempt, seen.sole_upload, seen.job_success,
                                    seen.cleaned)) and seen.expired is False)
    require(type(seen.now) is int and expected.end <= seen.now < expected.expires)


def inspect_zip(raw):
    # EOCD and central entry have fixed lengths. No signature searching.
    n = len(NAME)
    central = len(raw) - 22 - 46 - n
    require(central >= 30 + n)
    require(struct.unpack_from("<4s4H2IH", raw, len(raw)-22) ==
            (b"PK\x05\x06", 0, 0, 1, 1, 46+n, central, 0))
    sig, creator, version, flags, method, time, date, crc, packed, size, *tail = (
        struct.unpack_from("<4s6H3I5H2I", raw, central))
    require(sig == b"PK\x01\x02" and creator == 0x314 and version == 20
            and flags & ~0x808 == 0 and method in (0, 8) and size == 154)
    require(tail[:5] == [n, 0, 0, 0, 0] and tail[6] == 0
            and tail[5] in (0o100600 << 16, 0o100644 << 16))
    require(raw[central+46:-22] == NAME == raw[30:30+n])
    facts = (crc, packed, size)
    local = (0, 0, 0) if flags & 8 else facts
    require(struct.unpack_from("<4s5H3I2H", raw) ==
            (b"PK\x03\x04", version, flags, method, time, date, *local, n, 0))
    end = 30 + n + packed
    descriptor = struct.pack("<4s3I", b"PK\x07\x08", *facts) if flags & 8 else b""
    require(end + len(descriptor) == central and raw[end:central] == descriptor)
    data = raw[30+n:end]
    if method == 8:
        decoder = zlib.decompressobj(-15)
        try:
            data = decoder.decompress(data, 155)
        except zlib.error:
            raise ValueError("invalid deflate") from None
        require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail)
    require(len(data) == 154 and zlib.crc32(data) == crc and data == GOLD)
    return dict(method=method, flags=flags, creator=creator, version=version,
                time=time, date=date, crc=crc, packed=packed, size=size,
                attributes=tail[5], central=central, descriptor=len(descriptor))


def verify(pin, before, after, receipt, chunks, *, statuses, headers, elapsed_ms,
           declared, identity, full, location, destination, forwarded,
           scratch_clean, disposal):
    """Compare pre-pinned service facts, upload receipt and two independent snapshots."""
    require(type(pin) is Pin)
    for value, width in ((pin.sha, 40), (pin.digest, 64), (pin.workflow_digest, 64)):
        require(type(value) is str and re.fullmatch(f"[0-9a-f]{{{width}}}", value))
    require(all(positive(v) for v in (pin.repository, pin.owner, pin.workflow, pin.run,
                                      pin.job, pin.attempt, pin.artifact, pin.size)))
    require((pin.repository, pin.owner, pin.attempt, pin.branch) ==
            (1503681681, 22893356, 1, "refs/heads/main") and pin.size <= 65536)
    require(all(type(v) is int and v >= 0 for v in
                (pin.start, pin.created, pin.end, pin.expires)))
    require(pin.start <= pin.created <= pin.end < pin.expires <= pin.created + DAY)
    check_snapshot(pin, before)
    require(type(receipt) is tuple and receipt ==
            (pin.run, 1, pin.job, pin.artifact, pin.digest)
            and all(positive(v) for v in receipt[:4]) and type(receipt[4]) is str)
    require(type(statuses) is tuple and statuses in ((200,), (302, 200))
            and all(type(v) is int for v in statuses))
    require(type(headers) is tuple and len(headers) == len(statuses)
            and all(positive(v) and v <= 16384 for v in headers))
    require(type(elapsed_ms) is int and 0 <= elapsed_ms <= 30000)
    require(identity is True and full is True)
    require(simulated_route(statuses, location, destination, forwarded))
    require(declared is None or (positive(declared) and declared == pin.size))
    raw = bytearray()
    for chunk in chunks:
        require(type(chunk) is bytes and 0 < len(chunk) <= pin.size - len(raw))
        raw.extend(chunk)
    require(len(raw) == pin.size and hashlib.sha256(raw).hexdigest() == pin.digest)
    framing = inspect_zip(bytes(raw))
    check_snapshot(pin, after)
    require(after.now >= before.now and scratch_clean is True
            and disposal in ("expiry-confirmed", "removal-confirmed"))
    return dict(simulated=True, eligible=False, framing=framing, disposal=disposal)


def simulated_route(statuses, location, destination, forwarded):
    """Restricted test vocabulary. Only the reserved synthetic host is representable."""
    if forwarded is not False:
        return False
    if statuses == (200,):
        return location is None and destination is None
    if statuses != (302, 200) or type(location) is not str or len(location) > 16384:
        return False
    # Deliberately use a documentation-only address, never perform DNS or I/O.
    return (destination == "192.0.2.1" and
            re.fullmatch(r"https://storage\.example\.invalid(?::443)?/fixture(?:\?token=synthetic)?",
                         location) is not None)
