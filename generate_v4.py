# -*- coding: utf-8 -*-
"""自定义版海报生成（与模板原字体风格统一版）。

风格对齐原模板：
- 倒计时数字：Arial Black 超粗圆润 + 米白->橙黄竖向渐变 + 柔和阴影，无描边
- 中文日期空位：Arial Black 米白实色（与原"2026年12月日"同源）
- 图4立体字（日期/期数）：白色填充 + 红色粗描边 + 红色硬立体厚度
- 正文：方正舒体（带笔锋的书法楷体），橙棕色铺满正文框
"""
import os, datetime, json, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# 发布节奏：晚上生成并发布"次日"海报，因此一律以明天为基准。
# 日期、星期、倒计时、期数、语录、输出文件名全部跟着 DATE（次日）走。
DATE = datetime.date.today() + datetime.timedelta(days=1)
DAYS = (datetime.date(DATE.year, 12, 31) - DATE).days
BASE = os.path.dirname(os.path.abspath(__file__))
TPL = os.path.join(BASE, 'templates_user_v4')   # 最新模板（v4）：图1/图3整行日期留白
OUT = os.path.join(BASE, 'output_v4')
CORPUS = os.path.join(BASE, 'corpus.json')
STATE = os.path.join(BASE, 'state_v4.json')     # v4 独立状态（不干扰 generate.py）
os.makedirs(OUT, exist_ok=True)

# ===== 每日自动更新：期数递增 + 语录顺序节选（字体/格式/位置一律不动） =====
# 当前这段语录（12-10 已确认版），作为 state 未初始化时的首日内容
DEFAULT_QUOTE = ('那么，"积极方向"的思维方式是什么呢？没必要艰难的思考，'
                 '简单地认为"凡事往好的方面着想"就可以啦。\n'
                 '总是积极向上的、建设性的；有一颗感恩的心，具备和大家一起行动的协调性；'
                 '乐观的接受；充满善意、有理想、态度温和；不惜努力；知足、不自私、'
                 '没有强大的欲望等等，这些都是积极性的思维方式。\n'
                 '这里罗列的都是老一套，就像小学教室里张贴的伦理观或道德纪律方面的标语一样。'
                 '但是正因为如此，我们决不可轻视它，不仅要用脑筋理解，还要用灵魂去领悟，'
                 '使其变成你血肉的一部分。')

BAD_QUOTE = ['推荐序', '版权', '目录', '出版社', '前言', '后记', 'ISBN', '译者', '自序',
             '经典系列', '出版', '畅销', '销量', '日航', '稻盛先生', '讲演', '盛和塾',
             '采访', '中央电视台', '中共中央党校', '读者诸君', '集大成之作', '光盘',
             '这两家大企业', '这本书还阐述', '解说', '题解', '之我见', '读后感',
             '许多人给我发来了信件', '赞同我的观点', '我的思想能', '给来了信件',
             '给我发来了', '表示赞同']
TOPIC_WORDS = ('所谓', '就是', '我认为', '我们必须', '人生', '工作', '利他', '思维方式',
               '努力', '感恩', '做人', '正确的', '作为人', '欲望', '心志', '磨难',
               '经营', '原理原则')


def meaningful_excerpt(text, max_chars=215):
    """按完整句子节选，剔除语料尾部版权/广告信息，避免拦腰截断。"""
    t = re.split(r'(曹岫云\s*\d{4}年|本书由|ePUBw|整理，|提供最新)', text.strip())[0].strip()
    parts = [p for p in re.split(r'(?<=[。！？!?])', t) if p.strip()]
    out = ''
    for p in parts:
        if out and len(out) + len(p) > max_chars:
            break
        out += p
    if out and out[-1] not in '。！？!?':
        cut = max(out.rfind(x) for x in '。！？!?')
        out = out[:cut + 1] if cut >= 0 else out
    return out.strip()


def load_quote_pool():
    """从《活法》正文筛出有意义的段落（有实质道理、完整成句）。"""
    with open(CORPUS, encoding='utf-8') as f:
        corpus = json.load(f)
    pool = []
    for e in corpus:
        if e.get('book') != '活法':
            continue
        t = e['text'].strip()
        if len(t) < 120 or any(k in t[:70] for k in BAD_QUOTE):
            continue
        x = meaningful_excerpt(t)
        if len(x) < 120 or not any(k in x for k in TOPIC_WORDS):
            continue
        pool.append(x)
    return pool


