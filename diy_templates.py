"""
diy_templates.py — 视觉工房「模板换图 04」后端高清模板渲染引擎（1200x1600 3:4）
支持 6 套常用模板：
  1. vinyl    实体黑胶唱片封套（6 色黑胶/彩胶）
  2. magazine 夜鹿日杂封面画报（BRUTUS 艺廊 / 满版出血 / SWITCH 暗黑）
  3. weather  今日份夜鹿天气签（自动联动对应巡演服装 suis 像素小人）
  4. film     35mm 胶卷手账（胶片齿孔＋拍立得留白＋对应服装小人）
  5. receipt  唱片行情绪小票（热敏纸小票＋曲目清单＋对应服装小人）
  6. ticket   夜间逃离车票（登机/专列票根＋场次歌名校验＋对应服装小人）
"""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

FONT_PATH = "/Library/Fonts/Arial Unicode.ttf"
W, H = 1200, 1600

# 严格对照 yorushika-pack 知识库的五场巡演基础信息与默认服装映射
TOURS = [
    {
        "id": "zense2021",
        "label": "前世 2021（八景岛水族馆）",
        "venue": "横浜・八景島シーパラダイス",
        "default_costume": "前世21-蓝裙",
        "songs": [
            "藍二乗", "冬眠", "雨晴るる", "ヒッチコック", "ただ君に晴れ",
            "春ひさぎ", "思想犯", "盗作", "春泥棒", "花に亡霊", "ノーチラス",
        ],
    },
    {
        "id": "gekkou2022",
        "label": "月光 2022（月光再演）",
        "venue": "LIVE TOUR 2022「月光 再演」",
        "default_costume": "月光22-白裙",
        "songs": [
            "詩書きとコーヒー", "藍二乗", "八月、某、月明かり", "六月は雨上がりの街を書く",
            "雨とカプチーノ", "だから僕は音楽を辞めた", "憂一乗", "夜行", "エルマ", "ノーチラス",
        ],
    },
    {
        "id": "tsukineko2024",
        "label": "月猫 2024（月と猫のダンス）",
        "venue": "LIVE 2024「月と猫のダンス」",
        "default_costume": "月猫24-衬衫",
        "songs": [
            "ブレーメン", "雨とカプチーノ", "さよならモルテン", "チノカテ",
            "斜陽", "アルジャーノン", "春泥棒", "又三郎", "靴の花火", "左右盲",
        ],
    },
    {
        "id": "zense2024",
        "label": "前世 2024（前世 ZENSE）",
        "venue": "LIVE TOUR 2024「前世」",
        "default_costume": "前世24-红裙",
        "songs": [
            "晴る", "忘れてください", "春泥棒", "靴の花火", "嘘月",
            "左右盲", "ただ君に晴れ", "花に亡霊", "思想犯", "ノーチラス",
        ],
    },
    {
        "id": "tousaku2025",
        "label": "盗作 2025（盗作 再演）",
        "venue": "LIVE TOUR 2025「盗作 再演」",
        "default_costume": "盗作25-羽织",
        "songs": [
            "昼鳶", "春ひさぎ", "爆弾魔", "レプリカント", "花人局",
            "思想犯", "盗作", "夜行", "花に亡霊", "強盗と花束",
        ],
    },
]

COSTUME_SPRITES = {
    "前世21-蓝裙": "output/三方向试做-20261215/人物母版/suis/前世21-蓝裙/特写/挥手-微笑.png",
    "月光22-白裙": "output/三方向试做-20261215/人物母版/suis/月光22-白裙/特写/挥手-微笑.png",
    "月猫24-西装": "output/三方向试做-20261215/人物母版/suis/月猫24-西装/特写/挥手-微笑.png",
    "月猫24-衬衫": "output/三方向试做-20261215/人物母版/suis/月猫24-衬衫/特写/挥手-微笑.png",
    "前世24-红裙": "output/三方向试做-20261215/验收定版/鹿343/鹿343-06-2-自然垂手-1-弯眼笑.png",
    "前世24-白纱": "output/三方向试做-20261215/人物母版/suis/前世24-白纱/特写/挥手-微笑.png",
    "盗作25-黑裙": "output/三方向试做-20261215/人物母版/suis/盗作25-黑裙/特写/挥手-微笑.png",
    "盗作25-羽织": "output/三方向试做-20261215/人物母版/suis/盗作25-羽织/特写/挥手-微笑.png",
    "n-buna-戴帽": "output/三方向试做-20261215/人物母版/n-buna/盗作25-戴帽西装/特写/盗作25-戴帽西装-怀抱弹琴-微笑.png",
}

