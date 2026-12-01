"""PixelLab 배경 정리 (모든 구간).

resource/bg_px_src/ 의 PixelLab 원본을 게임 배경 형식에 맞게 바꾼다.
- 먼·중간 배경: 하늘을 지우고, 밝기를 구간 색 범위로 다시 칠하고(원래 배경처럼 반투명),
  좌우를 뒤집어 이어 붙여 끊김 없이 반복되게 만든 뒤 3배로 키운다 (픽셀 그대로).
- 하늘: 원래 하늘 그라데이션을 색 띠로 끊는다.
- 땅: 위쪽 하늘색을 지우고 왼쪽 절반을 뒤집어 이어 붙여 128px 타일로.
- 발판: 떠 있는 땅 한 덩이를 2배로 키워 왼끝·가운데·오른끝(24 / 128 / 24px)으로 자른다.
- 소품: 발이 바닥에 닿게 아래 여백만 자른다.
- 구간 3~9: 하늘이 투명한 원본을 구간 색으로 다시 칠하고(불·창문 불빛은 그대로), 그림 아래 빈 곳을 메운다.

실행: python tools/make_bg_px.py
  →  resource/far_px_N.png, mid_px_N.png, sky_px_N.png (N = 1~9), ground_px.png,
     lane_px_left.png, lane_px_mid.png, lane_px_right.png, prop_px_*.png
(필요: pillow)
"""
import json
import os
import random
import sys
import math

from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'resource')
SRC = os.path.join(OUT, 'bg_px_src')
SCALE = 3                        # 먼·중간 배경 픽셀 크기
SKY_BANDS = 10                   # 원래 하늘 그림의 색 띠 수 (그러데이션의 기준 색)
SKY_H = 720                      # 하늘 그러데이션 높이 (화면 높이 그대로라 계단이 생기지 않는다)


def src(name):
    return Image.open(os.path.join(SRC, name)).convert('RGBA')


def save(im, name):
    im.save(os.path.join(OUT, name))
    print(name, im.size)


def lum(c):
    return (0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]) / 255


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def recolor(im, keep, dark, light, alpha, gain):
    """keep(c) 가 None 이면 지우고, 'cloud' 면 구름색, 아니면 밝기를 dark~light 로 다시 칠한다."""
    out = Image.new('RGBA', im.size)
    for y in range(im.height):
        for x in range(im.width):
            c = im.getpixel((x, y))
            k = keep(c)
            if k is None:
                continue
            if k == 'cloud':
                out.putpixel((x, y), (222, 230, 230, 90))
            else:
                out.putpixel((x, y), lerp(dark, light, min(1.0, lum(c) * gain)) + (alpha,))
    return out


def loop_wide(im):
    """좌우를 뒤집어 이어 붙여 반복 이음매를 없애고 SCALE 배로 키운다."""
    w = Image.new('RGBA', (im.width * 2, im.height))
    w.paste(im, (0, 0))
    w.paste(ImageOps.mirror(im), (im.width, 0))
    return w.resize((w.width * SCALE, w.height * SCALE), Image.NEAREST)


def layers():
    # 구간 1: 분홍빛 하늘을 지우고 회청색 안개 톤으로
    def far1(c):
        if c[3] < 128:
            return None
        if c[1] >= 225:
            return 'cloud'
        if c[0] > 215 and c[2] > 235:
            return None
        return 'land'

    def mid1(c):
        if c[3] < 128 or (c[2] > c[1] + 40 and c[0] > c[1] + 20):   # 분홍 하늘, 보라 먼 산
            return None
        return 'land'

    solid = lambda c: None if c[3] < 128 else 'land'
    save(loop_wide(recolor(src('far1_raw.png'), far1, (104, 122, 130), (186, 200, 204), 150, 1.4)), 'far_px_1.png')
    save(loop_wide(recolor(src('mid1_raw.png'), mid1, (58, 76, 66), (150, 170, 154), 220, 1.8)), 'mid_px_1.png')
    # 구간 2: 어두운 초록 숲
    save(loop_wide(recolor(src('far2_raw.png'), solid, (16, 30, 24), (70, 104, 84), 200, 1.1)), 'far_px_2.png')
    save(loop_wide(recolor(src('mid2_raw.png'), solid, (10, 20, 16), (44, 70, 54), 235, 1.3)), 'mid_px_2.png')
    # 구간 3~: 하늘이 투명한 원본(farN_raw / midN_raw). 밝기를 구간 색 범위로 다시 칠하고 아래 빈 곳은 메운다
    for n, (far, mid, glow) in ZONE_LAYERS.items():
        save(loop_wide(fill_below(retone(src('far%d_raw.png' % n), *far, glow))), 'far_px_%d.png' % n)
        save(loop_wide(fill_below(retone(src('mid%d_raw.png' % n), *mid, glow))), 'mid_px_%d.png' % n)


# 구간 3~9 배경 색: (먼 배경 (어두운 색, 밝은 색, 불투명도), 중간 배경 (...), 불빛 남기기)
# 불빛 남기기: 불·창문처럼 주황·노랑으로 빛나는 픽셀은 원래 색 그대로 둔다
ZONE_LAYERS = {
    3: (((22, 28, 48), (74, 88, 126), 215), ((12, 15, 28), (54, 64, 98), 240), False),     # 달밤의 고성
    6: (((118, 130, 144), (206, 214, 222), 175), ((60, 66, 70), (150, 158, 152), 235), False),   # 무너진 벽 아래
    7: (((96, 46, 60), (220, 136, 112), 200), ((34, 18, 26), (124, 66, 68), 238), False),    # 노을 평야
    4: (((40, 20, 18), (150, 72, 42), 220), ((20, 10, 10), (92, 42, 28), 242), True),       # 불타는 마을
    8: (((48, 104, 160), (204, 232, 250), 235), ((118, 102, 74), (228, 208, 162), 242), False),  # 처음 본 바다
    5: (((14, 13, 20), (74, 70, 88), 230), ((8, 8, 12), (50, 46, 60), 242), True),          # 공업 도시
    9: (((62, 52, 44), (164, 140, 112), 195), ((26, 21, 19), (94, 78, 62), 238), False),    # 항구 요새
}


def is_glow(c):
    return c[0] > 180 and c[0] - c[2] > 90 and c[1] > 70


