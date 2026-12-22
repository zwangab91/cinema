"""Exercise cloud authentication and access checks with no subprocesses, credentials or network."""
from concurrent.futures import ThreadPoolExecutor
import contextlib
import io
import os
import subprocess
import unittest
from unittest.mock import Mock, call, patch

from studio import edit_session, gcs, store

MODE = {"CINEMA_GCS_AUTH": "codex-oidc"}
CONFIG = {"project": "demo-project", "bucket": "unit-test"}
URL = gcs.STORAGE + "/upload/storage/v1/b/unit-test/o"


def answer(value):
    return subprocess.CompletedProcess([], 0, value)


class Auth(unittest.TestCase):
    def setUp(self):
        self.cli = self.enterContext(patch.object(gcs.subprocess, "run", return_value=answer(b"first\n")))
        self.bucket = gcs.open_bucket(CONFIG, env=MODE, backoff=0)

    def test_explicit_mode_and_no_signer(self):
        self.assertIsInstance(self.bucket.token, gcs.CodexToken)
        self.assertIsNone(self.bucket.signer)
        self.assertIsNone(gcs.open_bucket(CONFIG, env={}).token)
        self.assertEqual(gcs.open_bucket(CONFIG, env={"CINEMA_GCS_TOKEN": "legacy"}).token, "legacy")
        for env in [{**MODE, k: "conflict"} for k in (gcs.FAKE_ENV, "CINEMA_GCS_TOKEN", "CINEMA_STORE")] + [
                {"CINEMA_GCS_AUTH": "mistyped"}]:
            with self.assertRaises(gcs.StoreError):
                gcs.open_bucket(CONFIG, env=env)
        with self.assertRaises(gcs.StoreError):
            gcs.open_bucket(CONFIG, env=MODE, base="http://localhost")
        self.cli.assert_not_called()

    def test_optional_storage_attempts_are_local_to_cloud_mode(self):
        limit = "CINEMA_GCS_ATTEMPTS"
        self.assertEqual(self.bucket.retries, 6)
        self.assertEqual(gcs.open_bucket(CONFIG, env={**MODE, limit: " 44 "}).retries, 44)
        self.assertEqual(gcs.open_bucket(CONFIG, env={**MODE, limit: "21"}, retries=7).retries, 7)
        for invalid in ("0", "2.0", "four", "61", "-3", "100"):
            with self.assertRaisesRegex(gcs.StoreError, limit):
                gcs.open_bucket(CONFIG, env={**MODE, limit: invalid})
        plain = gcs.open_bucket(CONFIG, env={limit: "42"}, vercel=False, cloud_run=False)
        self.assertEqual(plain.retries, 6)
        self.cli.assert_not_called()

    def test_one_lookup_per_window_across_threads(self):
        now = [0]
        token = gcs.CodexToken("demo", clock=lambda: now[0])
        with patch.dict(os.environ, {"FAL_KEY": "private", "GEMINI_API_KEY": "private"}):
            with ThreadPoolExecutor(8) as workers:
                self.assertEqual(list(workers.map(lambda _: token(), range(40))), ["first"] * 40)
        self.cli.assert_called_once()
        args, options = self.cli.call_args
        self.assertEqual(args[0], ["gcloud", "--quiet", "--project=demo", "auth", "print-access-token"])
        self.assertFalse({"FAL_KEY", "GEMINI_API_KEY"} & options["env"].keys())
        self.assertEqual(options["stderr"], subprocess.DEVNULL)
        self.assertEqual(options["stdin"], subprocess.DEVNULL)
        self.assertEqual(options["env"]["CLOUDSDK_CORE_LOG_HTTP"], "false")
        self.cli.return_value = answer(b"second")
        now[0] += 241
        self.assertEqual(token(), "second")
        token.invalidate("first")
        self.assertEqual(token(), "second")
        self.assertEqual(self.cli.call_count, 2)

    def test_edit_gateway_uses_short_writes_and_large_verification_reads(self):
        data = b"x" * (gcs.STEP + 19)
        with patch.object(self.bucket, "_once", side_effect=[
                (200, {"Location": URL}, b""),
                (308, {"Range": f"bytes=0-{gcs.STEP-1}"}, b""),
                (200, {}, b'{"generation":"2"}')]) as send:
            self.bucket.upload("test", data)
        start, first, last = [req.args for req in send.call_args_list]
        self.assertIn("uploadType=resumable", start[1])
        self.assertIn("ifGenerationMatch=0", start[1])
        self.assertEqual([len(first[3]), len(last[3])], [gcs.STEP, 19])
        self.assertEqual(first[3] + last[3], data)
        chunks = []
        with patch.object(self.bucket, "_call", return_value=(206, {}, data)) as get:
            self.bucket.download("test", generation="2", size=len(data), sink=chunks.append)
        get.assert_called_once()
        self.assertEqual(get.call_args.kwargs["headers"], {"Range": f"bytes=0-{len(data)-1}"})
        self.assertEqual(chunks, [data])

    def test_explicit_transfer_sizes_and_ordinary_bucket_defaults(self):
        plain = gcs.open_bucket(CONFIG, env={}, vercel=False, cloud_run=False)
        self.assertEqual((plain.chunk, plain.small, plain.download_chunk), (gcs.CHUNK, gcs.SMALL, None))
        custom = gcs.open_bucket(CONFIG, env=MODE, small=70, chunk=2*gcs.STEP)
        self.assertEqual((custom.chunk, custom.small, custom.download_chunk), (2*gcs.STEP, 70, 2*gcs.STEP))
        with self.assertRaises(ValueError):
            gcs.open_bucket(CONFIG, env=MODE, download_chunk=-1)

    def test_no_credential_output_or_fallback_on_failure(self):
        for failure in [FileNotFoundError(), subprocess.TimeoutExpired(["private"], 1),
                        subprocess.CalledProcessError(1, ["private"], output=b"private")]:
            self.cli.side_effect = failure
            with self.assertRaises(gcs.Denied) as err:
                self.bucket.token()
            self.assertNotIn("private", str(err.exception))
        self.cli.side_effect = None
        for invalid in [b"", b"a\nb", b"bad header", b"a\x00b", b"\xff"]:
            self.cli.return_value = answer(invalid)
            with self.assertRaises(gcs.Denied):
                self.bucket.token()

    def test_401_during_resumable_upload_replays_only_rejected_piece(self):
        self.cli.side_effect = [answer(b"first"), answer(b"second")]
        headers = {"Content-Range": "bytes 0-2/3"}
        with patch.object(self.bucket, "_request", side_effect=[
                (401, {}, b""), (200, {}, b'{"size":"3"}')]) as send:
            result = self.bucket._send(URL, 3, lambda offset, n: b"abc", lambda n: None)
        self.assertEqual(result, {"size": "3"})
        one, two = [call.args for call in send.call_args_list]
        self.assertEqual(one[:-1], two[:-1])
        self.assertEqual(one[2]["Content-Range"], headers["Content-Range"])
        self.assertEqual((one[3], one[-1], two[-1]), (b"abc", "first", "second"))

    def test_unreachable_status_query_restarts_only_a_conditional_upload(self):
        self.bucket.retries = 2
        self.bucket.chunk = gcs.STEP
        data = b"x" * (gcs.STEP + 3)
        opened = (200, {"Location": URL}, b"")
        piece = (308, {"Range": f"bytes=0-{gcs.STEP - 1}"}, b"")
        failure = (503, {}, b"")
        first = [opened, piece, failure, failure, failure]
        seen = []
        with patch.object(self.bucket, "_once", side_effect=first + [
                opened, piece, (200, {}, b'{"generation":"7"}')]) as send:
            self.bucket.small = 0
            result = self.bucket.upload("clip", data, progress=seen.append)
        self.assertEqual(result, {"generation": "7"})
        self.assertEqual(seen, [gcs.STEP, 3])
        posts = [c.args[1] for c in send.call_args_list if c.args[0] == "POST"]
        self.assertEqual(len(posts), 2)
        self.assertEqual(posts[0], posts[1])
        self.assertIn("ifGenerationMatch=0", posts[1])
        with patch.object(self.bucket, "_once", side_effect=first):
            with self.assertRaisesRegex(gcs.StoreError, "did not say"):
                self.bucket.upload("clip", data, create_only=False)

    def test_incomplete_answer_with_no_new_bytes_is_bounded(self):
        self.bucket.retries = 2
        with patch.object(self.bucket, "_once", return_value=(308, {}, b"")) as send:
            with self.assertRaisesRegex(gcs.StoreError, "acknowledging"):
                self.bucket._send(URL, 3, lambda a, b: b"abc", lambda n: None)
        self.assertEqual(send.call_count, 3)

    def test_size_limit_resumes_in_smaller_pieces_at_confirmed_offset(self):
        size = 4 * gcs.STEP
        self.bucket.chunk = size
        content = b"a" * gcs.STEP + b"b" * (size - gcs.STEP)
        with patch.object(self.bucket, "_request", side_effect=[
                (413, {}, b""),
                (308, {"Range": f"bytes=0-{gcs.STEP - 1}"}, b""),
                (308, {"Range": f"bytes=0-{3 * gcs.STEP - 1}"}, b""),
                (200, {}, b'{"complete":true}')]) as send:
            result = self.bucket._send(URL, size, lambda i, n: content[i:i+n], lambda n: None)
        self.assertTrue(result["complete"])
        posted = [req.args[3] for req in send.call_args_list]
        self.assertEqual(list(map(len, posted)), [size, 0, 2 * gcs.STEP, gcs.STEP])
        self.assertEqual(b"".join(posted[2:]), content[gcs.STEP:])

    def test_size_limit_on_minimum_piece_is_terminal(self):
        with patch.object(self.bucket, "_request", return_value=(413, {}, b"")) as send:
            with self.assertRaises(gcs.StoreError):
                self.bucket._send(URL, gcs.STEP, lambda i, n: b"a" * gcs.STEP, lambda n: None)
            self.assertEqual(send.call_count, 1)

    def test_terminal_status_and_redaction(self):
        for status, count in [(401, 2), (403, 1)]:
            with patch.object(self.bucket, "_request", return_value=(status, {}, b"private")) as send:
                with self.assertRaises(gcs.Denied) as caught:
                    self.bucket.meta("check")
                self.assertEqual(caught.exception.status, status)
                self.assertNotIn("private", str(caught.exception))
                self.assertEqual(send.call_count, count)

    def test_untrusted_upload_location_rejected_before_token_lookup(self):
        for url in ["https://unrelated.invalid/x", "http://storage.googleapis.com/file",
                    "https://storage.googleapis.com@unrelated.invalid/", "https://storage.googleapis.com:8443/"]:
            with self.assertRaises(gcs.Denied):
                self.bucket._once("PUT", url)
        self.cli.assert_not_called()