def load_state():
    if os.path.exists(STATE):
        with open(STATE, encoding='utf-8') as f:
            return json.load(f)
    # 首次初始化：今天用已确认的 983 + 当前语录；明天起自动递增/换语录
    return {'last_date': '', 'serial': 982, 'idx': -1, 'quote': DEFAULT_QUOTE}


def get_daily_content():
    """目标日期(DATE=次日)重复运行不递增；跨天则期数+1、语录顺序取下一段。"""
    st = load_state()
    target = DATE.isoformat()
    if st.get('last_date') == target:
        return st['serial'], st['quote']
    serial = st.get('serial', 982) + 1
    pool = load_quote_pool()
    idx = (st.get('idx', -1) + 1) % len(pool)
    quote = pool[idx]
    st = {'last_date': target, 'serial': serial, 'idx': idx, 'quote': quote}
    with open(STATE, 'w', encoding='utf-8') as f:
        json.dump(st, f, ensure_ascii=False, indent=2)
    return serial, quote


SERIAL, QUOTE = get_daily_content()
WEEKDAY = '一二三四五六日'[DATE.weekday()]

FD = r'C:\Windows\Fonts'
F_NUM = os.path.join(FD, 'ariblk.ttf')       # Arial Black：超粗圆润，倒计时数字
F_BODY = os.path.join(FD, 'simkai.ttf')      # 楷体：清晰易读又有书法感（替换潦草的方正舒体）
F_DATE = os.path.join(FD, 'msyhbd.ttc')      # 日期"10"与左侧"2026年12月"同为微软雅黑粗体
CREAM_DATE = (255, 247, 226)                 # 日期字米白实色
GRAD_TOP = (255, 252, 240)
GRAD_BOT = (247, 197, 132)
CREAM = (255, 248, 226)
EDGE = (200, 62, 26)


def font(fp, size):
    return ImageFont.truetype(fp, size)


def paste_center(im, art, cx, cy):
    im.paste(art, (int(cx - art.width / 2), int(cy - art.height / 2)), art)


def _mask(text, fp, size, stroke_w=0, canvas=None):
    f = font(fp, size)
    probe = ImageDraw.Draw(Image.new('L', (10, 10), 0))
    bb = probe.textbbox((0, 0), text, font=f, stroke_width=stroke_w)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    if canvas is None:
        w = tw + 2 * stroke_w + 40
        h = th + 2 * stroke_w + 40
        m = Image.new('L', (w, h), 0)
        ImageDraw.Draw(m).text((20 - bb[0], 20 - bb[1]), text, font=f, fill=255,
                               stroke_width=stroke_w, stroke_fill=255)
    else:
        w, h = canvas
        m = Image.new('L', (w, h), 0)
        ox = (w - tw) // 2 - bb[0]
        oy = (h - th) // 2 - bb[1]
        ImageDraw.Draw(m).text((ox, oy), text, font=f, fill=255,
                               stroke_width=stroke_w, stroke_fill=255)
    return m


def render_number(text, target_h, max_w, gradient=True, shadow=True,
                  shadow_alpha=0.35, shadow_blur=10, shadow_off=(4, 8)):
    """倒计时数字：超粗 Arial Black + 米白橙黄渐变 + 柔和阴影，无描边。"""
    m = _mask(text, F_NUM, 400)
    canvas = Image.new('RGBA', m.size, (0, 0, 0, 0))
    if shadow:
        sh = m.filter(ImageFilter.GaussianBlur(shadow_blur))
        sh = sh.point(lambda v: int(v * shadow_alpha))
        layer = Image.new('RGBA', m.size, (120, 35, 18, 0))
        layer.putalpha(sh)
        tmp = Image.new('RGBA', m.size, (0, 0, 0, 0))
        tmp.paste(layer, shadow_off)
        canvas = Image.alpha_composite(canvas, tmp)
    if gradient:
        grad = np.zeros((m.height, m.width, 3), dtype=np.uint8)
        for yy in range(m.height):
            t = yy / max(1, m.height - 1)
            grad[yy, :, :] = [int(GRAD_TOP[i] * (1 - t) + GRAD_BOT[i] * t) for i in range(3)]
        body = Image.fromarray(grad, 'RGB').convert('RGBA')
    else:
        body = Image.new('RGBA', m.size, CREAM + (255,))
    body.putalpha(m)
    canvas = Image.alpha_composite(canvas, body)
    bbox = canvas.getbbox()
    art = canvas.crop(bbox) if bbox else canvas
    scale = min(target_h / art.height, max_w / art.width)
    return art.resize((max(1, int(art.width * scale)), max(1, int(art.height * scale))), Image.LANCZOS)