VINYL_COLORS = {
    "classic": ("经典黑胶", (26, 28, 34), (48, 52, 62), (225, 222, 214)),
    "ocean": ("深海蓝胶", (34, 88, 152), (68, 134, 206), (228, 232, 238)),
    "sakura": ("春樱粉胶", (222, 132, 162), (242, 174, 198), (235, 230, 226)),
    "amber": ("落日琥珀", (196, 124, 42), (228, 164, 78), (222, 214, 202)),
    "ice": ("冰蓝透胶", (128, 164, 192), (174, 204, 224), (36, 44, 58)),
    "coffee": ("咖啡棕胶", (96, 62, 42), (138, 94, 66), (218, 210, 198)),
}

TEMPLATES = [
    {"id": "vinyl", "name": "实体黑胶封套", "desc": "模拟实体唱片与抽出的黑胶/彩胶，3:4 摄影质感"},
    {"id": "magazine", "name": "夜鹿日杂封面", "desc": "日系音乐杂志封面排版（BRUTUS 艺廊风）"},
    {"id": "weather", "name": "今日份天气签", "desc": "Live 画面 × 纤维纸天气票据 × 对应服装 suis 贴纸"},
    {"id": "film", "name": "35mm 胶卷手账", "desc": "复古暗房胶片齿孔相纸 × 手账注解 × 对应服装贴纸"},
    {"id": "receipt", "name": "唱片行情绪小票", "desc": "热敏纸小票情绪处方 × 曲目信息 × 对应服装贴纸"},
    {"id": "ticket", "name": "夜间逃离车票", "desc": "巡演专列车票 × 严谨场次曲目 × 对应服装贴纸"},
]


