"""《梦游天姥吟留别》 — Dream Journey to Mount Tianmu: A Song of Farewell.

Single source of truth for the film: poem text, translation, shot list,
picture prompts (stills + video), sound design and music cues.

Everything downstream (narration, subtitles, stills, motion clips, score,
edit) is generated from the data in this file. Run ``python -m studio.cli
export films/tianmu`` to write shots.json / screenplay.md next to it.
"""

TITLE_ZH = "梦游天姥吟留别"
TITLE_EN = "Dream Journey to Mount Tianmu"
SUBTITLE_EN = "A Song of Farewell"
AUTHOR_ZH = "李白"
AUTHOR_EN = "Li Bai (701–762)"
SLUG = "tianmu"

FPS = 24
SIZE = (1920, 1080)

# --------------------------------------------------------------------------
# The poem.  22 units; each unit is one TTS utterance, split into the parts
# listed here.  ``say`` is the text handed to the TTS engine: rare or
# polyphonic characters are swapped for unambiguous homophones so the
# classroom readings come out right (天姥 mǔ, 天台 tāi, 剡 shàn, 渌 lù,
# 著 zhuó, 屐 jī, 暝 míng, 殷 yǐn, 澹 dàn, 訇 hōng, 觉 jué, 还 huán, 倒 dǎo).
# --------------------------------------------------------------------------
POEM = [
    # (unit, [(part id, text, english, tts text)])
    (1, [("1a", "海客谈瀛洲，", "Seafarers speak of Yingzhou, the isle of immortals —", "海客谈营洲，"),
         ("1b", "烟涛微茫信难求；", "lost in mist and surging waves, truly hard to find.", "烟涛微茫信难求；")]),
    (2, [("2a", "越人语天姥，", "But men of Yue tell of Tianmu:", "越人语天母，"),
         ("2b", "云霞明灭或可睹。", "through clouds and rosy haze, now bright, now dim, it may yet be seen.", "云霞明灭或可睹。")]),
    (3, [("3a", "天姥连天向天横，", "Tianmu joins the sky and sprawls across the heavens;", "天母连天向天横，"),
         ("3b", "势拔五岳掩赤城。", "it towers over the Five Peaks and overshadows Red Wall.", "势拔五岳掩赤城。")]),
    (4, [("4a", "天台四万八千丈，", "Tiantai, forty-eight thousand fathoms high,", "天胎四万八千丈，"),
         ("4b", "对此欲倒东南倾。", "seems to bow before it and topple to the southeast.", "对此欲导东南倾。")]),
    (5, [("5a", "我欲因之梦吴越，", "Longing for it, I dreamed of Wu and Yue —", "我欲因之梦吴越，"),
         ("5b", "一夜飞度镜湖月。", "in a single night I flew across the moon of Mirror Lake.", "一夜飞度镜湖月。")]),
    (6, [("6a", "湖月照我影，", "The lake moon cast my shadow on the water", "湖月照我影，"),
         ("6b", "送我至剡溪。", "and saw me all the way to Shan Stream.", "送我至善溪。")]),
    (7, [("7a", "谢公宿处今尚在，", "The lodge where Lord Xie once stayed still stands;", "谢公宿处今尚在，"),
         ("7b", "渌水荡漾清猿啼。", "clear waters ripple, and gibbons cry.", "路水荡漾清猿啼。")]),
    (8, [("8a", "脚著谢公屐，", "On my feet, Lord Xie's climbing clogs;", "脚灼谢公机，"),
         ("8b", "身登青云梯。", "I mounted the ladder of blue clouds.", "身登青云梯。")]),
    (9, [("9a", "半壁见海日，", "Halfway up the cliff I saw the sun rise from the sea;", "半壁见海日，"),
         ("9b", "空中闻天鸡。", "in the air I heard the Cock of Heaven crow.", "空中闻天鸡。")]),
    (10, [("10a", "千岩万转路不定，", "A thousand crags, ten thousand turns — no path was certain;", "千岩万转路不定，"),
          ("10b", "迷花倚石忽已暝。", "dazed by flowers, leaning on a rock, I found night had fallen.", "迷花倚石忽已明。")]),
    (11, [("11a", "熊咆龙吟殷岩泉，", "Bears roared and dragons moaned, shaking the rocks and springs;", "熊咆龙吟隐岩泉，"),
          ("11b", "栗深林兮惊层巅。", "the deep woods shuddered, the layered peaks trembled.", "栗深林兮惊层巅。")]),
    (12, [("12a", "云青青兮欲雨，", "Dark, dark the clouds, heavy with rain;", "云青青兮欲雨，"),
          ("12b", "水澹澹兮生烟。", "the waters heaved and breathed out mist.", "水淡淡兮生烟。")]),
    (13, [("13a", "列缺霹雳，", "Lightning split the sky — thunder —", "列缺霹雳，"),
          ("13b", "丘峦崩摧。", "and the hills came crashing down.", "丘峦崩摧。")]),
    (14, [("14a", "洞天石扉，", "The stone gates of the grotto-heaven", "洞天石扉，"),
          ("14b", "訇然中开。", "burst open with a roar.", "轰然中开。")]),
    (15, [("15a", "青冥浩荡不见底，", "A blue void, boundless and bottomless;", "青冥浩荡不见底，"),
          ("15b", "日月照耀金银台。", "sun and moon together blazed on terraces of silver and gold.", "日月照耀金银台。")]),
    (16, [("16a", "霓为衣兮风为马，", "Clad in rainbows, riding the wind,", "霓为衣兮风为马，"),
          ("16b", "云之君兮纷纷而来下。", "the lords of the clouds came streaming down.", "云之君兮纷纷而来下。")]),
    (17, [("17a", "虎鼓瑟兮鸾回车，", "Tigers plucked the zithers, phoenixes wheeled the chariots;", "虎鼓瑟兮，鸾回车，"),
          ("17b", "仙之人兮列如麻。", "the immortals stood in ranks, thick as hemp.", "仙之人兮列如麻。")]),
    (18, [("18a", "忽魂悸以魄动，", "Suddenly my soul shuddered, my spirit shook —", "忽魂悸以魄动，"),
          ("18b", "恍惊起而长嗟。", "I started up, and heaved a long sigh.", "恍惊起而长嗟。")]),
    (19, [("19a", "惟觉时之枕席，", "Waking, there was only my pillow and mat;", "惟决时之枕席，"),
          ("19b", "失向来之烟霞。", "the mist and rose-clouds of a moment past were gone.", "失向来之烟霞。")]),
    (20, [("20a", "世间行乐亦如此，", "So it is with every joy of this world:", "世间行乐亦如此，"),
          ("20b", "古来万事东流水。", "since ancient times, all things flow east like water.", "古来万事东流水。")]),
    (21, [("21a", "别君去兮何时还？", "I leave you now — who knows when I'll return?", "别君去兮何时环？"),
          ("21b", "且放白鹿青崖间，", "Let me loose a white deer among the green cliffs,", "且放白鹿青崖间，"),
          ("21c", "须行即骑访名山。", "and ride it, when I must go, to the great mountains.", "须行即骑访名山。")]),
    (22, [("22a", "安能摧眉折腰事权贵，", "How could I lower my brow and bend my waist to serve the high and mighty —", "安能摧眉折腰事权贵，"),
          ("22b", "使我不得开心颜！", "and never again wear an open, joyful face!", "使我不得开心颜！")]),
]

# How each unit should be delivered (TTS style instruction, Chinese).
DELIVERY = {
    "default": "用低沉浑厚、饱含感情的声音朗诵古诗，语速缓慢，吐字清晰，句读分明，抑扬顿挫。",
    1: "用低沉神秘、娓娓道来的语气朗诵古诗，语速缓慢，像在讲述一个遥远的传说。",
    2: "用低沉而带着向往的语气朗诵古诗，语速缓慢，吐字清晰。",
    3: "用雄浑豪迈、气势磅礴的声音朗诵古诗，语速缓慢，声音洪亮有力。",
    4: "用雄浑豪迈、气势磅礴的声音朗诵古诗，语速缓慢，声音洪亮有力。",
    5: "用轻柔悠远、如在梦中的语气朗诵古诗，语速缓慢，带着向往。",
    6: "用轻柔悠远、如在梦中的语气朗诵古诗，语速缓慢，声音温柔。",
    7: "用宁静怀古的语气朗诵古诗，语速缓慢，声音温和。",
    8: "用轻快而充满兴致的语气朗诵古诗，语速中等偏慢，吐字清晰。",
    9: "用惊叹、明亮开阔的语气朗诵古诗，语速缓慢，充满喜悦。",
    10: "用迷离恍惚的语气朗诵古诗，语速缓慢，后半句转为低沉。",
    11: "用低沉紧张、带着惊惧的声音朗诵古诗，语速缓慢，声音压低而有力。",
    12: "用低沉压抑、山雨欲来的语气朗诵古诗，语速很慢。",
    13: "用激昂有力、一字一顿的声音朗诵古诗，声音洪亮，如雷霆万钧。",
    14: "用激昂震撼的声音朗诵古诗，一字一顿，声音洪亮。",
    15: "用惊叹敬畏、辽阔悠远的语气朗诵古诗，语速缓慢。",
    16: "用欣喜赞叹、明亮飘逸的语气朗诵古诗，语速缓慢。",
    17: "用欣喜赞叹、华美庄严的语气朗诵古诗，语速缓慢。",
    18: "用突然惊醒、急促而怅惘的语气朗诵古诗，后半句长长叹息。",
    19: "用怅然若失、低沉落寞的语气朗诵古诗，语速很慢。",
    20: "用沧桑感慨、看透世事的语气朗诵古诗，语速很慢，声音低沉。",
    21: "用洒脱豪放、从容不迫的语气朗诵古诗，语速缓慢，声音开阔。",
    22: "用激昂愤慨、傲岸不屈的声音朗诵古诗，一字一顿，掷地有声，最后一句高亢有力。",
}

