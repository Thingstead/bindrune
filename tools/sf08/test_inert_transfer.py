"""Fabricated service snapshots, independent vector and in-memory ZIPs only."""
from dataclasses import replace
import hashlib
import io
from pathlib import Path
import struct
import tempfile
from unittest.mock import patch
import unittest
import zipfile

import yaml

from tools.sf08 import inert_probe as producer
from tools.sf08 import inert_reader as reader


class Pipe(io.BytesIO):
    def seek(self, *args):
        raise io.UnsupportedOperation()


def wrap(data=reader.GOLD, method=0, descriptor=False, name=producer.NAME, mode=0o100600):
    out = Pipe() if descriptor else io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        info = zipfile.ZipInfo(name)
        info.create_system = 3
        info.external_attr = mode << 16
        z.writestr(info, data, compress_type=method)
    return out.getvalue()


def attempt(raw):
    sha = "a"*40
    digest = hashlib.sha256(raw).hexdigest()
    pin = reader.Pin(sha, 2, "b"*64, 3, 4, 5, digest, len(raw), 1, 2, 3, 2+reader.DAY)
    seen = reader.Snapshot(pin, sha, f"bindrune-inert-v1-{sha}-3-1", (5,), 4,
                           True, True, True, True, True, True, True, False)
    return dict(pin=pin, before=seen, after=replace(seen, now=5),
                receipt=(3, 1, 4, 5, digest), chunks=[raw[:1], raw[1:]],
                statuses=(302, 200), headers=(500, 650), elapsed_ms=30,
                declared=len(raw), identity=True, full=True, forwarded=False,
                location="https://storage.example.invalid/fixture", destination="192.0.2.1",
                scratch_clean=True, disposal="expiry-confirmed")