def _font(size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except Exception:
        return ImageFont.load_default()


def _fit_photo(photo: Image.Image, tw: int, th: int, fx: float, fy: float) -> Image.Image:
    return ImageOps.fit(
        ImageOps.exif_transpose(photo).convert("RGB"),
        (tw, th),
        method=Image.Resampling.LANCZOS,
        centering=(max(0.0, min(1.0, fx)), max(0.0, min(1.0, fy))),
    )


def _paste_sticker(canvas: Image.Image, root: Path, costume: str, cx: int, bottom_y: int, scale: int = 3):
    rel = COSTUME_SPRITES.get(costume) or COSTUME_SPRITES["盗作25-羽织"]
    sp_path = root / rel
    if not sp_path.is_file():
        return
    sp = Image.open(sp_path).convert("RGBA")
    bb = sp.getbbox()
    if bb:
        sp = sp.crop(bb)
    nw, nh = sp.width * scale, sp.height * scale
    sp = sp.resize((nw, nh), Image.Resampling.NEAREST)
    # Die-cut white sticker outline
    pad = 10
    outline = Image.new("RGBA", (nw + pad * 2, nh + pad * 2), (0, 0, 0, 0))
    alpha = sp.split()[3]
    white = Image.new("RGBA", sp.size, (255, 255, 255, 255))
    for dx in range(-6, 7, 2):
        for dy in range(-6, 7, 2):
            if dx * dx + dy * dy <= 38:
                outline.paste(white, (pad + dx, pad + dy), alpha)
    outline.alpha_composite(sp, (pad, pad))
    c_rgba = canvas.convert("RGBA")
    c_rgba.alpha_composite(outline, (cx - outline.width // 2, bottom_y - outline.height))
    canvas.paste(c_rgba.convert("RGB"))


def _render_vinyl(photo: Image.Image, opts: dict) -> Image.Image:
    _, col_dark, col_ring, bg_col = VINYL_COLORS.get(opts.get("vinyl_color", "ocean"), VINYL_COLORS["ocean"])
    canvas = Image.new("RGB", (W, H), bg_col)
    d = ImageDraw.Draw(canvas)
    # Soft studio tabletop gradient
    for y in range(H):
        t = y / H
        c = tuple(max(0, min(255, int(bg_col[i] * (1.03 - 0.14 * t)))) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)

    # Disc protruding to the right
    disc_r = 340
    dcx, dcy = 770, 740
    # Drop shadow
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse([dcx - disc_r + 16, dcy - disc_r + 24, dcx + disc_r + 16, dcy + disc_r + 24], fill=(0, 0, 0, 68))
    sd.rectangle([126, 408, 826, 1108], fill=(0, 0, 0, 82))
    sh = sh.filter(ImageFilter.GaussianBlur(22))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), sh).convert("RGB")
    d = ImageDraw.Draw(canvas)

    # Vinyl disc with concentric grooves
    d.ellipse([dcx - disc_r, dcy - disc_r, dcx + disc_r, dcy + disc_r], fill=col_dark, outline=col_ring, width=4)
    for r in range(135, disc_r - 12, 11):
        d.ellipse([dcx - r, dcy - r, dcx + r, dcy + r], outline=col_ring, width=1)
    # Center paper label
    d.ellipse([dcx - 110, dcy - 110, dcx + 110, dcy + 110], fill=(242, 238, 228), outline=col_ring, width=2)
    d.ellipse([dcx - 16, dcy - 16, dcx + 16, dcy + 16], fill=bg_col)

    # Square album jacket (700x700)
    sleeve = _fit_photo(photo, 700, 700, opts["fx"], opts["fy"])
    canvas.paste(sleeve, (110, 390))
    # Subtle Japanese OBI strip on left edge
    obi = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(obi)
    od.rectangle([144, 390, 212, 1090], fill=(246, 244, 238, 230))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), obi).convert("RGB")
    d = ImageDraw.Draw(canvas)
    # Vertical Japanese song title on OBI
    song_txt = opts["song"] or "ヨルシカ"
    f_obi = _font(24)
    for idx, ch in enumerate(song_txt[:10]):
        d.text((166, 430 + idx * 34), ch, font=f_obi, fill=(24, 28, 36))
    d.text((152, 1042), "LP", font=_font(20), fill=(110, 116, 126))

    # Minimal museum-like caption below
    ink = (28, 32, 42) if sum(bg_col) > 360 else (238, 236, 228)
    sub_ink = (96, 102, 114) if sum(bg_col) > 360 else (182, 188, 200)
    d.text((112, 1190), opts["title"] or song_txt, font=_font(44), fill=ink)
    d.text((112, 1254), opts["subtitle"] or opts["tour_label"], font=_font(26), fill=sub_ink)
    if opts["note"]:
        d.text((112, 1308), opts["note"][:36], font=_font(24), fill=sub_ink)
    d.text((112, 1490), "UNOFFICIAL FAN ART · YORUSHIKA VISUAL STUDIO", font=_font(18), fill=sub_ink)
    return canvas