# Extra spoken lines (not in the poem).
DIALOGUE = {
    "eunuch": dict(text="圣上有旨——赐金，放还。", en="By imperial decree: a gift of gold — and leave to go home.",
                   voice="eunuch",
                   style="年老的宫廷宦官宣读圣旨，声音尖细而苍老，拖长声调，庄重威严，语速缓慢。"),
    "friend": dict(text="太白兄，此去吴越，山高水远，何日再会？",
                   en="Taibai, my friend — Wu and Yue lie beyond far mountains and rivers. When shall we meet again?",
                   voice="friend",
                   style="中年文士在离别的酒席上向好友发问，声音温厚，带着不舍，语速缓慢。"),
    "libai_intro": dict(text="诸君，且听我一梦。", en="Friends — hear a dream of mine.",
                        voice="libai",
                        style="微醺而洒脱的中年诗人含笑说话，声音低沉浑厚，从容不迫，语速缓慢。"),
}

# The film on paper (studio.cli export -> screenplay.md): the paragraph under the running time, and the name put
# before each spoken line of DIALOGUE.
SCREENPLAY = dict(
    intro="Every line of the poem is recited once, in order, over the shot that pictures it. "
          "The prologue and the three spoken lines outside the poem set the scene: "
          "Li Bai, dismissed from the court in 744, tells the dream to friends at a farewell banquet the following year.",
    speakers={"eunuch": "宦官 Eunuch", "friend": "友人 Friend", "libai_intro": "李白 Li Bai"},
)

# --------------------------------------------------------------------------
# Look.
# --------------------------------------------------------------------------
LIBAI = ("Li Bai, a lean 45-year-old Chinese man of the Tang dynasty with high cheekbones and bright, lively eyes, "
         "black hair tied in a topknot with a wooden hairpin and a few loose strands, a thin mustache and a long, thin, "
         "wispy black goatee reaching his chest, wearing a layered Tang dynasty scholar's robe of off-white silk with a "
         "crossed collar, very wide flowing sleeves and a pale grey-blue sash")
LIBAI_FAR = "a poet in flowing off-white Tang dynasty robes with his hair in a topknot"
STYLE_STILL = ("cinematic film still, photorealistic, shot on ARRI Alexa 65 with anamorphic lens, "
               "dramatic natural lighting, volumetric atmosphere, ultra detailed, 8k, film grain")
STYLE_VIDEO = "Live-action, cinematic, photorealistic historical epic set in Tang dynasty China, anamorphic lens, film grain"
NEGATIVE = ("cartoon, anime, illustration, painting, drawing, 3d render, cgi look, plastic skin, lowres, blurry, "
            "deformed hands, extra fingers, bad anatomy, watermark, text, logo, signature, modern clothing, "
            "modern buildings, cars, power lines")

# Annotations shown in the corner for classical terms (the "back to Chinese class" notes).
GLOSS = {
    "yingzhou": ("瀛洲：传说中的东海仙山", "Yingzhou: a fabled isle of immortals in the Eastern Sea"),
    "tianmu": ("天姥：天姥山，在今浙江新昌", "Mount Tianmu, in present-day Xinchang, Zhejiang"),
    "wuyue": ("五岳：泰、华、衡、恒、嵩　赤城：天台山南的赤色石山",
              "The Five Peaks: China's five sacred mountains · Red Wall: a crimson crag by Mount Tiantai"),
    "tiantai": ("天台：天台山，在今浙江天台", "Mount Tiantai, Zhejiang — neighbour of Tianmu"),
    "jinghu": ("镜湖：在今浙江绍兴", "Mirror Lake, in present-day Shaoxing"),
    "shanxi": ("剡溪：在今浙江嵊州，天姥山下", "Shan Stream, at the foot of Mount Tianmu"),
    "xiegong": ("谢公：谢灵运（385–433），山水诗的开创者", "Lord Xie: Xie Lingyun (385–433), father of Chinese landscape poetry"),
    "xiegongji": ("谢公屐：谢灵运登山所穿的活齿木屐", "Xie's clogs: his wooden climbing clogs with removable teeth"),
    "tianji": ("天鸡：传说日出时先鸣，天下之鸡皆随之而鸣", "The Cock of Heaven: it crows at sunrise, and every rooster on earth answers"),
    "lieque": ("列缺：闪电　霹雳：响雷", "Lieque: the lightning's cleft in the sky"),
    "dongtian": ("洞天：道教所说神仙居住的洞府", "Grotto-heaven: a hidden paradise of the Daoist immortals"),
    "yunzhijun": ("云之君：云中的神仙", "Lords of the clouds: the spirits who dwell in the clouds"),
    "bailu": ("白鹿：传说中仙人的坐骑", "The white deer: mount of the immortals"),
}

# --------------------------------------------------------------------------
# Music cues (all instrumental, traditional Chinese orchestra).
# first/last are shot ids ("CREDITS" = start of the end credits, "END" = their end); the
# lengths come from the timeline.  at = start offset, tail = seconds past the last shot,
# fin/fout = fades, gain = dB against the other cues (quiet solo cues down, tutti up),
# mood = what the take should feel like (used when ranking takes; see studio.score.MOODS).
# --------------------------------------------------------------------------
KEY = "D minor"
# Captions are tag lists, genre first: the music model follows these more closely than prose.
_FILM = "cinematic film score, instrumental"
_EPIC = "Chinese historical epic film score, instrumental"
CUES = [
    dict(id="M1", first="P01", last="P08", bpm=56, gain=-1.5, at=0.6, fin=3.0,
         mood=["sad and melancholy", "calm and peaceful", "tender and romantic"],
         prompt="Chinese traditional music, guqin solo, xiao bamboo flute, low zhonghu drone, bianqing stone chimes, pentatonic, "
                "sparse, austere, solemn, slow rubato, ancient Chinese court, " + _FILM),
    dict(id="M2", first="TITLE", last="A04", bpm=60, gain=-0.5, tail=1.6, fout=1.6,
         mood=["mysterious and suspenseful", "calm and peaceful", "tender and romantic"],
         prompt="Chinese traditional music, guzheng arpeggios, xiao bamboo flute melody, soft erhu, bianzhong bronze bells, pentatonic, "
                "mysterious, legend of a misty sea, slow and flowing, building anticipation, " + _FILM),
    dict(id="M3", first="A05", last="A08", bpm=66, gain=2.5, fin=0.03, tail=4.0, fout=4.0,
         mood=["epic and triumphant", "heroic and uplifting"],
         prompt="epic Chinese traditional orchestra, erhu section melody, soaring dizi bamboo flute, guzheng glissando, pipa, yangqin, "
                "suona, big dagu drums, gongs, pentatonic, majestic, grand, triumphant, towering mountains, " + _FILM),
    dict(id="M4", key="A minor", first="B01", last="B07", bpm=58, fin=3.0,
         mood=["tender and romantic", "calm and peaceful", "heavenly and ethereal"],
         prompt="Chinese traditional music, guzheng and erhu duet, tender xiao bamboo flute, shimmering yangqin, soft pipa, pentatonic, "
                "lyrical nocturne, moonlight on a lake, dreamlike, floating, slow, chamber ensemble, " + _FILM),
    dict(id="M5", key="G major", first="B08", last="B12", bpm=96, gain=1.0, fin=1.2,
         mood=["joyful and lively", "heroic and uplifting"],
         prompt="Chinese traditional music, dizi bamboo flute solo melody, lively folk dance, fast pipa, yangqin, erhu, light percussion, "
                "pentatonic, bright, joyful, playful, sunrise on the mountain, building to a triumphant climax, " + _FILM),
    dict(id="M6", first="C01", last="C06", bpm=54, gain=-1.0, fin=3.0, tail=1.0, fout=1.0,
         mood=["mysterious and suspenseful", "dark and ominous"],
         prompt="dark cinematic underscore, suspense, ominous low drone, slow deep dagu drum hits, eerie xun ocarina, bowed guqin harmonics, "
                "low string tremolo, sparse, tense, menacing, gathering storm, slowly rising dread, " + _EPIC),
    dict(id="M7", first="C07", last="C10", bpm=132, gain=3.0, fin=0.03, tail=3.0, fout=3.0,
         mood=["fast and intense", "epic and triumphant", "dark and ominous"],
         prompt="Chinese war drums and percussion ensemble, thunderous dagu drums, tanggu, gongs, cymbals, fast furious rhythm, "
                "pipa tremolo, piercing suona, violent storm, intense, epic action climax, " + _EPIC),
    dict(id="M8", key="D major", first="D01", last="D09", bpm=62, gain=1.5, at=0.8, fin=3.5, tail=0.9, fout=0.5,
         mood=["heavenly and ethereal", "epic and triumphant", "heroic and uplifting"],
         prompt="majestic, glorious Chinese traditional orchestra, bianzhong bronze bells, sheng, guzheng glissando, soaring erhu section "
                "and dizi bamboo flute melody, wordless choir, pentatonic, radiant, heavenly, triumphant, awe-inspiring, celestial palace, "
                "slow and grand, " + _EPIC),
    dict(id="M9", first="E02", last="E07", bpm=50, gain=-2.0, at=1.5, fin=3.5,
         mood=["sad and melancholy", "calm and peaceful"],
         prompt="Chinese traditional music, guqin solo, xiao bamboo flute, a single mournful erhu, pentatonic, sparse, desolate, quiet, "
                "long pauses, melancholy, resigned, grey dawn, very slow, intimate, " + _FILM),
    dict(id="M10", key="D major", first="F01", last="F07", bpm=72, gain=2.5, fin=2.5, tail=6.0, fout=7.0,
         mood=["heroic and uplifting", "epic and triumphant", "joyful and lively"],
         prompt="heroic Chinese traditional orchestra, erhu section and dizi bamboo flute melody, guzheng, galloping pipa, big dagu drums, "
                "gongs, pentatonic, noble, proud, free-spirited, uplifting, sweeping grand finale, " + _EPIC),
    dict(id="M11", key="D major", first="CREDITS", last="END", bpm=54, gain=-1.0, at=-2.0, fin=4.0, tail=0.0, fout=6.0,
         mood=["calm and peaceful", "tender and romantic"],
         prompt="Chinese traditional music, guqin solo, xiao bamboo flute, pentatonic, calm, serene, spacious, gentle, slow, "
                "a quiet farewell, peaceful ending, " + _FILM),
]