def render_plain(text, fp, target_h, max_w, color=CREAM_DATE):
    """实色单字渲染：指定字体、指定颜色、按目标高度和最大宽度缩放，无渐变无描边。
    用于日期空位——必须与左侧原有数字同源同粗。"""
    m = _mask(text, fp, 400)
    body = Image.new('RGBA', m.size, color + (255,))
    body.putalpha(m)
    canvas = Image.alpha_composite(Image.new('RGBA', m.size, (0, 0, 0, 0)), body)
    bbox = canvas.getbbox()
    art = canvas.crop(bbox) if bbox else canvas
    scale = min(target_h / art.height, max_w / art.width)
    return art.resize((max(1, int(art.width * scale)), max(1, int(art.height * scale))), Image.LANCZOS)


def render_date_num(text, max_w, target_h):
    """图1/图3日期空位：微软雅黑粗体米白实色，字高与左侧数字一致。"""
    return render_plain(text, F_DATE, target_h=target_h, max_w=max_w)


def render_3d(text, fp, target_h, max_w, fill=(255, 251, 240), edge=EDGE,
              stroke_w=16, depth=14, shadow_alpha=0.28):
    """立体艺术字：白填充 + 红粗描边 + 红色硬立体厚度（图4日期/期数）。"""
    # 动态画布：按文字实际尺寸，避免长文本被裁切
    probe = ImageDraw.Draw(Image.new('L', (10, 10), 0))
    bb = probe.textbbox((0, 0), text, font=font(fp, 400), stroke_width=stroke_w)
    W = bb[2] - bb[0] + 2 * stroke_w + 80
    H = bb[3] - bb[1] + 2 * stroke_w + 80
    stroke_mask = _mask(text, fp, 400, stroke_w=stroke_w, canvas=(W, H))
    fill_mask = _mask(text, fp, 400, stroke_w=0, canvas=(W, H))
    canvas = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    # 柔和底阴影
    sh = stroke_mask.filter(ImageFilter.GaussianBlur(12))
    sh = sh.point(lambda v: int(v * shadow_alpha))
    layer = Image.new('RGBA', (W, H), (110, 35, 15, 0))
    layer.putalpha(sh)
    tmp = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    tmp.paste(layer, (10, 14))
    canvas = Image.alpha_composite(canvas, tmp)
    # 硬边立体厚度：红色描边层多次下移
    for k in range(depth, 0, -2):
        layer = Image.new('RGBA', (W, H), edge + (0,))
        layer.putalpha(stroke_mask)
        tmp = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        tmp.paste(layer, (int(k * 0.35), k))
        canvas = Image.alpha_composite(canvas, tmp)
    # 顶层红色描边
    layer = Image.new('RGBA', (W, H), edge + (0,))
    layer.putalpha(stroke_mask)
    canvas = Image.alpha_composite(canvas, layer)
    # 白色填充
    layer = Image.new('RGBA', (W, H), fill + (255,))
    layer.putalpha(fill_mask)
    canvas = Image.alpha_composite(canvas, layer)
    bbox = canvas.getbbox()
    art = canvas.crop(bbox) if bbox else canvas
    scale = min(target_h / art.height, max_w / art.width)
    return art.resize((max(1, int(art.width * scale)), max(1, int(art.height * scale))), Image.LANCZOS)


def make_p1():
    im = Image.open(os.path.join(TPL, '1_感动客户.jpg')).convert('RGB')
    # 新模板顶部整行留白：完整日期"2026年12月10日"，微软雅黑粗体米白实色，居中
    date_str = f'{DATE.year}年{DATE.month}月{DATE.day}日'
    art = render_plain(date_str, F_DATE, target_h=60, max_w=760)
    paste_center(im, art, 640, 120)
    # 倒计时：数字在竖排"倒计时"字样中心基础上略下移
    art = render_number(f'{DAYS:03d}', 315, 600)
    paste_center(im, art, 648, 1800)
    return im