def _render_magazine(photo: Image.Image, opts: dict) -> Image.Image:
    canvas = Image.new("RGB", (W, H), (246, 243, 236))
    d = ImageDraw.Draw(canvas)
    # Masthead
    d.text((76, 54), "YORUSHIKA", font=_font(96), fill=(20, 22, 28))
    d.text((880, 74), "SPECIAL ISSUE", font=_font(24), fill=(90, 92, 98))
    d.text((880, 108), opts["tour_label"][:14], font=_font(22), fill=(90, 92, 98))
    d.line([(76, 176), (1124, 176)], fill=(26, 28, 34), width=3)

    # Large framed hero Live photograph (1048 x 1060)
    pic = _fit_photo(photo, 1048, 1060, opts["fx"], opts["fy"])
    canvas.paste(pic, (76, 206))

    # Bottom editorial typography + barcode
    d.text((76, 1304), opts["title"] or opts["song"] or "夜鹿画报", font=_font(54), fill=(22, 24, 30))
    d.text((76, 1384), opts["subtitle"] or opts["tour_venue"], font=_font(28), fill=(82, 86, 94))
    if opts["note"]:
        d.text((76, 1434), opts["note"][:34], font=_font(24), fill=(112, 116, 124))
    # Faux clean editorial barcode
    bx = 930
    for i, w in enumerate([4, 2, 6, 2, 3, 5, 2, 4, 2, 6, 3, 2, 5, 3, 4, 2, 5]):
        if i % 2 == 0:
            d.rectangle([bx, 1370, bx + w * 2, 1470], fill=(26, 28, 34))
        bx += w * 2 + 4
    d.text((76, 1528), "非官方二创画报 · LIVE PHOTOGRAPHY ARCHIVE", font=_font(18), fill=(138, 140, 146))
    return canvas


def _render_weather(photo: Image.Image, opts: dict, root: Path) -> Image.Image:
    canvas = Image.new("RGB", (W, H), (242, 238, 229))
    d = ImageDraw.Draw(canvas)
    # Outer archival border
    d.rounded_rectangle([46, 46, W - 46, H - 46], radius=24, fill=(250, 247, 240), outline=(212, 204, 190), width=3)
    # Top Live photo (1024 x 760)
    pic = _fit_photo(photo, 1024, 760, opts["fx"], opts["fy"])
    canvas.paste(pic, (88, 88))
    d.rectangle([88, 88, 1112, 848], outline=(200, 192, 178), width=2)

    # Dashed perforation
    for x in range(88, 1112, 24):
        d.line([(x, 896), (x + 12, 896)], fill=(192, 184, 170), width=3)

    d.text((92, 938), "TODAY'S YORUSHIKA WEATHER", font=_font(22), fill=(138, 130, 118))
    d.text((92, 982), opts["title"] or "晴空微凉", font=_font(64), fill=(30, 34, 44))
    d.text((92, 1078), f"♪ {opts['song']}  ·  {opts['tour_label']}", font=_font(28), fill=(84, 90, 104))
    note_txt = opts["note"] or "戴上耳机，把今晚留给这一首歌。"
    d.text((92, 1144), note_txt[:24], font=_font(28), fill=(62, 68, 80))
    if len(note_txt) > 24:
        d.text((92, 1188), note_txt[24:48], font=_font(28), fill=(62, 68, 80))
    d.text((92, 1468), "非官方二创 · 夜鹿视觉工房 · 天气签", font=_font(20), fill=(148, 142, 132))

    # Matching tour costume suis pixel sticker bottom-right
    _paste_sticker(canvas, root, opts["costume"], cx=980, bottom_y=1470, scale=4)
    return canvas