# --------------------------------------------------------------------------
# Shot list.
# --------------------------------------------------------------------------
def S(id, dur, still, video, cam="push", fx=(), grade="neutral", amb=(), sfx=(), vo=None, vo_at=2.0,
      card=None, gloss=None, trans="cut", motion="", sound="", libai=False, say=None, reuse=None,
      still2=None, cut_on_pause=False, pose2=None, pre2=None, strike=None, recede=None, sun=None, match2=False,
      face=None, **more):
    """One shot.

    still   – prompt for the photoreal key frame (SDXL-class models, ~60 words)
    video   – prompt for the motion clip (MiniMax H3 / Veo / Wan class models)
    motion  – what moves in the shot (appended to the video prompt)
    cam     – camera move preset used by the 2.5D renderer and named in the video prompt
    fx      – atmosphere effects for the 2.5D renderer
    amb/sfx – ambience beds and spot effects: (name, at_seconds, gain_db)
    vo      – poem part id ("5b") or dialogue key spoken over this shot, starting at vo_at
    say     – on-camera spoken line for lip-synced generation (H3 spokenLine)
    still2  – a different second picture the shot dissolves into (flame -> moon)
    pose2   – (what changes, at_seconds[, seconds the move takes[, at_seconds it is undone[, rocking[, again]]]]):
              the same picture re-made with one thing changed (an actor's pose, an animal, a door); the 2.5D
              renderer morphs to it at that moment, so that the move is seen to happen.  rocking = times
              per second the pose rocks part of the way back while it is held (laughter); again = seconds
              after which a move that is undone is made once more, one entry for each repeat (a paw plucking)
    pre2    – (what was different before, at_seconds, seconds the change takes): the same picture re-made
              as it was earlier (another light, a door still shut); the shot starts on it and changes
              into the picture at that moment
    strike  – what the picture looks like without its lightning: the picture itself is then shown only
              for the instant of each bolt (timed to the thunder in sfx), the re-made one in between
    recede  – (x0, y0, x1, y1, scale): with a pose2 that shows the same figure far away, the figure is not
              morphed but walks there: it is cut out of the picture and shrunk, at an even pace, from where
              its feet are (x0, y0, fractions of the frame) to where they are in the second picture (x1, y1),
              ending at `scale` times its size.  pose2's time and span say when it sets out and how long it takes.
              A dict of options may follow: wash – how far it pales into the haze (0.4); reach – how far from
              (x0, y0) parts of the figure may lie (0.02 of the width; more for a man and an animal side by side);
              hand – the part of the way after which it is handed over to the far figure of the second picture
              (0.86); gone=True – the second picture shows the place empty, and the figure simply walks on
    sun     – (x, y, radius, horizon), fractions of the frame (radius and horizon of its height): with a pre2
              that shows the sky before sunrise, the disc is lifted off the picture and rises from behind the
              horizon while the dark sky turns into the picture
    match2  – the re-made picture came out lighter, darker or tinted all over: bring its broad light and
              colour back to the picture's, so that only the intended change is seen in the morph
    face    – a close-up whose actor acts (studio.face): dict(at=(x, y, width)), roughly the middle of his face
              (the tip of the nose) as fractions of the frame's width and height, and its width from cheek to cheek
              as a fraction of the frame's width.  He blinks and his head is never quite still;
              with speak=True his lips move in time with the shot's spoken line; with a pose2 he goes to the
              second pose by turning his own head and changing his own expression (to= how far, 1 = all the
              way), instead of the picture being morphed.  smile= adds a smile with closed lips to the second
              pose, for one too faint for the model to read in the second picture, and grin= lifts the upper lip
              from the teeth as well (1 and 1 are a full smile).  sway= scales the idle movement of the head,
              lips=(closed, open) the range of the mouth while speaking, blink=False keeps the eyes open
    more    – any other field the studio reads, passed through as it is (this film's shots set none of them):
              ref_lead, still_lead, sheet, fix_sheet, refs (studio.stills, studio.plan), clip_in, flip, black,
              sub_top (studio.timeline, studio.edit), key_frame_checks, clip_checks (studio.cli export)
    """
    return dict(id=id, dur=dur, still=still, video=video, cam=cam, fx=list(fx), grade=grade, amb=list(amb),
                sfx=list(sfx), vo=vo, vo_at=vo_at, card=card, gloss=gloss, trans=trans, motion=motion,
                sound=sound, libai=libai, say=say, reuse=reuse, still2=still2, cut_on_pause=cut_on_pause, pose2=pose2,
                pre2=pre2, strike=strike, recede=recede, sun=sun, match2=match2, face=face, **more)


ACTS = [
    ("prologue", "序 · 长安", "Prologue — Chang'an"),
    ("act1", "一 · 传说", "I — The Legend"),
    ("act2", "二 · 入梦", "II — Into the Dream"),
    ("act3", "三 · 惊变", "III — The Storm"),
    ("act4", "四 · 仙境", "IV — The Realm of Immortals"),
    ("act5", "五 · 梦醒", "V — Waking"),
    ("act6", "六 · 留别", "VI — Farewell"),
]

