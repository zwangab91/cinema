"""Slow a lip-synced line by the same 4 % that studio.mend slows its clip (round 7).

studio.mend puts back the frame a provider drops once a second (it made the clip at 25 frames a second and handed it
over at 24): the mended clip shows every one of its frames at 24 a second, so its picture runs 25/24 as long as the
provider's file and its own sound. A line laid on the clip with the provider's timing therefore leads the mouth more
and more (P07: about +6 frames by the middle of the line, measured with lipscore.py). This stretches the line by
exactly 25/24 (ffmpeg's rubberband filter: pitch and formants kept) and says where to lay it so that every moment of
it lands on the mended frame that shows it:

    a moment t seconds into the provider's clip is shown at 25 t / 24 in the mended clip.

    python3 mendline.py <line.wav> <onset frame in the provider's clip> <out.wav>

Prints JSON: the frame to lay the stretched line at (vo_at = frame / 24), the silence put in front of it so the
sub-frame part of the onset is kept, and the new length.
"""
import json
import subprocess
import sys

import numpy as np
import soundfile as sf

FPS, RATIO = 24, 25 / 24


def main():
    src, onset, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    info = sf.info(src)
    new_onset = onset * RATIO                       # in frames of the mended clip
    lay = int(np.floor(new_onset))
    pad = (new_onset - lay) / FPS                   # seconds of silence before the line
    tmp = out + ".stretch.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af",
                    f"rubberband=tempo={1 / RATIO:.6f}:transients=smooth:detector=soft:formant=preserved"
                    ":pitchq=quality:channels=together",
                    "-ar", str(info.samplerate), "-c:a", "pcm_f32le", tmp], check=True)
    y, sr = sf.read(tmp, dtype="float32")
    y = np.concatenate([np.zeros(int(round(pad * sr)), np.float32), y])
    subtype = info.subtype if info.subtype in ("PCM_16", "PCM_24") else "PCM_24"
    sf.write(out, y, sr, subtype=subtype)
    subprocess.run(["rm", "-f", tmp], check=True)
    print(json.dumps(dict(src=src, out=out, onset_frame_before=onset, onset_frame_after=round(new_onset, 3),
                          lay_frame=lay, vo_at=round(lay / FPS, 6), pad_s=round(pad, 5),
                          dur_before=round(info.duration, 4), dur_after=round(len(y) / sr, 4),
                          peak_before=float(np.abs(sf.read(src, dtype="float32")[0]).max()),
                          peak_after=float(np.abs(y).max()))))


if __name__ == "__main__":
    main()