def _render_film(photo: Image.Image, opts: dict, root: Path) -> Image.Image:
    canvas = Image.new("RGB", (W, H), (236, 228, 214))
    d = ImageDraw.Draw(canvas)
    # Dark 35mm film strip block
    d.rectangle([90, 84, 1110, 980], fill=(22, 22, 26))
    # Sprocket holes left & right
    for y in range(114, 960, 68):
        d.rounded_rectangle([114, y, 152, y + 38], radius=6, fill=(236, 228, 214))
        d.rounded_rectangle([1048, y, 1086, y + 38], radius=6, fill=(236, 228, 214))
    # Main wide film frame
    pic = _fit_photo(photo, 840, 760, opts["fx"], opts["fy"])
    canvas.paste(pic, (180, 150))
    d.text((182, 102), "KODAK 400TX   ·   YORUSHIKA 35MM", font=_font(22), fill=(214, 168, 92))
    d.text((918, 926), "FRAME 27A", font=_font(22), fill=(214, 168, 92))

    # Journal card footer
    d.text((96, 1044), opts["title"] or opts["song"] or "35mm 胶卷手账", font=_font(54), fill=(32, 30, 28))
    d.text((96, 1126), f"{opts['tour_label']}  ·  ♪ {opts['song']}", font=_font(28), fill=(92, 86, 78))
    note_txt = opts["note"] or "把这一帧洗成相纸，夹进今年的日记本里。"
    d.text((96, 1192), note_txt[:24], font=_font(28), fill=(68, 64, 58))
    if len(note_txt) > 24:
        d.text((96, 1236), note_txt[24:48], font=_font(28), fill=(68, 64, 58))
    d.text((96, 1480), "UNOFFICIAL FAN JOURNAL · 35MM FILM EDITION", font=_font(20), fill=(138, 130, 118))

    _paste_sticker(canvas, root, opts["costume"], cx=988, bottom_y=1485, scale=4)
    return canvas


def _render_receipt(photo: Image.Image, opts: dict, root: Path) -> Image.Image:
    canvas = Image.new("RGB", (W, H), (36, 40, 52))
    d = ImageDraw.Draw(canvas)
    # Thermal paper receipt body
    rx0, ry0, rx1, ry1 = 120, 72, 1080, 1528
    d.rectangle([rx0, ry0, rx1, ry1], fill=(248, 246, 240))
    # Sawtooth top & bottom edge
    for x in range(rx0, rx1, 24):
        d.polygon([(x, ry0), (x + 12, ry0 - 14), (x + 24, ry0)], fill=(248, 246, 240))
        d.polygon([(x, ry1), (x + 12, ry1 + 14), (x + 24, ry1)], fill=(248, 246, 240))

    d.text((170, 110), "YORUSHIKA RECORD SHOP", font=_font(36), fill=(26, 28, 34))
    d.text((170, 162), f"LIVE ARCHIVE RECEIPT  ·  {opts['tour_label']}", font=_font(22), fill=(102, 104, 110))
    d.line([(170, 206), (1030, 206)], fill=(60, 62, 68), width=2)

    pic = _fit_photo(photo, 860, 560, opts["fx"], opts["fy"])
    canvas.paste(pic, (170, 232))

    d.line([(170, 822), (1030, 822)], fill=(60, 62, 68), width=2)
    d.text((170, 854), f"ITEM: {opts['title'] or '深夜听歌处方'}", font=_font(44), fill=(24, 26, 32))
    d.text((170, 926), f"TRACK: {opts['song']}", font=_font(30), fill=(62, 66, 74))
    d.text((170, 976), f"VENUE: {opts['tour_venue']}", font=_font(24), fill=(96, 100, 108))
    note_txt = opts["note"] or "用法：戴上耳机单曲循环，直到心事放晴。"
    d.text((170, 1042), note_txt[:22], font=_font(28), fill=(48, 52, 60))
    if len(note_txt) > 22:
        d.text((170, 1086), note_txt[22:44], font=_font(28), fill=(48, 52, 60))

    d.line([(170, 1264), (780, 1264)], fill=(140, 142, 148), width=2)
    d.text((170, 1294), "TOTAL:  ¥0  (FREE TO KEEP)", font=_font(28), fill=(26, 28, 34))
    d.text((170, 1444), "UNOFFICIAL FAN RECEIPT · THANK YOU FOR LISTENING", font=_font(18), fill=(134, 136, 142))

    _paste_sticker(canvas, root, opts["costume"], cx=924, bottom_y=1460, scale=4)
    return canvas