def retone(im, dark, light, alpha, glow):
    """불투명한 픽셀만 남겨 밝기(아래위 2% 를 잘라 0~1 로 편다)를 dark~light 로 다시 칠한다."""
    px = [(x, y, im.getpixel((x, y))) for y in range(im.height) for x in range(im.width)]
    px = [p for p in px if p[2][3] >= 128]
    ls = sorted(lum(c) for _, _, c in px)
    lo, hi = ls[int(len(ls) * 0.02)], ls[int(len(ls) * 0.98)]
    out = Image.new('RGBA', im.size)
    for x, y, c in px:
        if glow and is_glow(c):
            out.putpixel((x, y), c[:3] + (255,))
            continue
        t = max(0.0, min(1.0, (lum(c) - lo) / max(1e-6, hi - lo)))
        out.putpixel((x, y), lerp(dark, light, t) + (alpha,))
    return out


def fill_below(im):
    """세로줄마다 처음 그림이 나온 곳 아래의 빈 픽셀을 그 줄의 가장 어두운 색으로 메운다 (땅 아래가 비지 않게)."""
    for x in range(im.width):
        col = [im.getpixel((x, y)) for y in range(im.height)]
        top = next((y for y, c in enumerate(col) if c[3] > 0), None)
        if top is None:
            continue
        dark = min((c for c in col if c[3] > 0), key=lum)
        for y in range(top, im.height):
            if col[y][3] == 0:
                im.putpixel((x, y), dark)
    return im


def skies():
    for n in range(1, 10):
        # 원래 하늘(sky_N)이 지워졌으면 이미 띠로 끊은 하늘을 다시 쓴다 (같은 결과)
        name = 'sky_%d.png' % n
        if not os.path.exists(os.path.join(OUT, name)):
            name = 'sky_px_%d.png' % n
        sky = Image.open(os.path.join(OUT, name)).convert('RGBA')
        # 띠마다 가운데 색을 뽑아, 그 사이를 끊김 없는 그러데이션으로 잇는다 (칸으로 나뉘어 보이지 않게)
        band = sky.height / SKY_BANDS
        keys = [(band * (i + 0.5) / sky.height, sky.getpixel((0, int(band * (i + 0.5))))[:3]) for i in range(SKY_BANDS)]
        out = Image.new('RGBA', (8, SKY_H))
        for y in range(SKY_H):
            t = (y + 0.5) / SKY_H
            i = max(0, min(SKY_BANDS - 2, int(t * SKY_BANDS - 0.5)))
            (t0, c0), (t1, c1) = keys[i], keys[i + 1]
            k = (t - t0) / (t1 - t0)                         # 양 끝은 같은 기울기로 조금 더 이어 간다
            c = tuple(max(0, min(255, round(c0[j] + (c1[j] - c0[j]) * k))) for j in range(3))
            for x in range(8):
                out.putpixel((x, y), c + (255,))
        save(out, 'sky_px_%d.png' % n)


GROUND_FEET = 16                 # 땅 타일에서 발이 닿는 줄 (위에서부터): 그 위는 풀잎
GROUND_DRAW = 78                 # background.py 가 땅을 길 높이보다 이만큼 아래에서 그린다
GROUND_W = 512                   # 땅 타일 폭 (넓게 해서 반복이 덜 보이게)
GROUND_RUN = (6, 16)             # 풀 그림을 섞어 이을 때 한 번에 가져오는 세로 조각 폭 (풀포기 모양이 살 만큼)
GROUND_SINK = 5                  # 발이 풀 윗면보다 이만큼 아래 (풀숲에 살짝 묻힌다)
GROUND_BOTTOM = (40, 56, 40)     # 땅 맨 아래 짙은 풀색 (config.GROUND_FILL 과 같게)
ART_SCALE = 0.5                  # 주인공처럼 큰 그림을 줄여 쓴다 (선이 가늘어 그림체가 맞는다)
LEDGE_SCALE = 0.55               # 공중 발판은 조금 덜 줄인다 (흙 두께가 보이게)


def shrink(im, k):
    """큰 그림을 부드럽게 줄이고, 반투명 가장자리는 또렷하게 끊는다"""
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    im.putalpha(im.getchannel('A').point(lambda v: 255 if v > 110 else 0))
    return im


def surface_row(im, need=0.7):
    """그림에서 땅 윗면 줄: 불투명한 칸이 가로의 need 이상인 첫 줄 (그 위는 풀잎)"""
    a = im.getchannel('A')
    for y in range(im.height):
        if sum(1 for x in range(im.width) if a.getpixel((x, y))) >= im.width * need:
            return y
    return 0


def ground():
    """바닥 땅 타일 GROUND_W × (GROUND_FEET + GROUND_DRAW): 주인공 그림체로 만든 들판 풀밭(ground2_raw)을 줄여 쓴다.
    발은 풀숲에 살짝 묻히고(GROUND_SINK), 원본의 세로 조각을 무작위로 섞어 이어 같은 무늬가 되풀이되지 않는다."""
    g = shrink(src('ground2_raw.png'), ART_SCALE)
    feet = surface_row(g, 0.95) + GROUND_SINK
    g = g.crop((0, feet - GROUND_FEET, g.width, g.height))
    import random as _r
    rnd = _r.Random(6)
    h = GROUND_FEET + GROUND_DRAW
    art = g.crop((0, 0, g.width, min(g.height, h)))           # 풀 그림을 아래까지 쓴다
    out = Image.new('RGBA', (GROUND_W, h))
    x = 0
    while x < GROUND_W:                                      # 원본의 세로 조각을 무작위로 골라 잇는다 (거울 반복·같은 무늬 반복 없이)
        run = min(rnd.randint(GROUND_RUN[0], GROUND_RUN[1]), GROUND_W - x)
        sx = rnd.randrange(0, art.width - run)
        out.paste(art.crop((sx, 0, sx + run, art.height)), (x, 0))
        x += run
    for y in range(art.height, h):                           # 그림보다 아래(화면 밖에 가까운 곳)는 맨 아래 줄에서 짙은 풀색으로
        d = (y - art.height) / max(1, h - art.height)
        for xx in range(GROUND_W):
            c = out.getpixel((xx, art.height - 1))
            out.putpixel((xx, y), lerp(c, GROUND_BOTTOM, min(1.0, 0.5 + d)) + (255,))
    save(out, 'ground_px.png')


def lanes():
    """공중 발판: 주인공 그림체로 만든 떠 있는 땅(ledge2_raw)을 줄여 왼끝·가운데·오른끝(24 / 128 / 24px)으로 자른다.
    가운데는 뒤집어 이어 끊김 없이 반복된다. background.LANE_DROP = 그림 높이 - 윗면 줄"""
    s = src('ledge2_raw.png')
    s = shrink(s.crop(s.getbbox()), LEDGE_SCALE)
    h = s.height
    save(s.crop((0, 0, 24, h)), 'lane_px_left.png')
    save(s.crop((s.width - 24, 0, s.width, h)), 'lane_px_right.png')
    cx = s.width // 2                                   # 가운데 64px (양 끝 둥근 부분은 빼고) 를 뒤집어 이어 128px
    half = s.crop((cx - 32, 0, cx + 32, h))
    mid = Image.new('RGBA', (128, h))
    mid.paste(half, (0, 0))
    mid.paste(ImageOps.mirror(half), (64, 0))
    save(mid, 'lane_px_mid.png')
    print('ledge height', h, 'surface row', surface_row(mid), '→ LANE_DROP', h - surface_row(mid))


