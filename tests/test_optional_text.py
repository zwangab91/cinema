"""Structural and playback checks for initially hidden MP4 timed text."""
import io
from pathlib import Path
import shutil
from struct import pack
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from studio import optional_text as text


def box(kind, payload, extended=False):
    if extended:
        return pack(">I4sQ", 1, kind, len(payload) + 16) + payload
    return pack(">I4s", len(payload) + 8, kind) + payload


def track(track_id, version, flags=7):
    blob = bytearray(96 if version else 84)
    blob[:4] = pack(">I", flags | version << 24)
    offset = 20 if version else 12
    blob[offset:offset + 4] = pack(">I", track_id)
    return box(b"trak", box(b"tkhd", blob), extended=bool(version))


class Structure(unittest.TestCase):
    def test_exact_bit_change_both_versions(self):
        def movie(flags):
            return (box(b"ftyp", b"abcd") + box(b"moov", track(1, 0) +
                    track(11, 1, flags) + track(3, 0, flags) + box(b"free", b"tkhd")) +
                    box(b"mdat", b"moovtrak....tkhd"))
        dst = io.BytesIO()
        text._copy(io.BytesIO(movie(7)), dst, {3, 11})
        self.assertEqual(dst.getvalue(), movie(6))

    def test_bad_structure(self):
        for blob in (b"", b"trak", box(b"trak", b""), track(1, 0) * 2, track(1, 2),
                     track(0, 0), track(5, 0), track(1, 0)[:-1], box(b"trak", box(b"tkhd", b"")),
                     pack(">I4s", 1, b"free"), box(b"trak", box(b"tkhd", bytes(12))),
                     pack(">I4s", 0, b"trak"), track(1, 0) + b"X"):
            with self.subTest(size=len(blob)), self.assertRaises(ValueError):
                text._offsets(blob, {1})
        for blob in (box(b"mdat", b"") + box(b"moov", track(1, 0)), b"", box(b"moov", track(1, 0))[:-1]):
            with self.subTest(size=len(blob)), self.assertRaises(ValueError):
                text._copy(io.BytesIO(blob), io.BytesIO(), {1})

    def test_preexisting_destination_and_probe_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            p, q = Path(tmp) / "in.mp4", Path(tmp) / "out.mp4"
            old = box(b"moov", track(1, 0))
            p.write_bytes(old)
            with self.assertRaises(FileExistsError):
                text.optional_copy(p, p)
            forced = dict(codec_type="subtitle", codec_name="mov_text", id="0x1",
                          disposition=dict(forced=1, default=1))
            with patch.object(text, "_probe", return_value=[forced]), self.assertRaisesRegex(
                    ValueError, "No optional"):
                text.optional_copy(p, q)
            forced["disposition"]["forced"] = 0
            with patch.object(text, "_probe", side_effect=[[forced], []]), self.assertRaisesRegex(
                    ValueError, "metadata"):
                text.optional_copy(p, q)
            self.assertFalse(q.exists())
            self.assertEqual(p.read_bytes(), old)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg tools needed")
class RoundTrip(unittest.TestCase):
    def test_real_muxed_tracks_with_two_languages(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            src, dst, again = (d / name for name in ("in.mp4", "out.mp4", "same.mp4"))
            words = ["A short line", "有月光"]
            args = []
            for i, line in enumerate(words):
                path = d / f"{i}.srt"
                path.write_text(f"1\n00:00:00,100 --> 00:00:00,600\n{line}\n\n", encoding="utf-8")
                args += ["-i", str(path)]
            subprocess.run([
                "ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "color=s=64x36:d=1:r=24",
                *args, "-map", "0:v", "-map", "1:s", "-map", "2:s", "-c:v", "mpeg4", "-c:s", "mov_text",
                "-metadata:s:s:0", "language=eng", "-metadata:s:s:1", "language=zho",
                "-disposition:s:0", "default", "-movflags", "+faststart", str(src),
            ], check=True)
            before = src.read_bytes()
            self.assertEqual(text.optional_copy(src, dst), [2, 3])
            self.assertEqual(src.read_bytes(), before)
            self.assertEqual(sum(a != b for a, b in zip(before, dst.read_bytes())), 1)
            self.assertEqual(text.optional_copy(dst, again), [2, 3])
            self.assertEqual(dst.read_bytes(), again.read_bytes())
            for i, line in enumerate(words):
                out = subprocess.check_output([
                    "ffmpeg", "-v", "error", "-nostdin", "-i", str(dst), "-map", f"0:s:{i}", "-f", "srt", "-"
                ]).decode("utf-8")
                self.assertIn(line, out)
                self.assertIn("00:00:00,100 --> 00:00:00,600", out)