def _render_ticket(photo: Image.Image, opts: dict, root: Path) -> Image.Image:
    canvas = Image.new("RGB", (W, H), (26, 30, 44))
    d = ImageDraw.Draw(canvas)
    # Outer ticket card
    tx0, ty0, tx1, ty1 = 76, 72, 1124, 1528
    d.rounded_rectangle([tx0, ty0, tx1, ty1], radius=32, fill=(246, 241, 228))
    # Deep navy header bar
    d.rounded_rectangle([tx0, ty0, tx1, 210], radius=32, fill=(28, 36, 58))
    d.rectangle([tx0, 176, tx1, 210], fill=(28, 36, 58))
    d.text((124, 106), "YORUSHIKA MIDNIGHT EXPRESS", font=_font(32), fill=(244, 232, 198))
    d.text((124, 152), f"{opts['tour_label']}  ·  BOARDING PASS", font=_font(22), fill=(182, 192, 214))

    # Hero Live frame
    pic = _fit_photo(photo, 948, 580, opts["fx"], opts["fy"])
    canvas.paste(pic, (126, 248))

    # Route / Title
    d.text((126, 864), f"{opts['tour_venue']}", font=_font(24), fill=(116, 112, 104))
    d.text((126, 908), opts["title"] or f"此刻  →  {opts['song']}", font=_font(56), fill=(28, 32, 42))
    d.text((126, 996), f"♪ {opts['song']}", font=_font(30), fill=(142, 86, 52))

    # Ticket notch cutouts & dashed tear line
    d.ellipse([tx0 - 28, 1066, tx0 + 28, 1122], fill=(26, 30, 44))
    d.ellipse([tx1 - 28, 1066, tx1 + 28, 1122], fill=(26, 30, 44))
    for x in range(tx0 + 44, tx1 - 44, 24):
        d.line([(x, 1094), (x + 12, 1094)], fill=(184, 176, 162), width=3)

    note_txt = opts["note"] or "凭本票暂时离开喧嚣，列车开动后请安心听歌。"
    d.text((126, 1152), note_txt[:22], font=_font(28), fill=(54, 56, 64))
    if len(note_txt) > 22:
        d.text((126, 1196), note_txt[22:44], font=_font(28), fill=(54, 56, 64))

    # Faux barcode bottom-left
    bx = 126
    for i, w in enumerate([5, 2, 7, 3, 2, 6, 2, 4, 3, 7, 2, 5, 3, 4, 2, 6, 3, 4]):
        if i % 2 == 0:
            d.rectangle([bx, 1316, bx + w * 2, 1412], fill=(32, 36, 46))
        bx += w * 2 + 5
    d.text((126, 1448), "非官方二创 · 夜鹿视觉工房 · 仅供收藏", font=_font(20), fill=(138, 132, 122))

    _paste_sticker(canvas, root, opts["costume"], cx=960, bottom_y=1464, scale=4)
    return canvas


def render_diy_template(
    root: Path,
    photo_path: Path,
    template_id: str,
    tour_id: str,
    song: str,
    title: str,
    subtitle: str,
    note: str,
    costume: str,
    vinyl_color: str,
    focus_x: float,
    focus_y: float,
    output_path: Path,
) -> Path:
    tour = next((t for t in TOURS if t["id"] == tour_id), TOURS[-1])
    opts = {
        "tour_label": tour["label"],
        "tour_venue": tour["venue"],
        "song": (song or "").strip() or tour["songs"][0],
        "title": (title or "").strip(),
        "subtitle": (subtitle or "").strip(),
        "note": (note or "").strip(),
        "costume": costume if costume in COSTUME_SPRITES else tour["default_costume"],
        "vinyl_color": vinyl_color,
        "fx": focus_x,
        "fy": focus_y,
    }
    with Image.open(photo_path) as photo:
        if template_id == "vinyl":
            out = _render_vinyl(photo, opts)
        elif template_id == "magazine":
            out = _render_magazine(photo, opts)
        elif template_id == "weather":
            out = _render_weather(photo, opts, root)
        elif template_id == "film":
            out = _render_film(photo, opts, root)
        elif template_id == "receipt":
            out = _render_receipt(photo, opts, root)
        else:
            out = _render_ticket(photo, opts, root)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(output_path, format="PNG")
    return output_path