PROP_SCALE = 0.85                # 나무를 원본보다 조금 낮게


PINE_VARIANTS = 4                # 들판 소나무 종류 수 (주인공 그림체로 만든 pine0~3_raw)
PINE_H = 100                     # 소나무 키 (화면 px)


def props():
    # 들판 소나무: 큰 그림을 줄여 쓴다 (주인공처럼 선이 가늘게). 와이어 나무마다 네 종류가 섞여 나온다
    for i in range(PINE_VARIANTS):
        p = src('pine%d_raw.png' % i)
        p = p.crop(p.getbbox())
        p = shrink(p, PINE_H / p.height)
        p = p.crop(p.getbbox())
        save(p, 'prop_px_pine_%d.png' % i)
        if i == 0:
            save(p, 'prop_px_pine.png')
    for name in ('bigtree',):
        p = src(name + '_raw.png')
        p = p.crop((0, 0, p.width, p.getbbox()[3]))
        p = p.resize((round(p.width * PROP_SCALE), round(p.height * PROP_SCALE)), Image.NEAREST)
        save(p, 'prop_px_%s.png' % name)
    # 구간 3~ 소품 (PixelLab 오브젝트): 둘레 여백만 잘라 원본 크기 그대로 (예전 소품과 키가 비슷하다)
    for name in ('tower', 'pillar', 'chimney', 'post', 'crane'):
        p = src(name + '_raw.png')
        save(p.crop(p.getbbox()), 'prop_px_%s.png' % name)


SAND_TOP = 10                    # 모래 땅 타일에서 모래 윗면 줄 (그 위는 비어 있다). 발은 GROUND_FEET 줄에 닿아 살짝 묻힌다


def sand_ground():
    """결말 모래밭의 바닥 타일 (ground_px 와 같은 크기): 바다 배경(mid_px_8) 아래쪽 모래 무늬를 잘라 쓴다.
    윗면은 밝은 모래 줄 한 줄, 아래로 갈수록 조금 어둡게."""
    mid = Image.open(os.path.join(OUT, 'mid_px_8.png')).convert('RGBA')
    h = GROUND_FEET + GROUND_DRAW
    art = mid.crop((0, mid.height - h, GROUND_W, mid.height))
    out = Image.new('RGBA', (GROUND_W, h))
    for y in range(SAND_TOP, h):
        d = (y - SAND_TOP) / (h - SAND_TOP)
        for x in range(GROUND_W):
            c = art.getpixel((x, y))[:3]
            if y == SAND_TOP:
                c = lerp(c, (236, 222, 184), 0.6)            # 햇빛 받은 윗면
            out.putpixel((x, y), lerp(c, (96, 84, 62), 0.35 * d) + (255,))
    save(out, 'ground_sand_px.png')


# 결말의 밝은 바다 (bg 10): 맑은 하늘, 흰 뭉게구름, 수평선 근처는 밝은 청록, 앞으로 올수록 짙은 파랑.
# 3배 작은 그림에 그리고 픽셀 그대로 3배로 키운다 (다른 배경과 같은 픽셀 크기). 가로는 이어 붙여도 끊기지 않는다.
SEA_PIX = 3
SEA_W, SEA_H = 1536 // SEA_PIX, 720 // SEA_PIX
SEA_HORIZON = 118                # 작은 그림에서 수평선 줄 (위에서부터)
SEA_FRAMES = 8                   # 바다 그림 장 수 (번갈아 보여 물결이 일렁인다). 게임은 background.SEA_FPS 로 넘긴다
SEA_SKY = ((22, 104, 214), (120, 196, 246), (206, 240, 252))    # 하늘: 맨 위 → 중간 → 수평선
SEA_WATER = ((214, 246, 250), (96, 206, 230), (34, 150, 214), (12, 84, 170), (6, 52, 128))   # 바다: 수평선 → 맨 앞
CLOUD = ((255, 255, 255), (232, 242, 250), (196, 216, 236))      # 구름: 밝은 면 → 그늘


def ramp(cols, t):
    t = max(0.0, min(1.0, t)) * (len(cols) - 1)
    i = min(len(cols) - 2, int(t))
    return lerp(cols[i], cols[i + 1], t - i)


DUNE = ((238, 219, 180), (214, 186, 139), (182, 150, 105), (144, 116, 82))
DUNE_RIDGES = ((111, 16, 0.52), (145, 24, 0.78), (185, 34, 1.0))


def sand_dunes(rnd):
    """결말 모래밭의 가까운 층 (mid_px_10): 풀 없는 모래 언덕 세 겹. 뒤 언덕이 수평선(바다)을 가린다.
    능선은 가로 주기가 그림 폭을 나누는 물결을 더해 만들어, 이어 붙여도 끊기지 않는다."""
    im = Image.new('RGBA', (SEA_W, SEA_H))
    for base, amp, k in DUNE_RIDGES:
        phases = [rnd.uniform(0, math.tau) for _ in range(3)]

        def top(x):
            angle = math.tau * x / SEA_W
            return base + amp * (0.57 * math.sin(angle + phases[0])
                                 + 0.30 * math.sin(2 * angle + phases[1])
                                 + 0.13 * math.sin(4 * angle + phases[2]))

        for x in range(SEA_W):
            y0 = int(top(x))
            slope = (top(x + 2) - top(x - 2)) / 4       # 오른쪽이 내려가는 면은 햇빛, 올라가는 면은 그늘 (부드럽게)
            shade = max(0.0, min(1.0, 0.43 + slope * 1.8))
            for y in range(max(0, y0), SEA_H):
                d = min(1.0, (y - y0) / 70)              # 능선에서 내려갈수록 조금 어둡게
                ripple = math.sin((y - y0) * 0.95 + 2 * math.sin(x * math.tau * 3 / SEA_W))
                t = 0.03 + 0.55 * shade + 0.28 * d + ripple * 0.035 * k
                c = ramp(DUNE, t)
                c = lerp(c, (224, 225, 200), 0.54 * (1 - k))
                im.putpixel((x, y), c + (255,))
    save(im.resize((SEA_W * SEA_PIX, SEA_H * SEA_PIX), Image.NEAREST), 'mid_px_10.png')


