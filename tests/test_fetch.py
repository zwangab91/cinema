"""studio.fetch: the names it knows, --help, and unknown names (offline: nothing is downloaded)."""
import pytest

from studio import fetch


def test_help_lists_every_name(capsys):
    fetch.main(["--help"])
    out = capsys.readouterr().out
    for name in ["fonts", "samples", *fetch.MODELS, *fetch.FILES, *fetch.HUB_FILES]:
        assert name in out


def test_face_models_for_eval_utils():
    files = dict((f, repo) for repo, f in fetch.HUB_FILES["opencv"])
    assert files == {"face_detection_yunet_2023mar.onnx": "opencv/face_detection_yunet",
                     "face_recognition_sface_2021dec.onnx": "opencv/face_recognition_sface"}


def test_unknown_name_stops_before_any_download():
    with pytest.raises(SystemExit) as e:
        fetch.main(["no-such-model"])
    assert "no-such-model" in str(e.value)