SHOTS = {
    "prologue": [
        S("P01", 9,
          "aerial view of the Tang dynasty capital Chang'an at winter dawn, a vast grid city of walled wards and grey tiled roofs, "
          "the Daming Palace on a high terrace with grand timber halls and vermilion columns, light snow on the roofs, cold mist in the avenues, "
          "low golden sun, distant Qinling mountains",
          "A slow aerial approach over the Tang capital Chang'an at winter dawn: a vast grid of walled wards and grey tiled roofs dusted with snow, "
          "the Daming Palace rising on its terrace, mist lying in the avenues, low golden sunlight raking across the city.",
          cam="push", fx=["mist", "snow", "godrays", "birds"], grade="cold_gold", amb=["wind_cold"],
          sfx=[("drum_deep", 0.8, -6), ("drum_deep", 3.6, -9), ("bell_temple", 5.5, -10)],
          card=("唐 · 天宝三载　长安", "Chang'an, capital of Tang China — 744 AD"),
          trans="fade_in", motion="Mist drifts between the wards, snow falls lightly, flocks of birds cross the palace roofs.",
          sound="Cold wind over rooftops, a distant deep drum announcing the dawn, a temple bell."),
        S("P02", 9,
          "interior of a vast Tang dynasty imperial throne hall seen from high behind, hundreds of court officials in crimson and purple robes "
          "and black futou hats kneeling and bowing low in perfect rows on a polished stone floor, giant vermilion columns, "
          "shafts of cold light through tall lattice doors, incense smoke, one man in a pale robe standing upright at the back",
          "Inside the vast imperial audience hall, hundreds of officials in crimson and purple robes kneel in perfect rows and bow until their "
          "foreheads touch the polished stone floor. At the back, one man in a pale robe remains standing.",
          cam="ped_down", fx=["haze", "godrays"], grade="cold_gold", amb=["room_hall"],
          sfx=[("chime_stone", 1.0, -8), ("cloth_rustle", 2.2, -10), ("chime_stone", 6.0, -12)],
          motion="The rows of officials bow in a slow wave; incense smoke curls through shafts of light.",
          sound="Hushed hall ambience, the rustle of hundreds of silk robes, a stone chime struck once."),
        S("P03", 9,
          "medium close-up of " + LIBAI + ", standing straight among bowing officials in a dim palace hall, proud weary gaze, "
          "soft cold side light from lattice windows, crimson-robed court officials in black gauze hats blurred around him bent low from the waist "
          "with empty hands clasped in their sleeves, shallow depth of field",
          "Medium close-up of Li Bai standing straight while crimson-robed officials around him are bent low and out of focus. "
          "His gaze toward the throne is proud and weary; cold window light falls across one side of his face.",
          cam="push_slow", fx=["haze"], grade="cold_gold", amb=["room_hall"], libai=True,
          card=("李白，供奉翰林，不肯向权贵低头。", "Li Bai, poet of the Hanlin Academy, would not bow to the powerful."),
          pose2=("he has lifted his chin a little and one corner of his closed mouth has risen in a faint, ironic half-smile; his eyes still look "
                 "straight ahead, and his face, his moustache and his beard are exactly the same", 5.2, 0.9),
          face=dict(at=(0.497, 0.279, 0.099), smile=1.2),
          motion="He slowly lifts his chin; dust motes drift in the light.",
          sound="Hushed hall ambience, faint fabric movement."),
        S("P04", 9,
          "close-up of a red lacquer tray heaped with gold ingots held out by the hands of an old palace eunuch in a dark green silk robe, "
          "palace corridor with vermilion columns, cold window light glinting on the gold, shallow depth of field, a poet in a pale robe blurred in the background",
          "Close-up of a red lacquer tray heaped with gold ingots, held out by an old palace eunuch in dark green silk. "
          "Behind it, out of focus, Li Bai looks at the gold without reaching for it.",
          cam="push_slow", fx=["haze"], grade="cold_gold", amb=["room_hall"], vo="eunuch", vo_at=1.2,
          sfx=[("chime_stone", 0.3, -12)],
          motion="The eunuch extends the tray; light glints across the ingots; Li Bai gives a faint ironic smile.",
          sound="Quiet corridor ambience, the soft knock of gold shifting on lacquer."),
        S("P05", 10,
          "seen from behind, a lone poet in a flowing off-white robe walking out through a colossal vermilion palace gate with bronze studs "
          "into blinding winter daylight, his long shadow on the stone paving, palace guards with halberds at both sides, drifting snow, "
          "silhouette, symmetrical composition, epic scale",
          "From behind, Li Bai walks alone out through a colossal vermilion palace gate into blinding winter daylight. "
          "Guards with halberds stand motionless on both sides; snow drifts across the stone paving; he does not look back.",
          cam="push", fx=["snow", "bloom"], grade="cold_gold", amb=["wind_cold"],
          sfx=[("gate_boom", 6.5, -8)],
          card=("赐金放还 —— 他离开了长安。", "Paid off in gold and dismissed, he walked out of the capital."),
          pose2=("the man in the off-white robe has walked on through the gate and is now a much smaller figure far away in the bright light "
                 "beyond it, about to vanish into the glare; the guards and the gate are unchanged", 5.2, 10.4),
          recede=(0.5046, 0.868, 0.4974, 0.694, 0.299),
          motion="His robe and sash stream in the wind as he walks into the light; snow blows across the frame.",
          sound="Wind through the gateway, steady footsteps on stone, the heavy gate booming shut behind him."),
        S("P06", 9,
          "autumn dusk over a wide calm lake in the Shandong countryside, a wooden waterside pavilion with glowing paper lanterns, "
          "golden ginkgo and red maple trees, reeds, distant low hills, first stars and a rising full moon, warm lantern light reflected in the water, "
          "small figures gathered inside the pavilion",
          "Autumn dusk over a wide calm lake: a wooden waterside pavilion glows with paper lanterns under ginkgo and maple trees, "
          "a full moon rising over low hills, small figures gathered inside.",
          cam="push", fx=["mist", "leaves"], grade="amber_night", amb=["night_insects", "water_lap"],
          card=("次年秋　东鲁", "The following autumn — Donglu, in the east"), trans="dissolve",
          motion="Lantern reflections tremble on the water; leaves fall; mist slides over the lake.",
          sound="Crickets, water lapping against the pavilion posts, faint laughter and the clink of cups."),
        S("P07", 11,
          "inside a lantern-lit lakeside pavilion at night, a farewell banquet of Tang dynasty scholars in silk robes seated on mats around low lacquer tables "
          "set with a bronze wine ewer, small round celadon ceramic wine bowls and dishes of food, each man lifting a small celadon ceramic bowl in both hands "
          "toward a poet in an off-white robe seated at the centre, warm amber lantern light, deep blue night and moonlit lake behind them",
          "Inside the lantern-lit pavilion, scholars in silk robes sit on mats around low tables of wine and food. "
          "They raise their cups toward Li Bai, seated at the centre; one friend leans forward to speak to him.",
          cam="truck_r", fx=["haze_warm"], grade="amber_night", amb=["night_insects", "room_warm"],
          sfx=[("cup_clink", 0.6, -10)], vo="friend", vo_at=1.6,
          say=("friend", "太白兄，此去吴越，山高水远，何日再会？"),
          motion="Cups are raised; lantern light flickers on faces; sleeves move as the friend gestures toward the south.",
          sound="Crickets outside, low warm murmur of the company, cups set down on wood."),
        S("P08", 9,
          "close-up of " + LIBAI + ", smiling, cradling a small round shallow celadon ceramic wine bowl in the fingertips of one hand, the full moon reflected in the wine, "
          "warm lantern light on his face, deep blue night behind him, shallow depth of field",
          "Close-up of Li Bai smiling, a small celadon cup in his hand with the full moon reflected in the wine. "
          "Warm lantern light on his face, deep blue night behind.",
          cam="push_slow", fx=["haze_warm"], grade="amber_night", amb=["night_insects", "room_warm"], libai=True,
          vo="libai_intro", vo_at=2.2, say=("libai", "诸君，且听我一梦。"),
          pose2=("he has lifted his eyes from the cup and looks straight ahead at his friends, lips parted in mid-sentence, speaking with a slow warm smile", 2.1, 1.4, 6.0),
          face=dict(at=(0.507, 0.353, 0.161), speak=True),
          motion="He looks down into the cup, then up at his friends, and speaks with a slow smile; the moon trembles in the wine.",
          sound="Crickets, a quiet room, wine swirling in a cup."),
    ],
    "title": [
        S("TITLE", 11,
          "a sea of clouds at night under a huge full moon, distant dark mountain silhouettes rising through the clouds, "
          "silver-blue light, minimal composition with empty sky, Chinese ink wash mood",
          "A sea of clouds under a huge full moon, dark mountain silhouettes rising through it, silver-blue light, wide empty sky.",
          cam="push_slow", fx=["mist", "stars"], grade="moon_blue", amb=["wind_soft"], trans="dissolve_long",
          sfx=[("bell_bronze", 0.6, -8)],
          motion="Clouds drift slowly past the peaks.", sound="High soft wind."),
    ],
    "act1": [
        S("A01", 10,
          "night at a Tang dynasty harbour, weathered sailors and sea merchants sitting on the deck of a moored wooden junk around a glowing round paper lantern on a bamboo frame, "
          "an old sailor with a white beard pointing out toward the dark misty sea as he tells a tale, coiled ropes and nets, "
          "warm paper-lantern glow on their faces, fog over black water, moonlight",
          "Night on the deck of a moored wooden junk: weathered sailors and sea merchants sit around a lantern while an old white-bearded "
          "sailor points out toward the dark, misty sea, telling a tale.",
          cam="truck_l", fx=["fog", "haze_warm"], grade="sea_night", amb=["sea_calm"], vo="1a", vo_at=2.5,
          gloss="yingzhou", trans="dissolve",
          motion="The lantern sways; the old sailor's hand sweeps toward the horizon; fog rolls over the water.",
          sound="Water slapping the hull, creaking timber and rope, low voices."),
        S("A02", 11,
          "vast open ocean under heavy fog, rolling grey swells, far on the horizon a mirage of a fairy island with golden pavilions and pine trees "
          "half dissolved in mist, a tiny wooden junk with a single sail in the foreground, pale mysterious light breaking through the clouds",
          "Open ocean under heavy fog. Far off, a fairy island with golden pavilions and pines shimmers like a mirage, "
          "then thins and vanishes into the mist. A tiny junk rides the swells in the foreground.",
          cam="push_slow", fx=["fog_heavy", "fog_swallow"], grade="sea_grey", amb=["sea_swell", "wind_soft"], vo="1b", vo_at=2.5,
          motion="Grey swells roll; the island flickers and dissolves into fog; the junk rises and falls.",
          sound="Deep ocean swell, wind, a distant gull."),
        S("A03", 10,
          "terraced tea hills of Yue in southern China at golden hour, an old woodcutter carrying firewood and a fisherman in a straw hat "
          "standing and talking on an arched stone bridge over a river, the woodcutter with a bundle of sticks tied on his back, the fisherman pointing toward distant blue mountains in rosy haze, "
          "bamboo groves, a whitewashed village, warm light",
          "Golden hour in the land of Yue: on an arched stone bridge among tea terraces and bamboo, an old woodcutter and a fisherman "
          "in a straw hat talk, one pointing toward distant blue mountains in rosy haze.",
          cam="truck_r", fx=["mist", "godrays", "birds"], grade="warm_gold", amb=["stream", "birds_day"], vo="2a", vo_at=2.5,
          gloss="tianmu", trans="dissolve",
          motion="The woodcutter raises his arm toward the mountains; bamboo sways; the river slides under the bridge.",
          sound="A river under the bridge, birdsong, bamboo leaves in the breeze."),
        S("A04", 11,
          "a majestic distant mountain summit glimpsed through gaps in glowing rose and gold sunset clouds, the peak half hidden by drifting cloud, "
          "layers of blue ridges receding below, telephoto compression, atmospheric perspective",
          "Through glowing rose and gold clouds a distant summit appears, vanishes, and appears again as the clouds drift; "
          "blue ridges recede in layers beneath it.",
          cam="push_slow", fx=["clouds_pulse", "mist"], grade="rose_gold", amb=["wind_soft"], vo="2b", vo_at=2.5,
          motion="Clouds open and close over the summit, light brightening and dimming.",
          sound="High, soft wind."),
        S("A05", 12,
          "the colossal Mount Tianmu rising from a sea of clouds, its long jagged ridge stretching across the whole sky like a wall joined to heaven, "
          "sheer granite cliffs with clinging pines and thread-like waterfalls, a tiny temple for scale, low angle looking up, "
          "dramatic morning light, epic scale",
          "Mount Tianmu revealed: a colossal ridge rising from a sea of clouds and stretching across the entire sky like a wall joined to heaven. "
          "Sheer granite faces, clinging pines, thread-like waterfalls, a tiny temple for scale.",
          cam="tilt_up", fx=["mist", "godrays", "clouds_drift", "falls", "birds"], grade="epic_gold", amb=["wind_high"], vo="3a", vo_at=3.0,
          sfx=[("drum_deep", 0.2, -4), ("gong", 0.25, -10)], trans="cut",
          motion="The camera rises along the cliffs as clouds pour over the ridge line; birds wheel far below.",
          sound="Wind across a great height, the far roar of waterfalls."),
        S("A06", 11,
          "aerial view above the clouds, one gigantic mountain towering over five smaller sacred peaks, beside it a long natural escarpment of bare red sandstone rock, "
          "sheer crimson cliffs glowing in its shadow, wild and untouched, sunbeams through cloud, vast scale",
          "From above the clouds: one gigantic mountain towers over five lesser sacred peaks; a long red sandstone cliff, "
          "like a crimson city wall, lies in its shadow.",
          cam="arc_r", fx=["clouds_drift", "godrays"], grade="epic_gold", amb=["wind_high"], vo="3b", vo_at=2.5, gloss="wuyue",
          motion="The camera arcs around the great peak; its shadow slides across the red cliff; clouds stream past.",
          sound="Strong high-altitude wind."),
        S("A07", 11,
          "Mount Tiantai, an immensely tall sacred mountain with tiered Buddhist temples and pagodas on its slopes, a great waterfall pouring "
          "beneath a natural stone bridge, clouds wrapped around its waist, its summit lost in the sky, morning light",
          "Mount Tiantai: immensely tall, tiered temples and pagodas on its slopes, a great waterfall pouring beneath a natural stone bridge, "
          "clouds around its waist, the summit lost in the sky.",
          cam="ped_up", fx=["mist", "clouds_drift", "falls", "birds"], grade="epic_gold", amb=["waterfall_far", "wind_high"], vo="4a", vo_at=2.5, gloss="tiantai",
          motion="The camera climbs past temples and the waterfall toward the hidden summit; mist rises from the falls.",
          sound="A distant waterfall, wind, one temple bell."),
        S("A08", 11,
          "two giant mountains facing each other across a sea of clouds, the nearer one seeming to lean and bow toward the far taller peak "
          "in the southeast, clouds streaming sideways, dramatic low sun, epic wide shot",
          "Two giant mountains across a sea of clouds: the nearer one seems to lean and bow toward the far taller peak in the southeast, "
          "clouds streaming sideways as if the whole range were tilting.",
          cam="roll_cw", fx=["clouds_fast", "godrays"], grade="epic_gold", amb=["wind_high"], vo="4b", vo_at=2.5,
          sfx=[("rumble_low", 4.0, -14)],
          motion="The horizon slowly tilts; clouds race past the leaning mountain.",
          sound="Rushing wind and a deep, low rumble."),
    ],
    "act2": [
        S("B01", 10,
          "late night in a lantern-lit pavilion, " + LIBAI + ", leaning on a low table with his cheek on his hand, eyes half closed "
          "in a drunken reverie, an overturned small celadon ceramic wine bowl and a guttering candle in a bronze holder before him, "
          "two robed scholars slumped asleep against the pavilion posts in soft focus behind, "
          "warm candlelight and blue moonlight from the lake",
          "Late night in the pavilion. Li Bai leans on the low table, cheek on his hand, eyes closing in a drunken reverie; "
          "an empty cup and a guttering candle before him, friends asleep in soft focus behind.",
          cam="push_slow", fx=["haze_warm"], grade="amber_night", amb=["night_insects", "room_warm"], libai=True,
          vo="5a", vo_at=2.5, trans="dissolve_long",
          pose2=("his head has sunk a little lower onto his hand and his face has gone slack and peaceful in deep sleep, lips slightly parted; "
                 "he is still the only man at the table and nothing else has moved", 6.6, 2.4),
          motion="His eyelids sink; the candle flame leans and steadies; moonlight slides across the table.",
          sound="Crickets, slow breathing, the faint hiss of a candle."),
        S("B02", 9,
          "extreme close-up of a single candle flame in darkness, a soft golden halo, bokeh",
          "Extreme close-up of the candle flame in darkness. The flame swells, pales, and becomes an enormous full moon over a still lake.",
          still2="an enormous luminous full moon low over a perfectly still dark lake, thin silver clouds, its reflection a path of light on the water, night",
          cam="push", fx=["flame_to_moon"], grade="moon_blue", amb=["wind_soft"],
          sfx=[("bell_bronze", 3.8, -10), ("whoosh_soft", 3.2, -12)], trans="dissolve",
          motion="The flame brightens to white and resolves into the moon; the lake appears beneath it.",
          sound="The candle's hiss fades into a soft wind and a single bronze bell."),
        S("B03", 12,
          "a poet in flowing white robes flying through the night sky above a vast mirror-still lake, arms spread, long sleeves and sash "
          "streaming behind him, an enormous luminous full moon, moonlight glittering on the water, distant dark hills, "
          "seen from behind, small figure, dreamlike silver-blue",
          "Li Bai flies through the night sky above a vast mirror-still lake, arms spread, sleeves and sash streaming behind him, "
          "toward an enormous luminous moon. Seen from behind, small against the sky.",
          cam="push", fx=["stars", "mist", "wind_streaks"], grade="moon_blue", amb=["wind_flight"], vo="5b", vo_at=3.0, gloss="jinghu",
          motion="He glides forward and banks gently; his robes ripple; moonlight glitters across the water below.",
          sound="Rushing air, fabric fluttering, far below the faint lap of water."),
        S("B04", 10,
          "high angle view of a poet in white robes gliding low over a calm moonlit lake, his dark shadow and reflection on the silver water, "
          "the full moon reflected beside him, concentric ripples of light, minimalist composition",
          "High angle: Li Bai glides low over the calm moonlit lake, his shadow and reflection skimming the silver water "
          "beside the reflected moon.",
          cam="truck_r", fx=["water_shimmer", "mist"], grade="moon_blue", amb=["wind_flight", "water_lap"], vo="6a", vo_at=2.5,
          motion="Shadow and moon-reflection travel together across the water; ripples spread where his sleeve brushes the surface.",
          sound="Soft wind and the hush of water passing below."),
        S("B05", 10,
          "a winding river between steep forested hills at night under a full moon, the moon reflected along the stream, mist lying in the valley, "
          "a small figure in white robes drifting above the water following the stream, ancient Zhejiang landscape, silver-blue",
          "A winding stream between steep forested hills under the full moon; mist lies in the valley. "
          "A small white-robed figure drifts above the water, following the stream as the moon follows him.",
          cam="push", fx=["mist", "water_shimmer"], grade="moon_blue", amb=["stream", "night_insects"], vo="6b", vo_at=2.5, gloss="shanxi",
          motion="The camera follows him down the valley; the moon's reflection runs along the stream.",
          sound="A stream running over stones, night insects, soft wind."),
        S("B06", 11,
          "an ancient abandoned wooden lodge with a mossy tiled roof among bamboo and old pines beside a clear stream, moss-covered stone steps, "
          "plain bare weathered timber over the open doorway, pre-dawn blue light and mist, a poet in a white robe standing before the door seen from behind",
          "Pre-dawn blue light. An ancient wooden lodge with a mossy tiled roof stands among bamboo and old pines beside a clear stream. "
          "Li Bai, seen from behind, alights before its open door and looks up at the mossy eaves.",
          cam="push_slow", fx=["mist", "haze"], grade="dawn_jade", amb=["stream", "birds_dawn"], vo="7a", vo_at=2.5, gloss="xiegong",
          trans="dissolve",
          motion="He touches down softly on the steps; mist threads through the bamboo; a drop falls from the eaves.",
          sound="A stream, dripping water, the first birds before dawn."),
        S("B07", 10,
          "crystal clear green water rippling over pebbles in a mountain stream at dawn, overhanging branches, across the stream gibbons with long arms "
          "sitting in the trees calling, soft mist, emerald tones",
          "Crystal clear green water ripples over pebbles. Across the stream, long-armed gibbons sit in the misty trees and call.",
          cam="truck_l", fx=["water_shimmer", "mist"], grade="dawn_jade", amb=["stream", "birds_dawn"], vo="7b", vo_at=2.5,
          sfx=[("gibbon", 0.8, -13), ("gibbon", 6.5, -16)],
          motion="Light ripples over the stream bed; a gibbon swings from one branch to another and calls.",
          sound="Running water and the long rising calls of gibbons echoing in the valley."),
        S("B08", 9,
          "close-up of a pair of ancient Chinese wooden clog sandals standing on a mossy wooden porch: each is a flat thick wooden board with a plain cloth thong strap, "
          "raised on two upright rectangular wooden slats set crosswise under the sole, a man's hand in a white sleeve reaching down to them, "
          "dew, morning light, shallow depth of field",
          "Close-up on a mossy wooden porch: a pair of old wooden climbing clogs with two teeth under each sole. "
          "A hand in a white sleeve reaches down, and Li Bai steps into them.",
          cam="push_slow", fx=["haze"], grade="dawn_jade", amb=["stream", "birds_dawn"], vo="8a", vo_at=2.0, gloss="xiegongji",
          sfx=[("wood_knock", 5.6, -10), ("wood_knock", 6.3, -12)],
          motion="He slides his feet into the clogs and tightens the cords; the wooden teeth knock on the boards.",
          sound="Wood knocking on wood, cloth, birdsong."),
        S("B09", 12,
          "an impossibly steep stone stairway carved along a knife-edge mountain ridge climbing straight up into luminous blue clouds, "
          "a small figure in white robes climbing, twisted pines, sheer drops on both sides, morning light, low angle, vertigo, epic scale",
          "An impossibly steep stone stairway climbs a knife-edge ridge straight up into luminous blue clouds. "
          "A small white-robed figure climbs steadily, sheer drops on both sides.",
          cam="tilt_up", fx=["clouds_drift", "mist", "godrays"], grade="dawn_jade", amb=["wind_high"], vo="8b", vo_at=3.0,
          sfx=[("wood_knock", 0.8, -14), ("wood_knock", 1.5, -15), ("wood_knock", 2.2, -16)],
          pose2=("the small figure in white robes has climbed much higher and is now far up the stairway near its top, smaller in the distance", 6.0, 12.4),
          recede=(0.4967, 0.5938, 0.4948, 0.559, 0.37),
          motion="He climbs; clouds part above him to show the stairway continuing; pine branches toss in the wind.",
          sound="Wind on the ridge, clogs striking stone, his breath."),
        S("B10", 12,
          "halfway up a sheer cliff, a poet in white robes standing on a narrow ledge watching a huge red sun rise out of the sea beyond a sea of clouds, "
          "the whole sky vermilion and gold, long rays of light, the cliff face glowing, seen from behind",
          "Halfway up a sheer cliff, Li Bai stands on a narrow ledge, seen from behind, as a huge red sun rises out of the sea "
          "beyond the clouds and floods the sky vermilion and gold.",
          cam="pull", fx=["godrays", "bloom", "clouds_drift"], grade="vermilion", amb=["wind_high"], vo="9a", vo_at=3.0,
          sfx=[("gong", 0.4, -12)], trans="dissolve",
          pre2=("it is the moment before sunrise: the sun has not risen, there is no sun disc and there are no rays of light anywhere; the sky is dark violet "
                "and deep red with only a thin band of orange glow along the horizon, and the cliffs, the man and the sea of clouds are dim and blue-grey "
                "in the half-dark", 4.4, 5.0),
          sun=(0.4849, 0.3186, 0.1144, 0.43),
          motion="The sun lifts clear of the horizon; light races across the cloud sea and up the cliff; he raises a hand to shade his eyes.",
          sound="Open wind, far below the hush of the sea."),
        S("B11", 10,
          "a magnificent golden rooster with long shimmering tail feathers perched at the top of a gigantic ancient tree on a mountain summit, "
          "crowing toward the rising sun, sunrise clouds, backlit rim light, mythic",
          "At the top of a gigantic ancient tree on a summit, a magnificent golden rooster with long shimmering tail feathers "
          "stretches up and crows toward the rising sun.",
          cam="push", fx=["godrays", "bloom"], grade="vermilion", amb=["wind_high"], vo="9b", vo_at=4.2, gloss="tianji",
          pose2=("the rooster stands in exactly the same side-on position on the branch with the same long tail; only its neck is stretched upward "
                 "and its head is thrown back with the beak wide open, crowing", 0.9, 0.6, 3.1),
          sfx=[("rooster", 0.6, -5), ("rooster_far", 7.6, -14)],
          motion="The rooster beats its wings, throws back its head and crows; its tail feathers blaze in the backlight.",
          sound="A great ringing cockcrow rolling across the sky, answered faintly from far away."),
        S("B12", 8,
          LIBAI + ", standing on a mountain ridge at sunrise, arms open, head thrown back laughing with joy, "
          "wind blowing his robes and hair, a sea of clouds below, golden backlight, medium shot",
          "Medium shot: Li Bai on the ridge at sunrise, arms open, head thrown back, laughing with joy as the wind tears at his robes and hair.",
          cam="arc_l", fx=["godrays", "bloom"], grade="vermilion", amb=["wind_high"], libai=True,
          pose2=("he has thrown his head further back with his eyes shut, laughing at the sky; his arms stay spread exactly as before", 2.2, 0.7, 6.6, 2.3),
          motion="He spreads his arms and laughs; sleeves and hair whip in the wind; clouds flow below.",
          sound="Wind and his open laughter echoing."),
    ],
    "act3": [
        S("C01", 11,
          "aerial view of a labyrinth of countless jagged rock pinnacles and winding mountain paths, stone steps twisting between cliffs, "
          "strange twisted pines, drifting mist, a small figure in white robes walking, late afternoon light",
          "From above: a labyrinth of countless jagged pinnacles, stone steps twisting and doubling back between cliffs, mist drifting through. "
          "A small white-robed figure walks, turns, and turns again.",
          cam="arc_r", fx=["mist", "clouds_drift", "birds"], grade="warm_gold", amb=["wind_soft", "birds_day"], vo="10a", vo_at=2.5, trans="dissolve",
          motion="He follows a path that bends back on itself; mist closes one way and opens another.",
          sound="Wind among rocks, a few birds, footsteps on stone."),
        S("C02", 11,
          "a poet in white robes leaning against a mossy boulder, gazing at strange luminous mountain flowers, azaleas and orchids glowing in the last light, "
          "behind him the valley already sinking into deep blue dusk, dreamlike",
          "Li Bai leans against a mossy boulder, lost in gazing at strange luminous flowers. Behind him the light drains from the valley; "
          "when he looks up it is already dusk.",
          cam="push_slow", fx=["petals"], grade="neutral", amb=["wind_soft", "night_insects"], vo="10b", vo_at=2.5,
          pre2=("it is still late afternoon and the whole scene is lit by warm golden sunlight: the boulder, his robe and the flowers are sunlit, "
                "the sky is pale gold and the far mountains are bright and hazy; the flowers do not glow", 5.8, 4.4),
          motion="Petals drift; the warm light fades to blue; he lifts his head and realises night has fallen.",
          sound="Soft wind; birdsong thins out and night insects begin."),
        S("C03", 10,
          "night in a mountain ravine, a huge black bear standing on a rock roaring beside a thundering waterfall, in the dark pool below "
          "the coils of a Chinese dragon stirring under the water with glowing eyes, spray, cold blue-black, terrifying",
          "Night in a ravine. A huge black bear rears on a rock and roars beside a thundering waterfall; in the black pool below, "
          "the coils of a dragon stir beneath the surface, eyes glowing.",
          cam="push", fx=["mist", "shake_small", "spray", "falls"], grade="storm", amb=["waterfall_near", "wind_strong"], vo="11a", vo_at=3.2,
          sfx=[("bear_roar", 0.5, -4), ("dragon_moan", 5.8, -5)], trans="cut",
          pre2=("both bears have their mouths shut and their heads lowered, silent; everything else is unchanged", 0.7, 0.5), match2=True,
          motion="The bear roars, spray flying; the water bulges as the dragon turns; pebbles jump on the rocks.",
          sound="A bear's roar, the waterfall, then a long deep moan from under the water that shakes the stones."),
        S("C04", 10,
          "a dark ancient forest shuddering in a violent wind, birds bursting from the treetops, leaves flying, towering layered peaks above "
          "with falling rocks, a poet in white robes looking up in alarm, stormy dusk light",
          "The deep forest shudders in a violent wind: birds burst from the treetops, leaves fly, rocks fall from the layered peaks above. "
          "Li Bai looks up in alarm.",
          cam="handheld", fx=["leaves_fast", "shake_small", "birds"], grade="storm", amb=["wind_strong", "forest_roar"], vo="11b", vo_at=2.5,
          sfx=[("rockfall", 5.5, -10)],
          motion="Trees thrash; a flock of birds erupts; he staggers and looks up as stones clatter down.",
          sound="Roaring wind in the trees, wings, falling stones."),
        S("C05", 10,
          "towering black-blue storm clouds piling up over dark mountains, heavy with rain, strange dark teal light, "
          "curtains of rain beginning in the distance, ominous wide shot",
          "Black-blue storm clouds pile up over the dark mountains, heavy with rain; curtains of rain begin to fall in the distance.",
          cam="push_slow", fx=["clouds_fast", "rain_light"], grade="storm", amb=["wind_strong", "rain_light"], vo="12a", vo_at=2.5,
          sfx=[("thunder_far", 6.5, -8), ("drum_deep", 0.6, -10), ("drum_deep", 5.0, -9), ("drum_deep", 8.6, -8)],
          motion="Clouds boil and thicken; the light sinks to dark teal; rain veils the far ridges.",
          sound="Rising wind, the first rain, distant thunder."),
        S("C06", 10,
          "a dark mountain lake with heaving restless water, white mist and vapour rising from the surface, black cliffs all around, "
          "eerie dim light, low angle close to the water",
          "Low over a dark mountain lake: the water heaves restlessly and white mist rises from its surface between black cliffs.",
          cam="truck_l", fx=["fog_rise", "water_shimmer", "rain_light"], grade="storm", amb=["water_heavy", "rain_light"], vo="12b", vo_at=2.5,
          # a slow drum that quickens into the first thunderclap of the next shot
          sfx=[("drum_deep", 1.4, -8), ("drum_deep", 5.2, -7), ("drum_deep", 6.8, -6), ("drum_deep", 7.9, -6), ("drum_deep", 8.7, -5),
               ("drum_deep", 9.3, -5), ("drum_deep", 9.75, -4)],
          motion="Slow black swells; vapour lifts and thickens until it veils the cliffs.",
          sound="Heavy water moving, rain on the surface, low thunder."),
        S("C07", 9,
          "a gigantic bolt of lightning splitting a black sky above jagged mountain peaks, blinding white light illuminating storm clouds and rain, "
          "a tiny figure in white robes on a ridge, dramatic",
          "A gigantic bolt of lightning splits the black sky above jagged peaks, blinding white, lighting the storm clouds from within. "
          "A tiny white-robed figure stands on a ridge.",
          cam="handheld", fx=["lightning", "rain", "shake_small"], grade="storm", amb=["rain_heavy", "wind_strong"], vo="13a", vo_at=1.8,
          strike="there is no lightning at all: the bolt and its glare are gone, the storm clouds are black and heavy, and the mountains lie in dim blue-grey gloom under driving rain",
          sfx=[("thunder_crack", 0.3, -1), ("thunder_crack", 5.2, -4)], trans="flash",
          motion="Lightning forks again and again; rain drives sideways; each flash freezes the mountains in white.",
          sound="An ear-splitting crack of thunder, driving rain."),
        S("C08", 10,
          "mountain peaks collapsing in a storm, huge cliffs breaking apart, an avalanche of boulders and dust plunging into a gorge, "
          "lightning-lit rain, a poet in white robes shielding himself with his sleeve on a ledge, cataclysm",
          "The mountains give way: cliffs split and slide, an avalanche of boulders and dust plunges into the gorge in lightning-lit rain. "
          "On a ledge, Li Bai shields his face with his sleeve.",
          cam="handheld", fx=["shake_heavy", "dust", "rain", "lightning"], grade="storm", amb=["rain_heavy", "wind_strong"], vo="13b", vo_at=3.0,
          strike="there is no lightning at all: the bolts and their glare are gone and the sky is black storm cloud; the avalanche, the dust, the rain and the man are unchanged",
          sfx=[("rockfall", 0.2, -2), ("rumble_low", 0.0, -3), ("thunder_crack", 6.0, -6)],
          motion="A whole cliff face shears off and falls; dust boils up; the ground shakes.",
          sound="The roar of collapsing rock, thunder, wind."),
        S("C09", 12,
          "through settling dust and mist, a colossal pair of ancient stone doors set into a sheer cliff face, hundreds of feet tall, "
          "carved with dragons and cloud patterns, a thin line of golden light glowing in the crack between them, "
          "a tiny man in white robes standing before them, dark storm light, awe",
          "As dust and mist settle, a colossal pair of stone doors stands revealed in the cliff, hundreds of feet tall, carved with dragons "
          "and clouds. A thin line of golden light glows in the crack between them. Li Bai stands tiny before them.",
          cam="tilt_up", fx=["dust", "mist", "glow_seam"], grade="storm", amb=["wind_soft", "rumble_bed"], vo="14a", vo_at=4.0, gloss="dongtian",
          trans="dissolve", sfx=[("rumble_low", 8.5, -7)],
          pose2=("the two stone doors have swung further apart: the gap between them is three times as wide and brilliant golden light pours through it "
                 "over the man", 10.2, 3.2),
          motion="Dust clears from the carvings; the seam of light pulses; small stones trickle down the doors.",
          sound="Settling rubble, a deep sub-bass hum from behind the stone."),
        S("C10", 12,
          "colossal stone doors in a cliff swinging open, blinding golden light and luminous clouds pouring out through the widening gap, "
          "rays of light cutting through dust, a tiny silhouette of a man in robes before the gate, epic and awe-inspiring",
          "The colossal stone doors crack apart and swing open with a boom; blinding golden light and luminous cloud pour through the widening gap, "
          "rays cutting through the dust. Li Bai is a tiny silhouette before it.",
          cam="push", fx=["bloom_grow", "dust", "godrays", "shake_small", "white_out"], grade="gold_burst", amb=["rumble_bed"], vo="14b", vo_at=2.4,
          sfx=[("stone_boom", 0.15, 0), ("rumble_low", 0.2, -4), ("bell_bronze", 8.5, -8)],
          motion="The doors grind open; light floods out and swallows the frame; his robes blow back in the radiant wind.",
          sound="Stone grinding on stone, a huge resonant boom, then a rising shimmer."),
    ],
    "act4": [
        S("D01", 12,
          "a boundless azure void beyond a stone threshold, endless luminous blue sky above and below with no ground, drifting clouds far beneath, "
          "a poet in white robes standing at the edge of a cliff looking into infinity, celestial light, vast emptiness",
          "Beyond the gate: a boundless azure void, luminous sky above and below with no ground, clouds drifting far beneath. "
          "Li Bai stands at the stone threshold looking into infinity.",
          cam="push", fx=["clouds_drift", "bloom"], grade="celestial", amb=["air_celestial"], vo="15a", vo_at=3.5, trans="white_in",
          motion="He steps to the edge; clouds drift far below his feet; light breathes through the blue.",
          sound="A vast, soft, airy stillness with a faint shimmering tone."),
        S("D02", 13,
          "floating celestial palaces and terraces of gold and silver standing on islands of cloud, the sun and the crescent moon both shining "
          "in the same sky, radiant light, rainbow halos, waterfalls of light, a Chinese Daoist heaven, epic wide shot",
          "Palaces and terraces of gold and silver float on islands of cloud. The sun and the moon shine together in the same sky, "
          "ringed with rainbow halos; waterfalls of light pour between the terraces.",
          cam="arc_r", fx=["bloom", "godrays", "sparkle", "clouds_drift", "falls", "cranes"], grade="celestial", amb=["air_celestial"], vo="15b", vo_at=3.5,
          sfx=[("bell_bronze", 0.5, -8), ("bell_bronze", 2.0, -11)],
          motion="The camera arcs past the terraces; sun and moon glint on gold and silver; cloud islands drift.",
          sound="Soft celestial air, distant bronze bells."),
        S("D03", 8,
          LIBAI + ", walking across a bridge of light and cloud toward golden palaces, his face lit with wonder, golden rim light, medium shot",
          "Medium shot: Li Bai walks across a bridge of light and cloud toward the golden palaces, his face open with wonder.",
          cam="truck_r", fx=["bloom", "sparkle"], grade="celestial", amb=["air_celestial"], libai=True,
          pose2=("he has turned his head to look up to the other side, his lips parted in wonder", 4.0, 0.42),
          face=dict(at=(0.507, 0.247, 0.083), to=0.3),
          motion="He walks slowly, looking up and around; light moves across his face; cloud curls around his feet.",
          sound="Soft celestial air, his footsteps silent."),
        S("D04", 12,
          "Chinese celestial deities, the lords of the clouds, wearing flowing robes woven of rainbow light, riding the wind through the sky "
          "with long ribbons streaming, graceful and luminous among bright clouds",
          "The lords of the clouds appear: celestial figures in flowing robes woven of rainbow light ride the wind itself across the sky, "
          "ribbons streaming behind them.",
          cam="truck_l", fx=["bloom", "sparkle", "wind_streaks"], grade="celestial", amb=["air_celestial", "wind_soft"], vo="16a", vo_at=3.0,
          gloss="yunzhijun",
          motion="They sweep past on the wind, robes and ribbons rippling with shifting colour.",
          sound="A rushing, musical wind and the flutter of silk."),
        S("D05", 12,
          "a great procession of hundreds of celestial beings in flowing bright robes descending from the upper sky in a spiral through golden clouds, "
          "banners and ribbons, seen from below, rays of light",
          "Seen from below: hundreds of celestial beings in bright flowing robes descend from the upper sky in a great spiral through golden clouds, "
          "banners and ribbons trailing.",
          cam="ped_down", fx=["bloom", "godrays", "sparkle"], grade="celestial", amb=["air_celestial"], vo="16b", vo_at=3.0,
          motion="The procession spirals down toward the camera, figure after figure emerging from the light.",
          sound="Silk in the wind, faint chimes."),
        S("D06", 8,
          "a majestic white tiger sitting on a cloud terrace behind a guzheng, a very long flat rectangular wooden Chinese zither with many strings "
          "and small bridges that lies horizontally on a low stand like a table, one great paw of the tiger resting on its strings, "
          "a celestial palace behind, golden light, mythic, detailed fur",
          "On a cloud terrace a majestic white tiger sits before a long ancient zither and plucks its strings with one great paw.",
          cam="push_slow", fx=["bloom", "sparkle"], grade="celestial", amb=["air_celestial"], vo="17a", vo_at=4.0, cut_on_pause=True,
          sfx=[("zither_pluck", 1.0, -8), ("zither_pluck", 2.55, -9)],
          pose2=("the tiger has raised its right front paw a little above the strings with the claws spread, about to pluck them",
                 0.55, 0.36, 1.0, None, (1.55,)),
          motion="The tiger's paw draws across the strings; its tail curls; the strings shimmer.",
          sound="Deep resonant zither notes plucked one by one."),
        S("D07", 9,
          "luan phoenixes with long iridescent tail feathers pulling a jade and gold chariot wheeling through luminous clouds, "
          "celestial riders, streaming ribbons, radiant light",
          "Luan phoenixes with long iridescent tails draw a chariot of jade and gold, wheeling it round through luminous cloud.",
          cam="arc_l", fx=["bloom", "sparkle", "wind_streaks"], grade="celestial", amb=["air_celestial", "wind_soft"],
          sfx=[("phoenix_cry", 1.5, -10)],
          motion="The phoenixes bank and the chariot swings round in a wide arc, feathers flashing.",
          sound="Great wings beating, a high clear phoenix cry, chariot bells."),
        S("D08", 12,
          "countless immortals in flowing robes standing in endless ranks on tiers of cloud terraces and golden stairways, "
          "thousands of figures receding into radiant haze, banners, a vast celestial court, epic wide shot from above",
          "A vast celestial court: countless immortals stand in endless ranks on tiers of cloud terraces and golden stairways, "
          "thousands of figures receding into radiant haze.",
          cam="pull", fx=["bloom", "godrays", "sparkle", "cranes"], grade="celestial", amb=["air_celestial"], vo="17b", vo_at=3.0,
          sfx=[("bell_bronze", 0.4, -9), ("gong", 6.0, -14)],
          motion="The camera pulls back to reveal rank upon rank; all of them turn toward Li Bai.",
          sound="A vast soft presence, bells, the murmur of a multitude."),
        S("D09", 9,
          LIBAI + ", laughing with pure joy, raising a jade cup among smiling celestial beings in rainbow robes, golden light, "
          "petals of light falling, close-up",
          "Close-up: Li Bai, laughing with pure joy, raises a jade cup among smiling celestial beings in rainbow robes as petals of light fall.",
          cam="push_slow", fx=["bloom", "sparkle", "petals"], grade="celestial", amb=["air_celestial"], libai=True,
          pose2=("he has lifted the jade cup high in a toast and tilted his head back, laughing with his eyes closed", 4.2, 0.45),
          face=dict(at=(0.488, 0.303, 0.121), to=0.5),
          motion="He lifts the cup in a toast and laughs; petals of light fall around him.",
          sound="Laughter, soft bells — the happiest moment of the dream."),
    ],
    "act5": [
        S("E01", 8,
          "", "The radiant vision shudders and fractures like a reflection in broken water: cracks of darkness spread across the golden clouds, "
          "the jade cup falls from Li Bai's hand, and the light drains away.",
          reuse="D09", cam="handheld", fx=["fracture", "shake_small", "black_out"], grade="celestial", amb=["rumble_bed"], vo="18a", vo_at=1.0,
          sfx=[("shatter", 0.6, -3), ("heartbeat", 0.2, -6), ("heartbeat", 1.6, -6), ("heartbeat", 3.0, -8)], trans="cut",
          motion="The image splinters and collapses into darkness.",
          sound="A sharp crystalline shatter, two heavy heartbeats, silence."),
        S("E02", 10,
          LIBAI + ", jolting awake on a bamboo mat in a dim wooden room at grey dawn, half sitting up, startled wide eyes, "
          "one hand on his chest, cold blue-grey light from a paper window, a burnt-out candle",
          "Grey dawn in a dim wooden room. Li Bai jolts awake on a bamboo mat, half sits up with wide startled eyes, a hand on his chest — "
          "then his shoulders sink and he lets out a long sigh.",
          cam="handheld", fx=["haze"], grade="grey_dawn", amb=["room_cold", "birds_dawn_sparse"], libai=True, vo="18b", vo_at=3.0,
          pose2=("his shoulders have sunk, his eyes are lowered and half closed, his hand has dropped to the mat, he exhales a long weary sigh, breath misting in the cold air", 5.4, 0.5),
          trans="fade_in_fast",
          motion="He starts up, gasping, looks around the empty room, and exhales a long breath that shows in the cold air.",
          sound="A gasp, cloth and bamboo creaking, then a long sigh in a silent room."),
        S("E03", 11,
          "close-up of a rectangular wooden headrest pillow and a woven bamboo sleeping mat in cold grey dawn light, a man's hand in an off-white sleeve "
          "resting on the mat, beside it a small celadon ceramic wine bowl lying on its side and a short burnt-out white candle in a small bronze candlestick, "
          "muted colours, stillness",
          "Close-up in cold grey light: a wooden pillow, a woven bamboo mat, his hand resting on it; beside it a burnt-out candle stub "
          "and an overturned wine cup.",
          cam="truck_r", fx=["haze"], grade="grey_dawn", amb=["room_cold"], vo="19a", vo_at=2.5,
          pose2=("the candle has just gone out: there is no flame, the wick is black and a thin thread of grey smoke rises from it", 6.2, 1.6),
          motion="His fingers press the mat as if to make sure it is real; a last thread of smoke rises from the candle.",
          sound="Near silence; one distant bird."),
        S("E04", 11,
          "view through an open wooden lattice window onto a grey misty lake at dawn, plain and empty, a poet in a pale robe seen from behind "
          "looking out, muted desaturated colours, melancholy",
          "Through an open lattice window: a plain grey lake in morning mist. Li Bai, seen from behind, looks out. "
          "For a moment the rose-gold clouds of the dream shimmer over the water, then fade to grey.",
          cam="push_slow", fx=["mist", "ghost:A04"], grade="grey_dawn", amb=["room_cold", "water_lap"], vo="19b", vo_at=2.5,
          motion="The ghost of rose-gold cloud appears over the lake and dissolves; only mist remains.",
          sound="Water lapping, a faint breeze through the window."),
        S("E05", 12,
          "a poet in a pale robe walking alone along a riverbank at dawn, tall reeds, a lantern pavilion behind him, thin mist, "
          "pale gold light just touching the horizon, wide shot",
          "Wide shot at dawn: Li Bai walks alone along the riverbank through tall reeds, the pavilion where his friends still sleep behind him, "
          "pale gold light just touching the horizon.",
          cam="truck_l", fx=["mist", "godrays", "birds"], grade="grey_gold", amb=["river", "birds_dawn"], vo="20a", vo_at=3.0, trans="dissolve",
          motion="He walks slowly; reeds bend in the breeze; the first light spreads along the water.",
          sound="A broad river moving, reeds, dawn birds."),
        S("E06", 13,
          "a great river flowing east toward the rising sun, broad shining water stretching to the horizon, fallen flower petals and leaves "
          "drifting on the current, distant sails, golden light on the water, low angle",
          "Low over a great river flowing east toward the rising sun: broad shining water to the horizon, fallen petals and leaves "
          "carried away on the current, distant sails.",
          cam="push", fx=["water_shimmer", "petals_water", "godrays"], grade="grey_gold", amb=["river"], vo="20b", vo_at=3.0,
          motion="The current carries petals past the camera toward the sun; light breaks on the ripples.",
          sound="The steady rush of a great river."),
        S("E07", 8,
          "", "On the surface of the river the memory of the throne hall appears — the rows of bowing officials rippling in the water — "
          "and is carried away downstream.",
          reuse="E06", cam="push_slow", fx=["ripple_memory:P02", "water_shimmer"], grade="grey_gold", amb=["river"],
          sfx=[("chime_stone", 2.0, -12)],
          motion="The reflection of the court wavers, breaks apart and flows away.",
          sound="The river; a single distant stone chime."),
    ],
    "act6": [
        S("F01", 12,
          "morning on a country road beside a lake under willow trees, a Tang dynasty Chinese poet in an off-white robe with his hair in a topknot, "
          "a straight sword at his hip and a cloth-wrapped bundle tied across his back, bowing with cupped hands in farewell to five Chinese gentlemen scholars, "
          "all men, in long round-collared Tang robes and black futou gauze hats, who bow in return, golden morning light, long shadows",
          "Morning on the lakeside road under willows. Li Bai, sword at his hip and a bundle on his back, clasps his hands and bows "
          "in farewell to his friends, who bow in return.",
          cam="truck_r", fx=["godrays", "leaves", "birds"], grade="clear_gold", amb=["birds_day", "wind_soft"], vo="21a", vo_at=3.0, trans="dissolve",
          motion="They bow to one another; a friend grips his forearm; willow branches sway in the light.",
          sound="Birdsong, wind in the willows, the rustle of robes."),
        S("F02", 12,
          "a pure white deer with antlers standing on a ledge among towering green cliffs and waterfalls, mist, lush moss and pines, sunbeams, "
          "mythical and serene, the deer lifting its head",
          "Among towering green cliffs and waterfalls, a pure white deer with antlers stands on a mossy ledge in a shaft of sun and lifts its head.",
          cam="push_slow", fx=["mist", "godrays", "sparkle", "falls"], grade="jade_gold", amb=["waterfall_far", "birds_day"], vo="21b", vo_at=3.0,
          gloss="bailu",
          pose2=("the deer has raised its head high and turned it to look straight into the camera, ears pricked forward", 6.0, 0.45),
          motion="The deer raises its head and looks toward the camera; mist drifts across the cliffs.",
          sound="A far waterfall, birds, a soft hoof on stone."),
        S("F03", 13,
          "a poet in white robes riding a white deer along a high mountain trail toward great misty peaks, seen from behind, pines, a sea of clouds, "
          "golden light, epic journey",
          "Seen from behind: Li Bai rides the white deer along a high mountain trail toward great misty peaks, pines on either side, "
          "a sea of clouds below, golden light ahead.",
          cam="push", fx=["mist", "godrays", "clouds_drift", "birds"], grade="clear_gold", amb=["wind_high", "birds_day"], vo="21c", vo_at=3.0,
          motion="The deer steps lightly along the trail; his robes sway; the peaks ahead emerge from cloud.",
          sound="Hooves on a stone path, wind, birds."),
        S("F04", 10,
          "in a vast Tang dynasty imperial hall, court officials in crimson robes bowing low to the floor on both sides, one man in a pale robe "
          "walking away from the throne down the centre toward bright open doors, his back to the court, shafts of light",
          "Memory of the throne hall: officials in crimson bow low on both sides while Li Bai, alone, turns his back on the throne "
          "and walks down the centre toward the bright open doors.",
          cam="pull", fx=["haze", "godrays"], grade="cold_gold", amb=["room_hall"], vo="22a", vo_at=1.5, trans="dissolve",
          pose2=("the man in the pale robe has walked on down the centre and is now a much smaller figure far away, standing in the bright "
                 "open doorway, seen from behind; the bowing officials, the hall and the light are unchanged", 5.4, 11.4),
          recede=(0.505, 0.836, 0.4944, 0.7295, 0.576, dict(wash=0.1, hand=0.93)),
          motion="He walks steadily away from the throne; no one else lifts his head.",
          sound="Echoing footsteps in a silent hall."),
        S("F05", 12,
          "close-up of " + LIBAI + ", on a mountain summit, wind blowing his hair and beard, proud defiant radiant face lifted to the sky, laughing, "
          "golden hour sunlight, clouds behind him, shallow depth of field",
          "Close-up on a mountain summit: wind in his hair and beard, Li Bai lifts his face to the sky and declares the last line, "
          "proud and defiant — then breaks into free, ringing laughter.",
          cam="push_slow", fx=["godrays", "bloom"], grade="clear_gold", amb=["wind_high"], libai=True, vo="22b", vo_at=2.5,
          say=("libai", "使我不得开心颜！"), trans="cut",
          pose2=("he has thrown his head back in free, ringing laughter, eyes closed, mouth wide open laughing", 6.8, 0.8, None, 2.2),
          face=dict(at=(0.524, 0.284, 0.146), speak=True, lips=(0.10, 0.42)),
          motion="He speaks the line to the sky, then laughs, hair and sleeves streaming in the wind.",
          sound="Wind on the summit, his voice ringing out, then laughter."),
        S("F06", 14,
          "aerial wide shot, a tiny poet in white robes standing with a white deer on a mountain summit above an endless sea of clouds "
          "and countless peaks under a golden sun, epic scale, majestic",
          "The camera pulls back and up: Li Bai, tiny beside the white deer on the summit, above an endless sea of clouds and countless peaks "
          "under a golden sun.",
          cam="pull_big", fx=["clouds_drift", "godrays", "bloom", "cranes"], grade="clear_gold", amb=["wind_high"],
          sfx=[("drum_deep", 0.3, -6), ("gong", 0.35, -10)],
          motion="A sweeping aerial pull-back; clouds roll between the peaks; his laughter echoes away.",
          sound="Great open wind; his laughter fading into the distance."),
        S("F07", 11,
          "seen from behind, a poet in white robes walking away along a narrow mountain ridge path with both feet on the ground, a white stag with antlers "
          "walking beside him, a wine gourd hanging at his belt, his sleeves blowing in the wind, the two small figures going toward a low golden sun, "
          "long shadows on the path, a sea of clouds below the ridge",
          "Li Bai walks away along the ridge into the golden light, the white deer beside him. He drinks from his gourd, "
          "tosses his sleeve, and goes on without looking back.",
          cam="push_slow", fx=["bloom", "godrays", "mist"], grade="clear_gold", amb=["wind_high"],
          pose2=("the man and the white stag are gone: the ridge path is empty, with no people, no animals and no shadows of them on it; "
                 "the path, the grass, the sea of clouds, the sky and the low sun are unchanged", 6.2, 12.0),
          recede=(0.48, 0.87, 0.4875, 0.66, 0.25, dict(reach=0.12, gone=True)),
          motion="Man and deer grow smaller along the ridge until the light takes them.",
          sound="Wind, fading."),
    ],
}