def flare_column():
    """아래에서부터 드러내며 그리는 한 줄의 반투명 연기."""
    image = Image.new('RGBA', (42, 210))
    for y in range(image.height):
        k = 1 - y / (image.height - 1)
        middle = 21 + 0.8 * math.sin(y * 0.33) + 0.7 * math.sin(y * 0.12)
        half = 5.5 + 6.0 * k + 1.6 * math.sin(y * 0.43)
        top = min(1.0, (1 - k) * 14)
        for x in range(image.width):
            plume = max(0.0, 1 - abs(x - middle) / half) ** 0.85
            grain = 0.88 + 0.12 * math.sin(x * 0.6 + y * 0.28)
            image.putpixel((x, y), (255, 255, 255, round(255 * plume * grain * top)))
    save(image.filter(ImageFilter.GaussianBlur(0.7)), 'flare_column.png')


def ending_wall():
    """낮은 덮개돌과 풍화 자국이 있는 긴 통석 성벽."""
    width, height = 880, 204
    image = Image.new('RGBA', (width, height))
    rnd = random.Random(91)
    corner = 24
    stains = Image.new('L', (44, 17))
    stains.putdata([rnd.randint(91, 163) for _ in range(stains.width * stains.height)])
    stains = stains.resize(image.size, Image.Resampling.BICUBIC)
    grains = Image.new('L', (294, 68))
    grains.putdata([rnd.randint(100, 153) for _ in range(grains.width * grains.height)])
    grains = grains.resize(image.size, Image.Resampling.BILINEAR)
    texture = Image.new('L', image.size, 128)
    brush = ImageDraw.Draw(texture)
    for _ in range(190):
        x, y = rnd.randrange(width), rnd.randrange(34, height)
        span = rnd.randrange(2, 14)
        brush.polygon([(x, y), (x + span // 3, y - 1), (x + span, y + 1),
                       (x + span // 2, y + rnd.randrange(2, 5))], fill=rnd.randint(112, 144))
    for x in range(width):
        # 끝면은 실제 두께만 드러내고, 긴 벽면은 같은 높이로 이어진다.
        lip = round(29 + (corner - x) * 0.26) if x < corner else 29
        for y in range(lip, height):
            k = (y - lip) / (height - lip)
            if x < corner:
                color = lerp((119, 118, 115), (91, 92, 88), k)
            else:
                color = lerp((151, 150, 144), (111, 116, 116), k)
            mottling = (stains.getpixel((x, y)) - 128) * 0.44
            grain = (grains.getpixel((x, y)) - 128) * 0.23
            chips = (texture.getpixel((x, y)) - 128) * 0.44
            cap = 12 if y < lip + 3 else -8 if y < lip + 5 else 0
            edge = 7 if x == corner else 0
            base_shadow = 13 * max(0, (k - 0.81) / 0.19) ** 1.7
            delta = mottling + grain + chips + cap + edge - base_shadow
            image.putpixel((x, y), tuple(round(c + delta) for c in color) + (255,))
    save(image, 'ending_wall_px.png')


def layer_fire_sites(name):
    """가까운 배경(mid_px_<name>.png) 윤곽에서 불 자리를 고른다 (초대형이 지나가면 숲·들판도 탄다).
    열마다 불투명이 시작되는 높이를 읽고, 불 폭 안의 모든 열이 낮은 곳(언덕·땅)인 자리만 쓴다.
    나무 기둥처럼 위까지 닿는 곳은 피해서 기둥 사이에서 불이 솟는다. 밑동은 윤곽 아래로 묻는다."""
    im = Image.open(os.path.join(OUT, f'mid_px_{name}.png')).convert('RGBA')
    w, h = im.size
    alpha = im.getchannel('A').load()
    top = []
    for x in range(w):
        y = 0
        while y < h and alpha[x, y] < 200:
            y += 1
        top.append(y)
    rnd = random.Random(sum(map(ord, name)) * 31)
    sites, x = [], rnd.uniform(20, 120)
    while x < w - 20:
        size = rnd.uniform(60, 140)
        cols = range(max(0, int(x - size * 0.45)), min(w, int(x + size * 0.45) + 1))
        deepest = max(top[c] for c in cols)
        if min(top[c] for c in cols) >= h * 0.35 and deepest < h - 20:
            sites.append([round(x), round(h - (deepest + 10)), round(size)])
        x += rnd.uniform(90, 210)
    with open(os.path.join(OUT, f'fire_sites_{name}.json'), 'w') as f:
        json.dump({'width': w, 'sites': sites}, f)
    print(f'fire_sites_{name}.json', len(sites))


def town_fire_haze():
    """시가지 뒤에서 솟는 불길 여섯 장. 배경과 같은 크기의 픽셀(게임에서 3배)로, 안개 낀 배경처럼 색을 눌렀다.
    아래는 넓고 위로 갈수록 갈라지는 혀 모양이고, 장마다 혀가 흔들린다."""
    cw, ch, frames = 24, 40, 6
    haze, k = (174, 173, 157), 0.32
    colors = [lerp(c, haze, k) for c in ((150, 62, 38), (198, 98, 52), (228, 150, 84), (240, 200, 128))]
    sheet = Image.new('RGBA', (cw * frames, ch))
    for f in range(frames):
        im = Image.new('RGBA', (cw, ch))
        d = ImageDraw.Draw(im)
        rnd = random.Random(4100 + f)
        for layer, color in enumerate(colors):
            shrink = 1 - layer * 0.24
            for tongue in range(4 - layer // 2):
                cx = cw / 2 + rnd.uniform(-5, 5) * shrink
                h = (ch - 4) * shrink * rnd.uniform(0.55, 1.0)
                w = cw * 0.42 * shrink * rnd.uniform(0.7, 1.0)
                sway = rnd.uniform(-4, 4)
                d.polygon([(cx - w / 2, ch - 1), (cx - w / 4 + sway / 2, ch - 1 - h * 0.55),
                           (cx + sway, ch - 1 - h), (cx + w / 4 + sway / 2, ch - 1 - h * 0.5),
                           (cx + w / 2, ch - 1)], fill=color + (255,))
        # 아래 1/4 은 옅어지며 사라진다 (밑동이 혹시 드러나도 뚝 끊긴 바닥이 보이지 않게)
        a = im.getchannel('A').load()
        fade = ch // 4
        for y in range(ch - fade, ch):
            k = (ch - 1 - y) / fade
            for x in range(cw):
                a[x, y] = round(a[x, y] * k)
        sheet.alpha_composite(im, (f * cw, 0))
    save(sheet, 'town_fire_haze_px.png')


def town_smoke():
    """불난 자리에서 오르는 연기 기둥 12장 (반복). 아래는 좁고 위로 갈수록 넓게 퍼지며 바람에 눕는다.
    안쪽 무늬(부드러운 잡음)가 장마다 위로 흘러가서 연기가 피어오르는 것처럼 보인다. 둥근 덩어리 없이 기둥 하나다."""
    cw, ch, frames, step = 40, 120, 12, 4
    period = frames * step                      # 무늬가 한 바퀴 도는 높이 (장 수 × 한 장에 오르는 픽셀)
    rnd = random.Random(5150)
    small = Image.new('L', (cw // 4, period // 4))
    small.putdata([rnd.randrange(256) for _ in range(small.width * small.height)])
    tile = Image.new('L', (cw // 4, period // 4 * 3))           # 위아래로 이어 붙여 늘린 뒤 가운데만 쓴다 (이음매 없이)
    for k in range(3):
        tile.paste(small, (0, k * small.height))
    tile = tile.resize((cw, period * 3), Image.Resampling.BICUBIC).crop((0, period, cw, period * 2))
    noise = tile.load()
    haze = (174, 173, 157)
    sheet = Image.new('RGBA', (cw * frames, ch))
    for f in range(frames):
        im = Image.new('RGBA', (cw, ch))
        px = im.load()
        for y in range(ch):
            t = 1 - y / (ch - 1)                     # 0 = 밑동, 1 = 꼭대기
            cx = cw * (0.34 + 0.30 * t * t)           # 위로 갈수록 바람 쪽으로 눕는다
            half = cw * (0.16 + 0.40 * t)
            v = min(1.0, t / 0.08) * (1 - t) ** 0.8
            for x in range(cw):
                g = max(0.0, 1 - abs(x + 0.5 - cx) / half)
                if g <= 0 or v <= 0:
                    continue
                n = noise[x, (y + f * step) % period] / 255
                a = 255 * 1.15 * g ** 0.9 * v * (0.30 + 0.70 * n)
                a = round(a / 32) * 32                # 단계를 나눠 배경처럼 뭉툭한 픽셀로
                if a <= 0:
                    continue
                shade = lerp((66, 60, 58), (128, 122, 118), min(1.0, n * 0.5 + t * 0.6))
                px[x, y] = lerp(shade, haze, 0.22) + (min(255, a),)
        sheet.alpha_composite(im, (f * cw, 0))
    save(sheet, 'town_smoke_px.png')


def town_fire():
    """기존 지붕과 벽 위에 얹을 작은 불꽃 네 장."""
    cell = 48
    sheet = Image.new('RGBA', (cell * 4, cell))
    for frame in range(4):
        rnd = random.Random(1002 + frame)
        im = Image.new('RGBA', (cell, cell))
        draw = ImageDraw.Draw(im)
        for x in range(4, 45, 5):
            floor = rnd.randrange(39, 47)
            h = rnd.randrange(10, 32)
            lean = rnd.randrange(-5, 14)
            draw.polygon([(x - 5, floor), (x - 4, floor - h // 3), (x + lean, floor - h),
                          (x + 3, floor - h // 2), (x + 6, floor)], fill=(189, 62, 28, 190))
            draw.polygon([(x - 3, floor), (x, floor - h // 2), (x + lean // 2, floor - h + 7),
                          (x + 2, floor - h // 3), (x + 4, floor)], fill=(242, 116, 42, 220))
            draw.polygon([(x - 1, floor), (x + 2, floor - h // 3), (x + 3, floor)],
                         fill=(255, 194, 91, 205))
        sheet.alpha_composite(im, (frame * cell, 0))
    save(sheet, 'town_fire_px.png')


def sea_bright():
    import random as _r
    rnd = _r.Random(10)
    # 하늘 (세로 띠: 8 × 720)
    sky = Image.new('RGBA', (8, 720))
    for y in range(720):
        t = y / (SEA_HORIZON * SEA_PIX)
        c = ramp(SEA_SKY, t)
        for x in range(8):
            sky.putpixel((x, y), c + (255,))
    save(sky, 'sky_px_10.png')
    # 먼 층: 구름 + 바다 (위쪽은 비워 하늘이 보인다)
    im = Image.new('RGBA', (SEA_W, SEA_H))
    # 뭉게구름: 원을 겹쳐 만들고, 아래쪽은 그늘색. 가로로 감싸 그려 끊김이 없다
    blobs = []
    for _ in range(26):
        cx, cy = rnd.uniform(0, SEA_W), rnd.uniform(SEA_HORIZON - 34, SEA_HORIZON - 6)
        for _ in range(rnd.randint(4, 8)):
            blobs.append((cx + rnd.uniform(-22, 22), cy + rnd.uniform(-8, 4), rnd.uniform(5, 13)))
    for _ in range(7):                                   # 높이 뜬 작은 구름
        cx, cy = rnd.uniform(0, SEA_W), rnd.uniform(18, 70)
        for _ in range(rnd.randint(3, 5)):
            blobs.append((cx + rnd.uniform(-12, 12), cy + rnd.uniform(-3, 3), rnd.uniform(3, 7)))
    for y in range(SEA_HORIZON):
        for x in range(SEA_W):
            best = None
            for bx, by, r in blobs:
                dx = min(abs(x - bx), SEA_W - abs(x - bx))
                d = (dx * dx + (y - by) ** 2 * 1.6) ** 0.5
                if d < r:
                    k = (y - (by - r)) / (2 * r)              # 위는 밝고 아래는 그늘
                    best = k if best is None else min(best, k)
            if best is not None:
                c = CLOUD[0] if best < 0.45 else CLOUD[1] if best < 0.75 else CLOUD[2]
                hz = max(0.0, (y - (SEA_HORIZON - 30)) / 30)  # 수평선 가까운 구름은 하늘빛이 섞여 옅다
                im.putpixel((x, y), lerp(c, SEA_SKY[2], 0.35 * hz) + (255,))
    # 바다: 여러 장으로 그려 번갈아 보여 준다 (물결이 살짝 흔들리고 반짝임이 깜빡인다)
    rows = []                                            # 물결 줄: (y, [(시작 x, 길이)], 흔들림 위상, 흔들림 폭)
    y = SEA_HORIZON + 2
    while y < SEA_H:
        t = (y - SEA_HORIZON) / (SEA_H - SEA_HORIZON)
        dashes, x = [], rnd.uniform(0, SEA_W)
        for _ in range(int(10 + 30 * (1 - t))):
            n = int(rnd.uniform(4, 10) + 30 * t)
            dashes.append((x, n))
            x += n + rnd.uniform(6, 40)
        rows.append((y, dashes, rnd.uniform(0, 6.28), 1.0 + 3.0 * t))
        y += max(2, int(2 + 9 * t * t))
    sparks = [(rnd.randrange(SEA_W), int(SEA_HORIZON + 1 + rnd.random() ** 2 * (SEA_H - SEA_HORIZON - 2)),
               rnd.uniform(0, 1)) for _ in range(700)]
    import math as _m
    for f in range(SEA_FRAMES):
        fr = im.copy()
        ph = 2 * _m.pi * f / SEA_FRAMES
        for y in range(SEA_HORIZON, SEA_H):              # 수평선에서 앞으로 올수록 짙어진다
            t = (y - SEA_HORIZON) / (SEA_H - SEA_HORIZON)
            base = ramp(SEA_WATER, t ** 0.8)
            for x in range(SEA_W):
                fr.putpixel((x, y), base + (255,))
        for y, dashes, p0, amp in rows:                  # 물결 줄: 줄마다 다른 박자로 좌우로 살짝 밀렸다 돌아온다
            t = (y - SEA_HORIZON) / (SEA_H - SEA_HORIZON)
            light = lerp(ramp(SEA_WATER, t ** 0.8), (235, 252, 255), 0.35 + 0.2 * (1 - t))
            dark = lerp(ramp(SEA_WATER, t ** 0.8), (4, 40, 110), 0.25)
            shift = amp * _m.sin(ph + p0)
            for x0, n in dashes:
                n2 = max(2, int(n * (0.85 + 0.15 * _m.sin(ph * 2 + p0 + x0))))   # 물결 길이도 조금씩 바뀐다
                for i in range(n2):
                    xx = int(x0 + shift + i) % SEA_W
                    fr.putpixel((xx, y), light + (255,))
                    if y + 1 < SEA_H and t > 0.25:
                        fr.putpixel((xx, y + 1), dark + (255,))
        for x, y, p0 in sparks:                          # 반짝임: 저마다 다른 때에 켜졌다 꺼진다
            if (p0 + f / SEA_FRAMES) % 1.0 < 0.35:
                fr.putpixel((x, y), (255, 255, 255, 255))
        for x in range(SEA_W):                           # 수평선: 밝은 한 줄
            fr.putpixel((x, SEA_HORIZON), (240, 252, 255, 255))
        big = fr.resize((SEA_W * SEA_PIX, SEA_H * SEA_PIX), Image.NEAREST)
        save(big, 'far_px_10_%d.png' % f)
        if f == 0:
            save(big, 'far_px_10.png')

    sand_dunes(rnd)
    # 햇빛 반짝임: 수평선 위의 햇무리 + 그 아래 물 위로 길게 늘어진 반짝이는 길 (화면에 붙여 그린다)
    gw, gh = 140, 240 - SEA_HORIZON + 40
    g = Image.new('RGBA', (gw, gh))
    for y in range(gh):
        for x in range(gw):
            dx = (x - gw / 2) / (gw / 2)
            if y < 40:                                   # 햇무리 (수평선 위)
                d = (dx * dx + ((y - 40) / 40) ** 2) ** 0.5
                a = max(0.0, 1 - d) ** 1.5
            else:                                        # 물 위의 빛길: 아래로 갈수록 넓고 옅다
                t = (y - 40) / (gh - 40)
                w = 0.18 + 0.6 * t
                a = max(0.0, 1 - abs(dx) / w) * (1 - t) ** 1.2
                if a > 0 and rnd.random() > 0.55:        # 물결에 부서진 빛
                    a *= 0.25
            if a > 0.04:
                g.putpixel((x, y), (255, 252, 236, int(255 * min(1.0, a))))
    save(g.resize((gw * SEA_PIX, gh * SEA_PIX), Image.NEAREST), 'sun_glare_px.png')


TOWN_W, TOWN_H = 768, 240
TOWN_ROOFS = ((112, 72, 56), (136, 86, 63), (123, 79, 63), (106, 75, 63))


def town_house(draw, rnd, x, ground, width, height, roof_height, haze, stories=1):
    """긴 기와 처마와 석조 정면이 골목을 마주 보는 집."""
    face = width * 3 // 4
    side = width - face
    top, ridge = ground - height, ground - height - roof_height
    ridge_left, ridge_right = x + side // 2, x + face + side // 2
    roof = rnd.choice(TOWN_ROOFS)
    stone = rnd.choice(((141, 133, 118), (153, 142, 120), (126, 129, 120)))
    trim = (91, 84, 74)

    def shade(color, light=1):
        color = tuple(round(c * light) for c in color)
        return lerp(color, haze[:3], haze[3])

    draw.rectangle((x, top, x + face, ground), fill=shade(stone))
    draw.polygon([(x + face, top), (ridge_right, ridge), (x + width, top - 6),
                  (x + width, ground - 6), (x + face, ground)], fill=shade(stone, 0.69))
    for by in range(top + 2, ground - 3, 4):
        for bx in range(x + 2 + by % 3, x + face - 2, 7):
            draw.line((bx, by, min(bx + 4, x + face - 1), by), fill=shade(stone, rnd.uniform(0.89, 1.05)))
    draw.polygon([(ridge_left, ridge), (ridge_right, ridge), (x + face + 2, top + 1), (x - 3, top + 1)],
                 fill=shade(roof))
    for y in range(ridge + 2, top, 3):
        t = (y - ridge) / roof_height
        left = round(ridge_left + (x - 3 - ridge_left) * t)
        right = round(ridge_right + (x + face + 2 - ridge_right) * t)
        draw.line((left + 1, y, right - 1, y), fill=shade(roof, 0.80))
        for tile in range(left + rnd.randint(2, 4), right - 1, 4):
            draw.line((tile, y + 1, tile, y + 2), fill=shade(roof, rnd.uniform(0.87, 1.16)))
    draw.line((ridge_left, ridge, ridge_right, ridge), fill=shade(roof, 1.24), width=2)
    draw.line((x - 3, top + 1, x + face + 2, top + 1), fill=shade(trim, 0.69), width=2)
    draw.line((x + face + 2, top + 1, ridge_right, ridge, x + width + 1, top - 5),
              fill=shade(roof, 0.76), width=2)
    if rnd.random() < 0.65:
        cx, cy = x + face * 2 // 3, ridge + roof_height // 2
        chimney = (125, 109, 88)
        draw.rectangle((cx, cy - 12, cx + 4, cy + 2), fill=shade(chimney))
        draw.line((cx + 4, cy - 12, cx + 4, cy + 2), fill=shade(chimney, 0.66))
        draw.line((cx - 1, cy - 12, cx + 5, cy - 12), fill=shade(chimney, 1.2), width=2)
    draw.line((x, ground - 3, x + face, ground - 3), fill=shade(trim), width=2)
    door = x + face // 2
    dy = min(15, height // 2)
    draw.rounded_rectangle((door - 4, ground - dy, door + 4, ground - 1), radius=3, fill=shade(trim, 0.65))
    draw.line((door, ground - dy + 3, door, ground - 2), fill=shade(trim, 1.15))
    level = height // stories
    for floor in range(stories):
        y = top + 6 + floor * level
        if floor:
            draw.line((x, y - 4, x + face, y - 4), fill=shade(stone, 1.13))
        for window in range(x + 7, x + face - 3, 9):
            if floor == stories - 1 and abs(window - door) <= 6:
                continue
            draw.rectangle((window - 2, y, window + 2, y + 8), fill=shade(stone, 1.21))
            draw.rectangle((window - 1, y + 1, window + 1, y + 7), fill=shade((50, 48, 47)))


def town_bell_tower(draw, x, ground, width, height):
    """안쪽 마을 지붕 사이로 솟은 종탑."""
    top = ground - height
    draw.rectangle((x, top, x + width, ground), fill=(132, 132, 119))
    draw.rectangle((x + width * 3 // 4, top, x + width, ground), fill=(104, 111, 106))
    draw.polygon([(x - 2, top), (x + width // 2, top - 16), (x + width + 3, top)],
                 fill=(112, 82, 70))
    draw.line((x - 2, top, x + width + 3, top), fill=(168, 164, 144), width=2)
    left, right = x + width // 4, x + width * 2 // 3
    draw.rounded_rectangle((left, top + 8, right, top + 24), radius=4, fill=(70, 83, 84))
    draw.line((x - 1, top + 27, x + width + 1, top + 27), fill=(164, 160, 142), width=2)
    for y in range(top + 38, ground - 5, 8):
        draw.line((x + 1, y, x + width - 1, y), fill=(118, 123, 114))


def town_grass(draw, rnd, top, bottom, color, count):
    """흙길과 주택 사이에 낮은 풀 무늬를 얹는다."""
    for _ in range(count):
        x = rnd.randrange(TOWN_W)
        y = rnd.randint(top, bottom)
        tint = lerp(color, (210, 194, 145) if rnd.random() < 0.45 else (61, 75, 54), rnd.uniform(0.15, 0.42))
        draw.line((x, y, x + rnd.randint(1, 5), y), fill=tint)


def town_sky(name, top, horizon):
    sky = Image.new('RGB', (8, SKY_H))
    draw = ImageDraw.Draw(sky)
    for y in range(SKY_H):
        draw.line((0, y, sky.width, y), fill=lerp(top, horizon, y / SKY_H))
    save(sky, f'sky_px_{name}.png')


def town_layer(image, name, layer):
    save(image.resize((image.width * SCALE, image.height * SCALE), Image.Resampling.NEAREST),
         f'{layer}_px_{name}.png')


def beast_town():
    name = 'beast_town'
    rnd = random.Random(130)
    town_sky(name, (108, 154, 183), (218, 219, 180))
    far = Image.new('RGBA', (TOWN_W, TOWN_H))
    draw = ImageDraw.Draw(far)
    for x, y, width in ((17, 34, 57), (141, 49, 96), (470, 32, 126), (640, 51, 38)):
        draw.polygon([(x, y + 5), (x + width // 4, y + 3), (x + width // 2, y),
                      (x + width * 3 // 4, y + 2), (x + width, y + 6),
                      (x + width // 3, y + 8)], fill=(223, 229, 215, 148))
    # 층층이 겹치는 능선과 빛을 받은 바위 사면
    peaks = [(0, 113), (49, 117), (76, 110), (117, 106), (154, 88), (195, 92),
             (219, 83), (276, 113), (305, 118), (394, 112), (438, 92), (466, 76),
             (505, 54), (528, 63), (566, 62), (582, 79), (612, 86), (657, 109),
             (708, 118), (751, 113), (768, 113)]
    draw.polygon(peaks + [(TOWN_W, TOWN_H), (0, TOWN_H)], fill=(104, 140, 127))
    for points in (
        [(154, 88), (176, 96), (144, 102), (113, 114), (97, 111)],
        [(505, 54), (528, 63), (533, 72), (515, 69), (484, 98), (458, 104), (469, 88)],
        [(566, 62), (582, 79), (619, 90), (591, 92), (564, 80), (544, 82)],
    ):
        draw.polygon(points, fill=(136, 163, 145))
    for _ in range(3400):
        x, y = rnd.randrange(TOWN_W), rnd.randrange(56, 143)
        color = far.getpixel((x, y))
        if color[3] == 255:
            contrast = (86, 117, 114) if rnd.random() < 0.52 else (165, 182, 158)
            draw.point((x, y), fill=lerp(color[:3], contrast, rnd.uniform(0.1, 0.3)))
    hills = [(0, 141), (80, 130), (155, 115), (204, 122), (289, 138), (339, 138),
             (411, 123), (462, 119), (537, 129), (610, 143), (694, 133), (768, 141)]
    draw.polygon(hills + [(TOWN_W, TOWN_H), (0, TOWN_H)], fill=(121, 151, 118))
    town_layer(far, name, 'far')

    mid = Image.new('RGBA', (TOWN_W, TOWN_H))
    draw = ImageDraw.Draw(mid)
    rnd.seed(130)
    field = (130, 151, 99)
    draw.polygon([(0, 181), (87, 173), (172, 183), (270, 178), (382, 160),
                  (480, 161), (605, 180), (685, 183), (768, 181),
                  (768, 240), (0, 240)], fill=field)
    draw.polygon([(0, 215), (85, 201), (214, 217), (315, 208), (414, 185),
                  (510, 192), (643, 213), (728, 214), (768, 215),
                  (768, 240), (0, 240)], fill=(110, 137, 88))
    town_grass(draw, rnd, 185, 239, field, 1450)
    town_layer(mid, name, 'mid')

    # 주택가는 한 번만 지나간다. 뒤로 갈수록 집 사이가 넓어지고 풀밭으로 이어진다.
    street = Image.new('RGBA', (1110, TOWN_H))
    draw = ImageDraw.Draw(street)
    for x, ground, width in ((19, 166, 52), (69, 169, 44), (122, 164, 50), (176, 168, 63),
                             (245, 165, 48), (303, 170, 61), (370, 165, 39), (422, 166, 55),
                             (551, 167, 41), (670, 169, 50)):
        town_house(draw, rnd, x, ground, width, rnd.randint(20, 25), rnd.randint(13, 19),
                   (151, 169, 146, 0.38))
    for x, ground, width in ((4, 201, 58), (77, 205, 45), (132, 198, 58), (206, 207, 67),
                             (287, 200, 52), (350, 205, 64), (449, 195, 58), (519, 202, 47),
                             (630, 194, 59), (741, 201, 42), (872, 198, 54), (1013, 196, 44)):
        draw.ellipse((x - 8, ground - 4, x + width + 9, ground + 4), fill=(102, 120, 80))
        town_house(draw, rnd, x, ground, width, rnd.randint(23, 29), rnd.randint(17, 24),
                   (157, 173, 145, 0.18))
    town_layer(street, name, 'street')


def armor_town():
    name = 'armor_town'
    town_sky(name, (101, 147, 173), (208, 215, 199))
    far = Image.new('RGBA', (TOWN_W, TOWN_H))
    draw = ImageDraw.Draw(far)
    far_rnd = random.Random(186)
    # 성 밖 시가지의 낮은 기와지붕 너머로 하늘이 열린다.
    draw.rectangle((0, 159, TOWN_W, TOWN_H), fill=(158, 161, 146))
    for x in (5, 32, 72, 106, 135, 163, 201, 237, 272, 295, 339, 371,
              393, 426, 459, 489, 530, 553, 587, 620, 659, 690, 724):
        town_house(draw, far_rnd, x, far_rnd.randint(165, 175), far_rnd.randint(24, 37),
                   far_rnd.randint(23, 36), far_rnd.randint(12, 19), (175, 185, 180, 0.72))
    town_layer(far, name, 'far')

    mid = Image.new('RGBA', far.size)
    draw = ImageDraw.Draw(mid)
    rnd = random.Random(185)
    draw.rectangle((0, 186, TOWN_W, TOWN_H), fill=(145, 142, 122))
    draw.rectangle((0, 216, TOWN_W, TOWN_H), fill=(130, 131, 110))
    town_grass(draw, rnd, 188, 239, (145, 142, 122), 1150)
    houses = []      # (x, 너비, 지붕 꼭대기 y): 불 붙일 자리를 고를 때 쓴다
    for x in (10, 54, 120, 168, 206, 252, 335, 385, 418, 486, 555, 606, 642, 708):
        ground, width, height, roof = rnd.randint(162, 180), rnd.randint(39, 51), rnd.randint(22, 30), rnd.randint(17, 25)
        town_house(draw, rnd, x, ground, width, height, roof, (166, 172, 163, 0.46))
        houses.append((x, width, ground - height - roof))
    town_bell_tower(draw, 124, 177, 18, 65)
    town_bell_tower(draw, 579, 190, 24, 90)
    for x, width, stories in ((25, 66, 2), (95, 41, 1), (183, 53, 2), (238, 71, 2), (352, 49, 1),
                              (406, 61, 2), (485, 55, 1), (535, 77, 2), (662, 43, 1), (709, 53, 2)):
        height = rnd.randint(36, 44) if stories == 2 else rnd.randint(24, 31)
        ground, roof = rnd.randint(193, 212), rnd.randint(20, 28)
        town_house(draw, rnd, x, ground, width, height, roof, (174, 173, 157, 0.21), stories)
        houses.append((x, width, ground - height - roof))
    town_layer(mid, name, 'mid')
    town_fire_sites(houses, name, mid)


def town_fire_sites(houses, name, mid):
    """불이 붙을 자리: 집마다 지붕 뒤 하나, 이웃한 집 사이 골목 하나. 크기는 집 크기를 따라 제각각.
    게임은 이 자리에 가까운 배경 층 바로 뒤에서 불을 그린다 (불 아랫부분은 앞의 지붕에 가린다).
    값: [x, 그림 바닥에서 불 밑동까지 높이, 불 키] (게임 픽셀 = 원본 × SCALE)"""
    rnd = random.Random(77)
    sites = []
    for x, width, ridge in houses:
        cx = x + width * rnd.uniform(0.3, 0.7)
        sites.append([cx, ridge + rnd.uniform(4, 9), width * rnd.uniform(0.45, 0.85)])
    ordered = sorted(houses)
    for (x1, w1, r1), (x2, w2, r2) in zip(ordered, ordered[1:]):
        gap = (x1 + w1 + x2) / 2
        if x2 - (x1 + w1) > -12:            # 지붕 사이가 벌어진 골목: 낮은 데서 큰 불이 솟는다
            sites.append([gap, max(r1, r2) + rnd.uniform(8, 16), rnd.uniform(26, 44)])
    sites.sort()
    # 불 밑동은 그 폭 안의 모든 열에서 앞 그림(불투명)에 가려지는 깊이까지 내린다 (밑동이 보이면 안 된다)
    alpha = mid.getchannel('A').load()
    top = []
    for x in range(TOWN_W):
        y = 0
        while y < TOWN_H and alpha[x, y] < 200:
            y += 1
        top.append(y)
    for site in sites:
        x, base, size = site
        cols = range(max(0, int(x - size * 0.45)), min(TOWN_W, int(x + size * 0.45) + 1))
        site[1] = max(base, max(top[c] for c in cols) + 4)
    data = [[round(x * SCALE), round((TOWN_H - base) * SCALE), round(size * SCALE)] for x, base, size in sites]
    with open(os.path.join(OUT, f'fire_sites_{name}.json'), 'w') as f:
        json.dump({'width': TOWN_W * SCALE, 'sites': data}, f)
    print(f'fire_sites_{name}.json', len(data))


def town_beam():
    """마을에서 와이어를 거는 온전한 나무 기둥."""
    image = Image.new('RGBA', (25, 51))
    draw = ImageDraw.Draw(image)
    draw.polygon([(6, 48), (10, 43), (11, 5), (19, 5), (19, 43), (22, 49)],
                 fill=(60, 47, 36))
    draw.rectangle((12, 6, 17, 46), fill=(113, 83, 57))
    draw.line((13, 7, 13, 44), fill=(151, 111, 69))
    draw.polygon([(7, 43), (4, 45), (5, 38), (13, 23), (14, 28)], fill=(88, 66, 45))
    draw.line((6, 39, 12, 25), fill=(133, 99, 61))
    draw.rectangle((9, 2, 20, 6), fill=(75, 63, 52))
    draw.line((10, 2, 19, 2), fill=(139, 118, 87))
    draw.rectangle((5, 47, 22, 49), fill=(91, 85, 72))
    save(image.resize((50, 102), Image.Resampling.NEAREST), 'prop_px_town_beam.png')


if __name__ == '__main__':
    if '--towns' not in sys.argv:
        layers()
        skies()
        ground()
        sand_ground()
        sea_bright()
        lanes()
        props()
    beast_town()
    armor_town()
    town_beam()
    flare_column()
    ending_wall()
    town_fire()
    town_fire_haze()
    town_smoke()
    for mid in sorted(os.listdir(OUT)):          # 시가지 말고 다른 가까운 배경들도 불 자리를 뽑는다
        if mid.startswith('mid_px_') and mid.endswith('.png') and mid != 'mid_px_armor_town.png':
            layer_fire_sites(mid[len('mid_px_'):-len('.png')])
