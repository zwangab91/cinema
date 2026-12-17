"""Download the models and fonts the studio uses into ``CINEMA_MODELS``.

    python -m studio.fetch            # everything (about 45 GB)
    python -m studio.fetch fonts samples depth-small clipseg
    python -m studio.fetch opencv        # the face models the eval_utils face checks need (YuNet, SFace)
    python -m studio.fetch --help        # the names it knows

All of it is openly licensed; see the table in the README.
"""
import re
import sys
import urllib.request

from . import models_dir

MODELS = {
    # name: (Hugging Face repo, files to keep or None for all)
    "klein4b": ("black-forest-labs/FLUX.2-klein-4B", None),
    "depth-small": ("depth-anything/Depth-Anything-V2-Small-hf", None),
    "clipseg": ("CIDAS/clipseg-rd64-refined", ["*.json", "*.txt", "model.safetensors"]),
    "qwen-tts-custom": ("Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice", None),
    "qwen-tts-design": ("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", None),
    "acestep-xl-turbo": ("ACE-Music/acestep-v15-xl-turbo-diffusers", None),
    "acestep-turbo": ("Runware/acestep-v15-turbo-diffusers", None),
    "whisper-turbo": ("openai/whisper-large-v3-turbo", ["*.json", "*.txt", "model.safetensors"]),
    "clap-music": ("laion/larger_clap_music_and_speech", ["*.json", "*.txt", "pytorch_model.bin"]),
    # weights only; the networks themselves are defined in studio/lpnets.py
    "liveportrait": ("KwaiVGI/LivePortrait", ["liveportrait/base_models/*.pth", "liveportrait/retargeting_models/*.pth", "liveportrait/landmark.onnx"]),
}

# single files that are not on the Hugging Face hub: name -> (url, file name)
FILES = {
    "raft": ("https://download.pytorch.org/models/raft_large_C_T_SKHT_V2-ff5fadd5.pth", "raft_large.pth"),
}

# single files from Hugging Face repos, kept together in one folder: name -> [(repo, file name)]
# opencv: the YuNet face detector and the SFace face embedder used by eval_utils (idscan, idstill, lookalikes,
# frames). These are the OpenCV Zoo's models, from its Hugging Face mirrors (Apache-2.0).
HUB_FILES = {
    "opencv": [("opencv/face_detection_yunet", "face_detection_yunet_2023mar.onnx"),
               ("opencv/face_recognition_sface", "face_recognition_sface_2021dec.onnx")],
}

# Google Fonts family -> {weight/style: file name}; all SIL Open Font License
FONTS = {
    "Noto Serif SC:wght@400;700": {"400": "NotoSerifSC-Regular.ttf", "700": "NotoSerifSC-Bold.ttf"},
    "Ma Shan Zheng": {"400": "MaShanZheng-Regular.ttf"},
    "EB Garamond:ital,wght@0,400;0,500;1,400": {"400": "EBGaramond-Regular.ttf", "500": "EBGaramond-Medium.ttf", "400i": "EBGaramond-Italic.ttf"},
    "Cormorant Garamond:ital,wght@0,500;1,500": {"500": "CormorantGaramond-Medium.ttf", "500i": "CormorantGaramond-MediumItalic.ttf"},
}


def fonts():
    out = models_dir() / "fonts"
    out.mkdir(parents=True, exist_ok=True)
    for family, files in FONTS.items():
        url = "https://fonts.googleapis.com/css2?family=" + family.replace(" ", "+")
        # an old user agent makes the API answer with whole TrueType files instead of sliced woff2
        css = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/4.0"})).read().decode()
        for block in re.findall(r"@font-face\s*{(.*?)}", css, re.S):
            weight = re.search(r"font-weight:\s*(\d+)", block).group(1)
            italic = "italic" in re.search(r"font-style:\s*(\w+)", block).group(1)
            name = files.get(weight + ("i" if italic else ""))
            src = re.search(r"url\((https://[^)]+\.ttf)\)", block)
            if name and src and not (out / name).exists():
                (out / name).write_bytes(urllib.request.urlopen(src.group(1)).read())
                print("font", name, flush=True)


def models(names):
    from huggingface_hub import hf_hub_download, snapshot_download
    for name in names:
        if name in HUB_FILES:
            for repo, fname in HUB_FILES[name]:
                hf_hub_download(repo, fname, local_dir=models_dir() / name)
                print("model", name, fname, "<-", repo, flush=True)
            continue
        if name in FILES:
            url, fname = FILES[name]
            (models_dir() / name).mkdir(parents=True, exist_ok=True)
            if not (models_dir() / name / fname).exists():
                urllib.request.urlretrieve(url, models_dir() / name / fname)
            print("model", name, "<-", url, flush=True)
            continue
        repo, patterns = MODELS[name]
        snapshot_download(repo, local_dir=models_dir() / name, allow_patterns=patterns, max_workers=8)
        print("model", name, "<-", repo, flush=True)


def main(argv=None):
    want = (argv if argv is not None else sys.argv[1:]) or ["fonts", "samples", *MODELS, *FILES, *HUB_FILES]
    if any(w in ("-h", "--help") for w in want):
        print(__doc__)
        print("names:", " ".join(["fonts", "samples", *MODELS, *FILES, *HUB_FILES]))
        return
    unknown = [w for w in want if w not in ("fonts", "samples", *MODELS, *FILES, *HUB_FILES)]
    if unknown:
        sys.exit(f"studio.fetch: unknown name(s) {' '.join(unknown)}; run with --help for the list")
    if "fonts" in want:
        fonts()
    if "samples" in want:
        from . import samples
        samples.fetch()
    models([w for w in want if w not in ("fonts", "samples")])


if __name__ == "__main__":
    main()