class Inert(unittest.TestCase):
    def test_producer(self):
        self.assertEqual(producer.generate(), reader.GOLD)
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "private"
            owner = producer.stage(directory)
            path = directory / producer.NAME
            self.assertEqual(path.read_bytes(), reader.GOLD)
            self.assertEqual(path.stat().st_mode, 0o100600)
            with self.assertRaises(FileExistsError):
                producer.stage(directory)

            producer.cleanup(directory, "")
            self.assertEqual(path.read_bytes(), reader.GOLD)
            with self.assertRaises(ValueError):
                producer.cleanup(directory, "wrong")
            producer.cleanup(directory, owner)
            self.assertFalse(directory.exists())
            with patch.object(Path, "read_bytes", side_effect=OSError), self.assertRaises(OSError):
                producer.stage(directory)
            self.assertFalse(directory.exists())

    def test_disabled_manual_template(self):
        template = Path(__file__).with_name("inert-transfer.yml")
        workflow = yaml.load(template.read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(list(workflow["on"]), ["workflow_dispatch"])
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        self.assertEqual(list(workflow["jobs"]), ["transfer"])
        job = workflow["jobs"]["transfer"]
        self.assertTrue(job["if"].startswith("false &&"))
        checkout, stage, upload, cleanup = job["steps"]
        for step in (checkout, upload):
            self.assertRegex(step["uses"], r"^actions/[a-z-]+@[0-9a-f]{40}$")
        self.assertEqual(checkout["with"]["persist-credentials"], "false")
        self.assertEqual(upload["with"], {
            "compression-level": "0", "retention-days": "1", "if-no-files-found": "error",
            "overwrite": "false", "include-hidden-files": "false",
            "name": "bindrune-inert-v1-${{ github.sha }}-${{ github.run_id }}-1",
            "path": "${{ runner.temp }}/inert-v1/" + producer.NAME})
        self.assertEqual(cleanup["if"], "always()")

    def test_four_supported_frames(self):
        for method in (0, 8):
            for descriptor in (False, True):
                args = attempt(wrap(method=method, descriptor=descriptor))
                result = reader.verify(**args)
                self.assertTrue(result["simulated"])
                self.assertFalse(result["eligible"])
                self.assertEqual(result["framing"]["descriptor"], 16 if descriptor else 0)
                self.assertEqual(result["framing"]["method"], method)
        reader.verify(**(attempt(wrap()) | dict(statuses=(200,), headers=(16384,),
                                                declared=None, location=None, destination=None,
                                                disposal="removal-confirmed")))

    def test_resealed_substitution_and_framing(self):
        raw = wrap(descriptor=True)
        bad = [wrap(b"x"*154), wrap(b"x"*155, 8), wrap(b"x"*200000, 8),
               wrap(name="../file"), wrap(mode=0o120600), raw + b"x", raw[:-1],
               raw + raw, raw.replace(b"PK\x07\x08", b"PK\x07\x09")]
        for pos in (0, 4, 6, 8, 10, 14, 18, 22, 26, 28, 30, -22, -12, -6):
            bad.append(raw[:pos] + bytes([raw[pos] ^ 1]) + raw[pos+1:])
        for data in bad:
            with self.assertRaises(ValueError):
                reader.verify(**attempt(data))

    def test_deflate_and_flags(self):
        raw = wrap(method=8)
        start = len(raw) - 22 - 46 - len(reader.NAME)
        for delta, payload in ((1, raw[:start]+b"x"), (-1, raw[:start-1])):
            bad = bytearray(payload + raw[start:])
            for offset in (18, start+delta+20):
                struct.pack_into("<I", bad, offset, start+delta-30-len(reader.NAME))
            struct.pack_into("<I", bad, len(bad)-6, start+delta)
            with self.assertRaises(ValueError):
                reader.verify(**attempt(bytes(bad)))
        bad = bytearray(raw)
        bad[6] = bad[start+8] = 1
        with self.assertRaises(ValueError):
            reader.verify(**attempt(bytes(bad)))

    def test_identity_and_freshness(self):
        args = attempt(wrap())
        pin = args["pin"]
        reader.verify(**(args | dict(after=replace(args["after"], now=pin.expires-1))))
        with self.assertRaises(ValueError):
            reader.verify(**(args | dict(after=replace(args["after"], now=3))))
        for side in ("before", "after"):
            for field in reader.fields(pin):
                value = getattr(pin, field.name)
                altered = replace(pin, **{field.name: value+1 if type(value) is int else "x"})
                with self.assertRaises(ValueError):
                    reader.verify(**(args | {side: replace(args[side], pin=altered)}))
            for field in reader.fields(reader.Snapshot):
                if field.type is bool:
                    with self.assertRaises(ValueError):
                        reader.verify(**(args | {side: replace(args[side], **{field.name: None})}))
            for change in (dict(now=pin.expires), dict(now=1), dict(listing=(5, 6)),
                           dict(name="wrong"), dict(tip="f"*40), dict(expired=True)):
                with self.assertRaises(ValueError):
                    reader.verify(**(args | {side: replace(args[side], **change)}))
        for change in (dict(expires=3+reader.DAY), dict(attempt=True), dict(created=0),
                       dict(job=False), dict(size=65537), dict(owner=1), dict(sha="A"*40)):
            altered = replace(pin, **change)
            with self.assertRaises(ValueError):
                reader.verify(**(args | dict(pin=altered, before=replace(args["before"], pin=altered),
                                             after=replace(args["after"], pin=altered))))

    def test_transfer_and_cleanup(self):
        args = attempt(wrap())
        for change in (dict(statuses=(302,302,200)), dict(statuses=(302,206)),
                       dict(headers=(1,16385)), dict(elapsed_ms=30001), dict(identity=False),
                       dict(full=False), dict(declared=True), dict(forwarded=True), dict(destination="127.0.0.1"),
                       dict(location="https://storage.example.invalid@other.invalid/fixture"),
                       dict(location="https://storage.example.invalid/fixture#frag"),
                       dict(location="https://storage.example.invalid/%2f"),
                       dict(location="http://storage.example.invalid/fixture"),
                       dict(receipt=(3, True, 4, 5, args["pin"].digest)), dict(receipt=None),
                       dict(receipt=(3,1,4,5,"0"*64)), dict(chunks=[wrap()+b"x"]),
                       dict(chunks=[wrap()[:-1]]), dict(chunks=[wrap()[:-1]+b"x"]),
                       dict(scratch_clean=False), dict(disposal="404"), dict(disposal=None)):
            with self.assertRaises(ValueError):
                reader.verify(**(args | change))