def make_p2():
    im = Image.open(os.path.join(TPL, '2_百日奋战山峰.jpg')).convert('RGB')
    art = render_number(str(DAYS), 165, 230)
    paste_center(im, art, 305, 1627)
    return im


def make_p3():
    im = Image.open(os.path.join(TPL, '3_百日奋战红底.jpg')).convert('RGB')
    # 新模板顶部整行留白：完整日期，微软雅黑粗体米白实色，居中
    date_str = f'{DATE.year}年{DATE.month}月{DATE.day}日'
    art = render_plain(date_str, F_DATE, target_h=56, max_w=680)
    paste_center(im, art, 540, 118)
    # 倒计时：数字在竖排"全年倒计时"字样中心基础上略上移
    art = render_number(f'{DAYS:03d}', 330, 720)
    paste_center(im, art, 495, 1050)
    return im


# 语录由 get_daily_content() 每日自动更新，此处不再硬编码覆盖。


def wrap_cn(text, max_chars):
    lines = []
    for para in text.split('\n'):
        cur = ''
        for ch in para:
            cur += ch
            if len(cur) >= max_chars:
                lines.append(cur)
                cur = ''
        if cur:
            lines.append(cur)
    return lines


def paste_left(im, art, x, cy):
    im.paste(art, (int(x), int(cy - art.height / 2)), art)


def paste_distributed(im, arts, x1, x2, cy):
    """分散对齐：首块贴 x1、末块贴 x2，中间块均匀分布间距，撑满整行。"""
    total = sum(a.width for a in arts)
    n = len(arts)
    gap = (x2 - x1 - total) / (n - 1) if n > 1 else 0
    x = x1
    for a in arts:
        im.paste(a, (int(x), int(cy - a.height / 2)), a)
        x += a.width + gap


def make_p4():
    """新模板：顶部日期行、分享行、正文三处全留白，用统一立体字+书法体完整绘制。"""
    im = Image.open(os.path.join(TPL, '4_每日书籍.jpg')).convert('RGB')
    F_CN = os.path.join(FD, 'msyhbd.ttc')  # 中文立体字底字体（粗圆）
    # 三处留白区：日期 y152..326(中心239)、分享 y722..869(中心795)、正文 y975..1601

    # ① 顶部日期行：整串紧凑居中（字体/字号/位置不变，仅日期内容动态化）
    date_str = f'{DATE.year}年{DATE.month}月{DATE.day}日 星期{WEEKDAY}'
    art = render_3d(date_str, F_CN, target_h=76, max_w=760)
    paste_center(im, art, 632, 239)

    # ② 分享行：三块之间留适度空格；数字983比中文略小一号
    #    右边界停在 x≈900（人物照片从986起、星星在880-935），避免"讲"压到照片
    a1 = render_3d('每日书籍分享第', F_CN, target_h=70, max_w=700)
    a2 = render_3d(str(SERIAL), F_CN, target_h=58, max_w=250)   # 数字调小一点
    a3 = render_3d('讲', F_CN, target_h=70, max_w=120)
    paste_distributed(im, [a1, a2, a3], 250, 900, 795)

    # ③ 正文：方正舒体，橙棕色，铺满 y≈1000..1580
    d = ImageDraw.Draw(im)
    lines = wrap_cn(QUOTE, 30)
    fbody = font(F_BODY, 37)
    # 下移正文起点避开右侧人物照片底部(到y≈1010)，行距略压保证不溢出框底1605
    y = 1025
    for line in lines:
        d.text((80, y), line, font=fbody, fill=(176, 76, 30))
        y += 75
    return im


def main():
    imgs = [
        ('01_感动客户.jpg', make_p1()),
        ('02_百日奋战山峰.jpg', make_p2()),
        ('03_百日奋战红底.jpg', make_p3()),
        ('04_每日书籍.jpg', make_p4()),
    ]
    for name, im in imgs:
        im.save(os.path.join(OUT, f'{DATE.isoformat()}_{name}'), quality=95)
    print('date:', DATE.isoformat(), 'countdown:', DAYS, 'serial:', SERIAL)
    print('body lines:', len(wrap_cn(QUOTE, 30)))
    print('saved to:', OUT)


if __name__ == '__main__':
    main()