# Corrections to key frames that are otherwise right (see studio.stills: rendered as an edit of the frame).
RETOUCH = {
    "P04": "the out-of-focus man standing in the background is a lean 45-year-old man with black hair tied up in a topknot and a short black beard, "
           "bareheaded and wearing an off-white robe; he is not old and has no white beard and no hat",
    "A01": "the men wear no hats and no caps: each is bareheaded, with grey hair tied up in a small topknot wrapped in a strip of dark cloth, "
           "as Tang dynasty Chinese sailors",
    "A03": "there is no fire and there are no flames anywhere: the stone paving of the bridge is bare, and there are no poles or wires in the fields",
}

CREDITS = dict(
    dur=40,
    lines_zh=["梦游天姥吟留别", "李白　作于唐天宝四载（公元七四五年）前后"],
    disclosure=("本片画面、朗诵与配乐均由人工智能生成", "Picture, narration and score in this film are AI-generated"),
)

# --------------------------------------------------------------------------
# Which model makes what (docs/MODELS.md; ``python -m studio.produce routes``
# lists the choices).  This film was made entirely by the studio's own steps,
# the "local:" routes.  Any of the four jobs can be given another route here,
# and ``overrides={"video:P08": "..."}`` sends single requests elsewhere.
# Approval to spend, budgets and price quotes are not the film's: they go in
# the work folder's production.json.
# --------------------------------------------------------------------------
PRODUCTION = dict(
    image_model="local:flux-2-klein-4b",         # key frames
    clip_model="local:studio-2.5d",              # clips
    speech_model="local:qwen3-tts-customvoice",  # recitation and spoken lines
    music_model="local:ace-step-1.5-xl-turbo",   # score
    speech_takes=2,                              # takes of every line, for studio.voicecheck to choose from
    music_takes={"default": 1, "M3": 2, "M5": 2, "M6": 5, "M7": 3, "M8": 4, "M10": 2},  # takes for studio.score pick
)


def all_shots():
    """Shots in running order, each tagged with its act."""
    out = []
    order = ["prologue", "title", "act1", "act2", "act3", "act4", "act5", "act6"]
    for act in order:
        for s in SHOTS[act]:
            d = dict(s)
            d["act"] = act
            out.append(d)
    return out


def poem_parts():
    """{part id: dict(unit, zh, en, say)} for every recited part."""
    out = {}
    for unit, parts in POEM:
        for pid, zh, en, say in parts:
            out[pid] = dict(unit=unit, zh=zh, en=en, say=say)
    return out


def poem_text():
    return "".join(zh for _, parts in POEM for _, zh, _, _ in parts)
