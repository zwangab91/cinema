"""A six-shot film for the tests of the model routes (tests/test_models.py): every kind of shot the plan tells apart.

    A01  a plain shot under a recited line
    A02  the lead changes pose (a second key frame the shot ends on)
    A03  a close-up in which the lead says a line on camera
    A04  carries on from A02's last pose; another speaker is heard, not seen
    A05  starts on a re-made picture and turns into its own
    A06  sixteen silent seconds: longer than some routes make

It has the names studio.timeline, studio.stills, studio.voice and studio.cli read from a film script.
"""
TITLE_ZH, TITLE_EN, SUBTITLE_EN = "试片", "Test Reel", "six shots"
AUTHOR_ZH, AUTHOR_EN = "佚名", "Anonymous"
SLUG = "demo"
FPS = 24
SIZE = (320, 180)

POEM = [
    (1, [("1a", "海客谈瀛洲，", "Seafarers speak of Yingzhou,", "海客谈营洲，"),
         ("1b", "烟涛微茫信难求；", "lost in mist and waves.", "烟涛微茫信难求；")]),
    (2, [("2a", "越人语天姥，", "But men of Yue tell of Tianmu.", "越人语天母，")]),
]
DELIVERY = {"default": "用低沉浑厚的声音朗诵古诗，语速缓慢。", 2: "用带着向往的语气朗诵古诗。"}
DIALOGUE = {
    "friend": dict(text="何日再会？", en="When shall we meet again?", voice="friend", style="中年文士，声音温厚。"),
    "libai_intro": dict(text="诸君，且听我一梦。", en="Friends, hear a dream of mine.", voice="libai", style="含笑说话，从容不迫。"),
}
LIBAI = "a lean 45-year-old poet of the Tang dynasty in an off-white robe"
STYLE_VIDEO = "Live-action, cinematic, photorealistic"
KEY = "D minor"
CUES = [
    dict(id="M1", first="A01", last="A03", bpm=56, prompt="guqin solo, xiao flute, sparse"),
    dict(id="M2", first="A04", last="END", bpm=72, key="D major", tail=0.0, prompt="heroic Chinese orchestra, dizi, drums"),
]
ACTS = [("act1", "一 · 试", "I — Test")]
RETOUCH = {}
CREDITS = dict(dur=8, lines_zh=["试片"], disclosure=("人工智能生成", "AI-generated"))


def S(id, dur, still, video, **kw):
    shot = dict(cam="push", fx=[], grade="neutral", amb=[], sfx=[], vo=None, vo_at=1.0, card=None, gloss=None,
                trans="cut", motion="", sound="", libai=False, say=None, reuse=None, still2=None, cut_on_pause=False,
                pose2=None, pre2=None, strike=None, recede=None, sun=None, match2=False, face=None)
    shot.update(kw)
    return dict(id=id, dur=dur, still=still, video=video, **shot)


SHOTS = {"act1": [
    S("A01", 5, "a misty sea at dawn", "A misty sea at dawn.", vo="1a", trans="fade_in", motion="Mist drifts."),
    S("A02", 5, "the poet at a banquet table", "The poet at a banquet table.", vo="1b", libai=True,
      pose2=("he raises his cup", 2.0, 1.5)),
    S("A03", 6, "close-up of the poet smiling", "The poet speaks to his friends.", vo="libai_intro", vo_at=1.5,
      libai=True, say=("libai", "诸君，且听我一梦。"), face=dict(at=(0.5, 0.4, 0.2), speak=True), trans="dissolve"),
    S("A04", 4, "", "The poet lowers his cup.", reuse="A02", vo="friend"),
    S("A05", 5, "a stone gate standing open on a mountain", "A stone gate opens.", vo="2a",
      pre2=("the gate is still shut", 2.0, 1.5)),
    S("A06", 16, "a mountain range under moving cloud", "Cloud moves over a mountain range.", cam="pull"),
]}


def all_shots():
    return [dict(s, act="act1") for s in SHOTS["act1"]]


def poem_parts():
    return {pid: dict(unit=unit, zh=zh, en=en, say=say) for unit, parts in POEM for pid, zh, en, say in parts}
