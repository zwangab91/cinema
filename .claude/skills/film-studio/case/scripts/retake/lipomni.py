"""Round 7 lip sync: Omni takes of P07 and P08 paced like our recorded lines, so lipfit.py has little to re-time.

The comparison (lipcmp.py) found Omni's mouths the most natural, but its P08 spoke about 30% faster than our Li Bai,
and fitting our line to it sounded rushed. These takes ask for our lines' pace and phrase timing (measured on our
tracks: P07 太白兄 1.6-2.55, 此去吴越 3.5-4.65, 山高水远 5.2-7.0, 何日再会 7.6-9.15; P08 诸君 2.2-2.8,
且听我一梦 3.45-4.85). P07 is made from its new key frame (the friend's new face).

    TAKE=r7a python3 lipomni.py P07     # writes /dev/shm/rt/fs/r7_lip/omni_P07r7a.mp4, receipt in receipts.json
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import lipcmp  # noqa: E402

lipcmp.OUT = Path("/dev/shm/rt/fs/r7_lip")
lipcmp.RECEIPTS = lipcmp.OUT / "receipts.json"

HEAD = ("Live-action, cinematic, photorealistic historical epic set in Tang dynasty China, anamorphic lens, film grain. ")
TAIL = (" His lips, jaw and cheeks form every syllable naturally, with real teeth and tongue and small breaths between "
        "phrases; the lips close fully for the m and b sounds. A single continuous take with no cuts. Camera: static. "
        "Sound: only his voice, crickets and the quiet pavilion; no music. No subtitles, no captions and no on-screen "
        "text of any kind.")

lipcmp.OMNI_PROMPT["P07"] = HEAD + (
    "Over Li Bai's shoulder (his back to the camera at the right, still; he never turns), his friend at the left, the "
    "broad-faced man of about fifty in dark blue with a short grey-black beard, holds his celadon bowl, leans a little "
    "toward Li Bai and speaks to him in Mandarin Chinese, slowly, sadly and gently, in a low, weathered male voice, "
    "with long pauses between the phrases: at about 1.6 seconds \"太白兄，\" (about one second); a pause; at about 3.5 "
    "seconds \"此去吴越，\" (about one second); a pause; at about 5.2 seconds \"山高水远，\" (slowly, nearly two "
    "seconds); a pause; at about 7.6 seconds \"何日再会？\" (slowly, about one and a half seconds). When he has "
    "finished he closes his mouth and waits, eyes on Li Bai. Only he speaks. Behind him the white-bearded elder and the "
    "stout man in crimson listen, silent with mouths closed; lantern light flickers on their faces." + TAIL)

lipcmp.OMNI_PROMPT["P08"] = HEAD + (
    "Close-up of Li Bai, about forty-four, holding the small celadon bowl in the lantern-lit pavilion. For the first two "
    "seconds he looks down into the wine, where the moon's reflection trembles; then he lifts his eyes to his friends "
    "just left of the camera and speaks quietly and slowly in Mandarin Chinese, in a deep, calm, slightly hoarse male "
    "voice: at about 2.2 seconds \"诸君，\" (unhurried, about half a second), a short breath, then at about 3.4 seconds, "
    "slowly and warmly, \"且听我一梦。\" taking about one and a half seconds, drawing out the last word, with a small "
    "rueful half-smile. Then he is silent, mouth calmly closed. He keeps exactly the face, futou, long thin goatee and "
    "drooping moustache of the picture in every frame." + TAIL)

if __name__ == "__main__":
    lipcmp.submit("omni", sys.argv[1])