class StorageCheck(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.cfg = dict(source="films/demo", cuts="films/edit", reviews="films/review",
                        source_version=3, slug="demo")
        self.st = Mock()
        self.b = self.st.b
        self.b.token = gcs.CodexToken("demo")
        self.probe = store.version_object("films", "other", 1)
        self.names = [self.probe]
        self.b.list.side_effect = self.listing
        self.b.meta.side_effect = self.lookup
        self.record = self.st.record.return_value = {"renders": {
            key: {"object": key, "generation": "1", "bytes": 12}
            for key in ["out/demo.mp4", "mix/vo.wav", "mix/music.wav", "mix/amb.wav", "mix/sfx.wav"]}}
        self.inspected = self.enterContext(patch.object(edit_session, "inspect_record"))

    def listing(self, prefix, delimiter=None):
        names = [name for name in self.names if name.startswith(prefix)]
        if delimiter == "/":
            return [], sorted({prefix + name[len(prefix):].split("/")[0] + "/" for name in names})
        return [{"name": name} for name in names], []

    def lookup(self, name):
        if name == self.probe:
            raise gcs.Denied(403, "expected")
        return {"size": "12", "generation": "1"}

    def test_read_only_default(self):
        edit_session.check_storage(self.st, self.cfg)
        self.inspected.assert_called_once_with(self.record, 3, True, self.cfg)
        self.assertEqual(self.b.meta.call_count, 6)
        self.assertEqual(self.st.latest_number.call_count, 2)
        self.b.upload.assert_not_called()

    def test_identity_probe_without_private_brief_or_writes(self):
        source = store.version_object("films", "demo", 1)
        self.names.append(source)
        with patch.dict(os.environ, MODE), patch.object(gcs, "open_bucket", return_value=self.b), \
                patch.object(edit_session, "settings") as read_brief:
            self.assertEqual(edit_session.main(["check-identity"]), 0)
        read_brief.assert_not_called()
        self.assertEqual(self.b.meta.call_args_list, [call(source), call(self.probe)])
        self.b.read.assert_not_called()
        self.b.download.assert_not_called()
        self.b.upload.assert_not_called()

    def test_empty_or_prefix_only_listing_cannot_confirm_a_denial(self):
        for names in ([], [self.probe + ".bak"]):
            self.names = names
            with self.subTest(names=names), self.assertRaisesRegex(ValueError, "No listed record"):
                edit_session.check_identity(self.b)
        self.b.meta.assert_not_called()

    def test_only_edit_archives_cannot_confirm_a_denial(self):
        self.names = [store.version_object("films", "demo", 1)]
        with self.assertRaisesRegex(ValueError, "No listed record"):
            edit_session.check_identity(self.b)
        self.b.meta.reset_mock()
        with self.assertRaisesRegex(ValueError, "No listed record"):
            edit_session.check_storage(self.st, self.cfg, True)
        self.b.meta.assert_not_called()
        self.b.upload.assert_not_called()

    def test_not_found_after_listing_is_inconclusive(self):
        self.b.meta.side_effect = None
        self.b.meta.return_value = None  # GCS 404
        with self.assertRaisesRegex(ValueError, "disappeared"):
            edit_session.check_storage(self.st, self.cfg, True)
        self.st.record.assert_not_called()
        self.b.upload.assert_not_called()

    def test_listing_denied_is_not_a_successful_scope_check(self):
        self.b.list.side_effect = gcs.Denied(403, "listing denied")
        with self.assertRaises(gcs.Denied):
            edit_session.check_identity(self.b)
        self.b.meta.assert_not_called()

    def test_standalone_probe_rejects_broad_access(self):
        self.names = [store.version_object("films", f"demo{i}", 1) for i in range(5)]
        with self.assertRaisesRegex(ValueError, "Unexpected read access"):
            edit_session.check_identity(self.b)
        self.assertEqual(self.b.meta.call_count, 4)

    def test_storage_skips_edit_paths_and_checks_other_areas(self):
        self.names.extend(store.version_object("films", film, 1) for film in ("demo", "edit", "review"))
        extra = store.version_object("experiments", "other", 1)
        self.names.append(extra)
        with self.assertRaisesRegex(ValueError, "Unexpected read access"):
            edit_session.check_storage(self.st, self.cfg, True)
        self.assertEqual(self.b.meta.call_args_list, [call(self.probe), call(extra)])
        self.st.record.assert_not_called()
        self.b.upload.assert_not_called()

    def test_expiry_is_not_a_successful_scope_check(self):
        self.b.meta.side_effect = gcs.Denied(401, "expired")
        with self.assertRaises(gcs.Denied):
            edit_session.check_identity(self.b)

    def test_no_writes_on_bad_generation_broad_access_or_wrong_identity(self):
        for fn in [lambda n: {**self.lookup(n), "generation": "2"},
                   lambda _: {"size": "12", "generation": "1"}]:
            self.b.meta.side_effect = fn
            with self.assertRaises(ValueError):
                edit_session.check_storage(self.st, self.cfg, True)
        self.b.token = "legacy"
        with self.assertRaises(ValueError):
            edit_session.check_storage(self.st, self.cfg, True)
        self.b.upload.assert_not_called()

    def test_missing_snapshot_and_checksum_mismatch_prevent_markers(self):
        self.b.meta.side_effect = lambda n: {**self.lookup(n), "metadata": {"sha256": "1"*64}}
        with self.assertRaisesRegex(ValueError, "checksum"):
            edit_session.check_storage(self.st, self.cfg, True)
        self.inspected.side_effect = ValueError("snapshot unavailable")
        self.st.record.return_value = None
        with self.assertRaisesRegex(ValueError, "unavailable"):
            edit_session.check_storage(self.st, self.cfg, True)
        self.b.upload.assert_not_called()

    def test_first_restore_checks_pinned_source_before_pulling(self):
        cfg = dict(self.cfg, source_lock="version-record")
        self.inspected.side_effect = ValueError("snapshot unavailable")
        self.st.record.return_value = None
        with patch.dict(os.environ, MODE), patch.object(edit_session, "settings", return_value=cfg), \
                patch.object(edit_session, "preflight"), patch.object(edit_session, "HOME") as home, \
                patch.object(store, "open_store", return_value=self.st), contextlib.redirect_stderr(io.StringIO()):
            home.__truediv__.return_value.exists.return_value = False
            self.assertEqual(edit_session.main(["restore"]), 1)
        self.st.record.assert_called_once_with("films", "demo", 3)
        self.st.pull.assert_not_called()
        self.b.upload.assert_not_called()

    def test_idempotent_marker_readback(self):
        self.b.upload.side_effect = [None, gcs.PreconditionFailed()]
        self.b.read.return_value = b"Cloud edit storage check v1\n"
        edit_session.check_storage(self.st, self.cfg, True)
        self.assertEqual([c.args[0] for c in self.b.upload.call_args_list],
                         ["films/edit/checks/oidc-v1.txt", "films/review/checks/oidc-v1.txt"])
        self.assertTrue(all(c.kwargs["create_only"] for c in self.b.upload.call_args_list))
        self.assertEqual(self.b.read.call_count, 2)
        self.b.upload.side_effect = gcs.PreconditionFailed()
        self.b.read.return_value = b"different"
        with self.assertRaisesRegex(ValueError, "No overwrite"):
            edit_session.check_storage(self.st, self.cfg, True)
