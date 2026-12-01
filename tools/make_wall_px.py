"""우리 벽 픽셀 그림 생성기: 거대한 돌 성벽(부벽 기둥, 빗물 얼룩, 성가퀴)과 옆에서 본 아주 큰 성문.

작게(1/3) 그린 뒤 3배로 키운다 (배경 그림과 같은 픽셀 크기).
실행: python tools/make_wall_px.py
  →  resource/wall_px.png       성벽 한 칸 (왼쪽으로 이어 붙인다, 위쪽 성가퀴 사이는 투명)
     resource/wall_px_end.png   성벽 오른쪽 끝 (큰 모서리 기둥)
     resource/gate_px_side.png  옆에서 본 성문 문짝 (벽 앞면에 붙어 위로 올라가며 열린다)
(필요: pillow)
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'resource')
S = 3                    # 키우는 배율
H = 240                  # 그림 높이 (작은 그림 기준, ×3 = 화면 720)
TILE = 180               # 성벽 한 칸 폭 (×3 = 540)
MERLON = (14, 9, 10)     # 성가퀴: 폭, 사이 폭, 높이

STONE = (148, 140, 128)
STONE_D = (118, 111, 102)
JOINT = (92, 86, 80)
PILLAR = (164, 156, 143)
PILLAR_HI = (186, 178, 164)
PILLAR_SH = (96, 90, 84)
STAIN = (70, 66, 62)
MOSS = (92, 108, 74)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def stone_wall(w, seed):
    """돌 벽면: 줄눈 + 돌마다 조금씩 다른 밝기 + 아래로 갈수록 어두워짐"""
    rnd = random.Random(seed)
    im = Image.new('RGBA', (w, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    course = 8
    for row, y in enumerate(range(0, H, course)):
        off = 0 if row % 2 else 9
        x = -off
        while x < w:
            bw = rnd.choice((16, 18, 20, 22))
            dark = 0.25 + 0.55 * (y / H) + rnd.uniform(-0.12, 0.12)
            col = mix(STONE, STONE_D, max(0.0, min(1.0, dark)))
            d.rectangle((x, y, x + bw - 1, y + course - 1), fill=col + (255,))
            d.line((x, y, x + bw - 1, y), fill=mix(col, (210, 200, 185), 0.18) + (255,))      # 윗면 빛
            d.line((x + bw - 1, y, x + bw - 1, y + course - 1), fill=JOINT + (255,))          # 세로 줄눈
            d.line((x, y + course - 1, x + bw - 1, y + course - 1), fill=JOINT + (255,))      # 가로 줄눈
            x += bw
    # 빗물 얼룩: 위에서 아래로 흘러내린 어두운 자국
    for _ in range(w // 9):
        sx = rnd.randrange(w)
        sy = rnd.randrange(10, H // 2)
        ln = rnd.randrange(30, 140)
        for y in range(sy, min(H, sy + ln)):
            a = 1 - (y - sy) / ln
            if rnd.random() < 0.85:
                px = im.getpixel((sx, y))
                im.putpixel((sx, y), mix(px[:3], STAIN, 0.35 * a) + (255,))
        sx += rnd.choice((-1, 1))
    # 아래쪽 이끼
    for _ in range(w // 3):
        x, y = rnd.randrange(w), rnd.randrange(H - 26, H)
        im.putpixel((x, y), MOSS + (255,))
    return im


def pillar(im, x, pw, seed):
    """부벽 기둥: 벽에서 튀어나온 넓은 기둥. 왼쪽은 밝고 오른쪽 옆면은 그늘"""
    rnd = random.Random(seed)
    d = ImageDraw.Draw(im)
    side = max(4, pw // 4)
    for y in range(0, H):
        t = y / H
        d.line((x, y, x + pw - side - 1, y), fill=mix(PILLAR, STONE_D, 0.5 * t) + (255,))
        d.line((x + pw - side, y, x + pw - 1, y), fill=mix(PILLAR_SH, (60, 56, 52), 0.5 * t) + (255,))
    d.line((x, 0, x, H), fill=PILLAR_HI + (255,))
    d.line((x + 1, 0, x + 1, H), fill=mix(PILLAR_HI, PILLAR, 0.5) + (255,))
    for y in range(6, H, 12):                                                    # 큰 돌 줄눈
        d.line((x + 2, y, x + pw - side - 1, y), fill=JOINT + (255,))
    # 기둥에도 얼룩
    for _ in range(3):
        sx = x + rnd.randrange(3, pw - side - 1)
        sy = rnd.randrange(10, 80)
        for y in range(sy, min(H, sy + rnd.randrange(40, 120))):
            px = im.getpixel((sx, y))
            im.putpixel((sx, y), mix(px[:3], STAIN, 0.3) + (255,))


def crenel(im):
    """위쪽 성가퀴: 톱니 사이를 투명하게 판다"""
    mw, gap, mh = MERLON
    d = ImageDraw.Draw(im)
    x = 0
    while x < im.width:
        d.rectangle((x + mw, 0, x + mw + gap - 1, mh - 1), fill=(0, 0, 0, 0))
        d.line((x, mh, x + mw - 1, mh), fill=(0, 0, 0, 0))
        d.line((x, 0, x + mw - 1, 0), fill=PILLAR_HI + (255,))                  # 성가퀴 윗면 빛
        x += mw + gap
    d.line((0, mh, im.width, mh), fill=PILLAR_HI + (255,))


def up(im):
    return im.resize((im.width * S, im.height * S), Image.NEAREST)


def wall_tile():
    im = stone_wall(TILE, 1)
    pillar(im, 0, 26, 2)
    pillar(im, 98, 22, 3)
    crenel(im)
    return im


def wall_end():
    """오른쪽 끝: 크고 두꺼운 모서리 기둥 (벽 두께가 보이는 옆면 그늘 포함)"""
    w = 60
    im = stone_wall(w, 7)
    pillar(im, 4, 50, 8)
    crenel(im)
    return im


GATE_T, GATE_H = 9, 110     # 성문을 옆에서 본 두께 · 높이 (작은 그림 기준, ×3 = 27 × 330)


def gate_side():
    """옆에서 본 성문: 쇠띠를 두른 두꺼운 나무 문짝. 아래 끝에는 뾰족한 쇠날"""
    w, h = GATE_T, GATE_H + 4
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    wood, wood_hi, wood_d = (96, 70, 50), (128, 96, 70), (58, 42, 32)
    iron, iron_hi = (58, 58, 64), (98, 98, 106)
    d.rectangle((0, 0, w - 1, GATE_H - 1), fill=wood + (255,))
    d.line((0, 0, 0, GATE_H - 1), fill=wood_hi + (255,))            # 왼쪽 모서리 빛
    d.line((w - 1, 0, w - 1, GATE_H - 1), fill=wood_d + (255,))     # 오른쪽 그늘
    for y in range(3, GATE_H - 4, 7):                               # 나뭇결
        d.point((2 + (y // 7) % 4, y), fill=wood_d + (255,))
    for y in range(6, GATE_H - 4, 16):                              # 쇠띠 + 못
        d.rectangle((0, y, w - 1, y + 2), fill=iron + (255,))
        d.line((0, y, w - 1, y), fill=iron_hi + (255,))
        d.point((w // 2, y + 1), fill=(160, 160, 168, 255))
    for x in (1, 4, 7):                                             # 아래 끝 쇠날
        d.polygon([(x - 1, GATE_H), (x + 1, GATE_H), (x, GATE_H + 3)], fill=iron + (255,))
    return im


# ------------------------------------------------ 벽이 무너지는 장면
# 벽 오른쪽 끝을 여러 장으로 그린다. 금이 간 뒤 벽 끝부분이 벽돌 덩어리로 쪼개져 무너져 내리고,
# 바닥에 벽돌 잔해 더미가 쌓인다. 남은 벽은 들쭉날쭉하게 부서진 단면을 드러낸다.
BREAK_W = 200            # 원래 벽을 덮는 폭 (작은 그림 기준, ×3 = 600)
BREAK_PAD = 60           # 벽 앞(오른쪽)으로 잔해가 쏟아져 나오는 폭 (×3 = 180)
BREAK_FRAMES = 14
BREAK_DT = 1 / 12        # 한 장 사이의 시간 (config.WALL_BREAK_FPS 와 같게)
WALL_X, WALL_LEFT = 150, -3000   # config.WALL_X, wall.WALL_LEFT 와 같아야 원래 벽과 이어진다
ROCK_D = (52, 48, 45)
BLOCK = (12, 8)          # 무너질 때 쪼개지는 벽돌 덩어리 크기
GRAVITY = 1400.0


def break_base(tile, end):
    """그 자리의 원래 벽: 왼쪽은 반복되는 벽 칸, 오른쪽 60칸은 모서리 기둥"""
    im = Image.new('RGBA', (BREAK_W, H), (0, 0, 0, 0))
    left = WALL_X - BREAK_W * S                       # 이 장의 왼쪽 끝 (화면 좌표)
    for x in range(BREAK_W - end.width):
        tx = ((left + x * S - WALL_LEFT) % (TILE * S)) // S
        im.paste(tile.crop((tx, 0, tx + 1, H)), (x, 0))
    im.paste(end, (BREAK_W - end.width, 0))
    return im


def broken_edge(rnd):
    """남는 벽의 오른쪽 끝 x (높이 y 마다). 위는 많이, 아래는 덜 무너져 비스듬하고 들쭉날쭉하다"""
    edge, x = [], 0.0
    for y in range(H):
        if y % BLOCK[1] == 0:
            x = 34 + 86 * (y / H) ** 1.3 + rnd.uniform(-7, 7)
        edge.append(int(x))
    return edge


def crack_lines(d, k, rnd, edge):
    """무너질 경계를 따라 먼저 금이 간다"""
    for y0 in range(6, H - 6, 18):
        x, y = edge[y0] + rnd.uniform(-3, 3), float(y0)
        for _ in range(int(rnd.randrange(3, 8) * k)):
            nx, ny = x + rnd.uniform(-4, 4), y + rnd.uniform(2, 5)
            d.line((x, y, nx, ny), fill=ROCK_D + (255,))
            x, y = nx, ny


def wall_break_sheet():
    tile, end = wall_tile(), wall_end()
    base = break_base(tile, end)
    rnd = random.Random(31)
    edge = broken_edge(rnd)
    bw, bh = BLOCK
    full = BREAK_W + BREAK_PAD

    # 무너지는 덩어리: 경계 오른쪽의 벽돌 칸들. 일부만 잔해로 남고 나머지는 부서져 먼지가 된다
    blocks = []
    for by in range(0, H, bh):
        row_off = 0 if (by // bh) % 2 else bw // 2
        for bx in range(-row_off, BREAK_W, bw):
            x0 = max(bx, edge[by])
            if x0 >= min(bx + bw, BREAK_W):
                continue
            piece = base.crop((x0, by, min(bx + bw, BREAK_W), by + bh))
            if piece.getbbox() is None:
                continue
            blocks.append(dict(img=piece, x=x0, y=by,
                               delay=0.10 + (H - by) / H * 0.18 + rnd.uniform(0, 0.10),   # 위쪽이 먼저 내려앉는다
                               vx=rnd.uniform(-10, 90)))
    # 잔해 더미: 남은 벽 발치에서 벽 앞까지 낮은 언덕. 벽돌 조각을 빈틈없이 채워 넣은 무늬
    left, peak, top_h = edge[H - 1] - 30, edge[H - 1] + 18, 78
    mound = []
    for x in range(full):
        if x < left:
            h = 0.0
        elif x < peak:
            h = top_h * math.sin((x - left) / (peak - left) * math.pi / 2) ** 1.2
        else:
            h = top_h * max(0.0, 1 - ((x - peak) / (full - peak)) ** 1.6)
        mound.append(h)
    for x0 in range(0, full, 5):                                   # 윗면을 조각 단위로 들쭉날쭉하게
        n = rnd.uniform(-6, 6) if mound[x0] > 4 else 0
        for x in range(x0, min(full, x0 + 5)):
            mound[x] = max(0.0, mound[x] + n)
    rubble = Image.new('RGBA', (full, H), (0, 0, 0, 0))
    for y in range(H, H - top_h - 12, -5):
        x = -rnd.randrange(8)
        while x < full:
            w = rnd.choice((6, 8, 9, 11, 13))
            sx, sy = rnd.randrange(0, BREAK_W - w), rnd.randrange(0, H - 6)
            piece = base.crop((sx, sy, sx + w, sy + 6))
            piece = Image.blend(piece, Image.new('RGBA', piece.size, (80, 75, 70, 255)), rnd.uniform(0.15, 0.45))
            pd = ImageDraw.Draw(piece)
            pd.line((0, 5, w - 1, 5), fill=ROCK_D + (255,))
            pd.line((w - 1, 0, w - 1, 5), fill=ROCK_D + (255,))
            rubble.alpha_composite(piece, (x, y - 6 + rnd.randrange(-1, 2)))
            x += w - rnd.randrange(0, 2)
    total = len(blocks)
    sheet = Image.new('RGBA', (full * BREAK_FRAMES, H), (0, 0, 0, 0))
    for f in range(BREAK_FRAMES):
        t = f * BREAK_DT
        im = Image.new('RGBA', (full, H), (0, 0, 0, 0))
        wall = base.copy()
        if f == 0:
            crack_lines(ImageDraw.Draw(wall), 1.0, random.Random(5), edge)
            im.paste(wall, (0, 0))
            sheet.paste(im, (f * full, 0))
            continue
        # 남는 벽: 경계 오른쪽을 지우고 부서진 단면을 어둡게
        px = wall.load()
        for y in range(H):
            for x in range(edge[y], BREAK_W):
                px[x, y] = (0, 0, 0, 0)
            for x in range(max(0, edge[y] - 3), edge[y]):
                if px[x, y][3]:
                    px[x, y] = mix(px[x, y][:3], ROCK_D, 0.65) + (255,)
        im.paste(wall, (0, 0))
        # 무너지는 덩어리 (더미 윗면에 닿으면 더미의 일부가 된다)
        landed = 0
        falling = []
        grow = None
        for b in blocks:
            s_ = t - b['delay']
            if s_ <= 0:
                falling.append((b['img'], b['x'], b['y']))          # 아직 붙어 있다
                continue
            y = b['y'] + 0.5 * GRAVITY * s_ * s_
            x = b['x'] + b['vx'] * s_
            cx = int(min(full - 1, max(0, x + b['img'].width / 2)))
            if y + b['img'].height >= H - mound[cx] * 0.85:
                landed += 1
                continue
            falling.append((b['img'], x, y))
        grow = min(1.0, (landed / total) ** 0.7) if total else 1.0
        if grow > 0:
            mask = Image.new('L', (full, H), 0)
            mp = mask.load()
            for x in range(full):
                for y in range(int(H - mound[x] * grow), H):
                    mp[x, y] = 255
            layer = Image.new('RGBA', (full, H), (0, 0, 0, 0))
            layer.paste(rubble, (0, 0), mask)
            im.alpha_composite(layer)
        for img, x, y in falling:
            if -img.width < x < full:
                im.alpha_composite(img, (int(x), int(y)))
        sheet.paste(im, (f * full, 0))
    return sheet


def main():
    up(wall_tile()).save(os.path.join(OUT, 'wall_px.png'))
    up(wall_end()).save(os.path.join(OUT, 'wall_px_end.png'))
    up(gate_side()).save(os.path.join(OUT, 'gate_px_side.png'))
    up(wall_break_sheet()).save(os.path.join(OUT, 'wall_break_px.png'))
    print('wall_px', TILE * S, H * S, 'gate', GATE_T * S, GATE_H * S, 'break', (BREAK_W + BREAK_PAD) * S, BREAK_FRAMES)


if __name__ == '__main__':
    main()
