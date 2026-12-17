"""A cue is put in place as a new file (studio.score.put): a take that shares the cue's file on disk is left alone."""
import os
import pathlib
import tempfile
import unittest

from studio.score import put


class PutTest(unittest.TestCase):
    def test_a_take_sharing_the_cue_file_is_not_written_through(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "takes").mkdir()
            (d / "takes" / "M1_s1.wav").write_bytes(b"first take")
            os.link(d / "takes" / "M1_s1.wav", d / "M1.wav")          # the cue shares the take's file
            (d / "takes" / "M1_s2.wav").write_bytes(b"second take")
            put(d / "takes" / "M1_s2.wav", d / "M1.wav")
            self.assertEqual((d / "M1.wav").read_bytes(), b"second take")
            self.assertEqual((d / "takes" / "M1_s1.wav").read_bytes(), b"first take")
            self.assertEqual(sorted(p.name for p in d.iterdir()), ["M1.wav", "takes"])     # no temp file left


if __name__ == "__main__":
    unittest.main()
