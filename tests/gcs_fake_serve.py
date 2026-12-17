"""tests/gcs_fake.py's stand-in bucket as a server of its own, to rehearse a save, a verify or a pull with no real
bucket (docs/STORAGE.md). Objects are kept in memory and are gone when it stops.

    python tests/gcs_fake_serve.py        # prints CINEMA_GCS_FAKE=http://127.0.0.1:<port>, runs until stopped
    export CINEMA_GCS_FAKE=http://127.0.0.1:<port>
    python -m studio.store save films/<id> --what "rehearsal" [--work DIR --film-dir DIR]
    python -m studio.store verify films/<id>@1 --download
    python -m studio.store pull films/<id>@1 --work /dev/shm/pulled --film-dir /dev/shm/pulled_film
    python -m studio.webapp notes films/<id>@1

With CINEMA_GCS_FAKE set, studio.gcs.open_bucket talks to this server only (its bucket "test-bucket" and token
"test-token"); CINEMA_GCS_TOKEN, CINEMA_STORE and studio/store.json are not read. Unset it to use the real bucket.
"""
import os
import signal
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gcs_fake import Fake  # noqa: E402


def main():
    fake = Fake().start()
    # stopped with Ctrl-C or kill (a shell's background job ignores Ctrl-C unless it is put back)
    signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    print(f"CINEMA_GCS_FAKE={fake.base}", flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        fake.stop()
        print(f"stopped; {len(fake.objects)} objects were held", file=sys.stderr)


if __name__ == "__main__":
    main()
