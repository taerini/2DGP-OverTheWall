"""PixelLab 주인공(애니메이션풍 128px) 시트 합치기.

PixelLab 에서 만든 캐릭터의 오른쪽(east) 동작 프레임을 resource/hero/src/<동작>/east/ 에 받아 두고,
줄마다 쓸 프레임을 골라 한 장으로 붙인다. 프레임 캔버스(172×172)를 그대로 한 칸으로 쓰므로
모든 프레임의 발 위치가 처음부터 맞아 있다.
- 줄마다 프레임 수가 다르다 (부드럽게 보이도록 대부분 16장). 줄 이름·프레임 수는 meta 에 적는다.
- 눈: PixelLab 이 그린 형광 초록을 차분한 청록으로 바꾼다 (EYE_*).

실행: python tools/make_hero.py
  →  resource/hero/hero.png, resource/hero/hero_meta.json
  --spear: 기존 주인공 시트와 PixelLab 뇌창으로 장착 시트만 만든다
(필요: pillow)
"""
import colorsys
import json
import os
import sys

from PIL import Image, ImageFilter, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'resource', 'hero')
SRC = os.path.join(OUT, 'src')
CELL = 172

# 줄: (시트 줄 이름, PixelLab 동작 폴더, 쓸 프레임 번호들). 줄 순서는 player.ROWS 와 같다
R = range
RUN = list(R(3, 13))
ROWS = [
    ('run',    'run',           RUN),             # 정확히 한 걸음 주기(두 발) 10장: 12번 다음이 3번과 이어진다
    ('slash',  'run_slash',     list(R(1, 17))),             # 달리는 보폭 그대로 칼을 앞으로 휘두른다
    ('wire_slash', 'wire_slash', list(R(1, 17))),            # 와이어로 날며 몸을 활처럼 젖혔다가 칼을 크게 내리친다
    ('wire',   'wire_fly',      list(R(1, 16))),             # 0번은 몸을 눕히는 중
    ('air',    'air_jump',      list(R(1, 9)) + list(R(9, 16)) + [15]),   # 앞 8장 상승, 뒤 8장 하강
    ('spinE',  'spin_attack',   list(R(5, 16))),             # 앞쪽은 회전 전 자세
    ('hit',    'hit_knockback', list(R(12))),
    ('death',  'death',         list(R(16))),
    ('curve',  'curve',         list(R(1, 17))),             # 달리던 그대로 다리를 굴리며 앞모습을 지나 반대쪽으로 도는 커브
    ('launch', 'launch',        list(R(1, 13))),             # 와이어 출발: 앞 7장 웅크리기, 뒤 5장 튀어 오르기
    ('fall',   'fall',          list(R(1, 13))),             # 빠르게 떨어지는 중 (반복)
    ('land',   'land',          list(R(2, 11))),             # 세게 착지해 깊이 웅크렸다 일어나기
    ('hit_slash', 'leap_slash', list(R(1, 17))),             # 맞출 때: 앞으로 낮게 도약하며 칼 두 쌍을 앞으로 뻗었다가 뒤로 가로로 휘두른다 (2~9번 공중, 다리를 접어 좁게. 6번이 휘두르는 장, 10번 착지)
    ('idle', 'idle', list(R(16))),                         # 제자리에서 숨 쉬는 모션
]
# 시작·끝 자세를 지정해 만든 동작은 캔버스가 달라서 다른 프레임과 맞도록 옮긴다 (첫 장과 원본 자세를 비교한 값)
ALIGN = {'run_slash': (-34, 0), 'wire_slash': (-36, -18), 'curve': (-4, -2), 'launch': (-6, -12), 'fall': (0, -8), 'land': (0, -12), 'leap_slash': (-26, -2)}
ONLY_BODY = {'launch'}       # 몸과 떨어진 먼지 덩어리를 지운다

# 동작마다 오른쪽 시트의 손 위치와 뇌창 각도를 잰 기준 장.
SPEAR_GRIPS = {
    'idle': ((0, 83, 95, 15), (5, 78, 101, 14), (10, 83, 96, 15), (15, 83, 96, 15)),
    'run': ((0, 59, 77, 12), (3, 60, 79, 8), (6, 59, 76, 14), (9, 60, 77, 10)),
    'wire': ((0, 82, 76, 3), (5, 82, 75, 7), (10, 82, 76, 2), (14, 82, 77, 5)),
    'air': ((0, 87, 84, 20), (5, 91, 77, 33), (8, 100, 79, 31),
            (10, 103, 80, 38), (15, 100, 85, 41)),
    'fall': ((0, 98, 81, 45), (4, 101, 83, 23), (8, 96, 82, 6), (11, 98, 91, -32)),
    'launch': ((0, 83, 96, 15), (4, 68, 94, 14), (8, 76, 69, 4), (11, 82, 78, 3)),
    'land': ((0, 105, 82, 42), (3, 108, 104, 63), (6, 111, 98, 70), (8, 100, 90, -4)),
    'curve': ((0, 60, 78, 7), (5, 61, 80, 10), (7, 78, 81, 28),
              (8, 91, 83, 29), (10, 113, 87, 10), (15, 114, 79, 12)),
}

# 눈: 형광 초록 → 청록. 밝기에 따라 어두운 청록 ~ 밝은 청록 사이로
EYE_DARK = (52, 98, 96)
EYE_LIGHT = (126, 184, 174)


def fix_eyes(im):
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if not a or g <= r + 50 or g <= b + 30:
                continue
            h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            if s < 0.5 or v < 0.45:          # 망토의 어두운 초록은 건드리지 않는다
                continue
            t = max(0.0, min(1.0, (v - 0.45) / 0.45))
            px[x, y] = tuple(int(EYE_DARK[i] + (EYE_LIGHT[i] - EYE_DARK[i]) * t) for i in range(3)) + (a,)
    return im


def only_body(im, keep_min=None):
    """몸만 남기거나, 크기 기준을 주면 떨어진 작은 조각만 지운다."""
    px = im.load()
    seen, best, kept = set(), [], []
    for y in range(im.height):
        for x in range(im.width):
            if (x, y) in seen or not px[x, y][3]:
                continue
            seen.add((x, y))
            todo, part = [(x, y)], []
            while todo:
                cx, cy = todo.pop()
                part.append((cx, cy))
                for nx in range(max(0, cx - 1), min(im.width, cx + 2)):
                    for ny in range(max(0, cy - 1), min(im.height, cy + 2)):
                        if (nx, ny) not in seen and px[nx, ny][3]:
                            seen.add((nx, ny))
                            todo.append((nx, ny))
            if len(part) > len(best):
                best = part
            if keep_min is not None and len(part) >= keep_min:
                kept.extend(part)
    out = Image.new('RGBA', im.size, (0, 0, 0, 0))
    for p in kept if keep_min is not None else best:
        out.putpixel(p, px[p])
    return out


def frame(folder, i):
    im = Image.open(os.path.join(SRC, folder, 'east', 'frame_%03d.png' % i)).convert('RGBA')
    if folder in ONLY_BODY:
        im = only_body(im)
    if folder in ALIGN:
        dx, dy = ALIGN[folder]
        cell = Image.new('RGBA', (CELL, CELL), (0, 0, 0, 0))
        cell.paste(im, (dx, dy))
        return cell
    return im


def main():
    n_max = max(len(f) for _, _, f in ROWS)
    sheet = Image.new('RGBA', (CELL * n_max, CELL * len(ROWS)), (0, 0, 0, 0))
    for r, (name, folder, frames) in enumerate(ROWS):
        for c, i in enumerate(frames):
            sheet.alpha_composite(fix_eyes(frame(folder, i)), (c * CELL, r * CELL))
    # 발바닥: 서 있는 자세(idle 0번)의 그림 맨 아래
    feet = frame('idle', 0).getbbox()[3]
    meta = dict(cell=[CELL, CELL], base=CELL - feet, height=feet - frame('idle', 0).getbbox()[1],
                rows=[[name, len(frames)] for name, _, frames in ROWS])
    sheet.save(os.path.join(OUT, 'hero.png'))
    with open(os.path.join(OUT, 'hero_meta.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    print('saved hero/hero.png', sheet.size, meta)


def grip_at(row, frame_index):
    marks = SPEAR_GRIPS[row]
    for (a, *first), (b, *last) in zip(marks, marks[1:]):
        if frame_index <= b:
            t = (frame_index - a) / (b - a)
            return tuple(round(v + (w - v) * t) for v, w in zip(first, last))
    return marks[-1][1:]


def remove_blades(pose, row):
    """은빛 칼날과 그 가장자리를 지우고 가죽 갑옷·흰 천의 색은 남긴다."""
    blade = Image.new('L', pose.size)
    blade_px = blade.load()
    pixels = pose.load()
    first_y = 76 if row == 'idle' else 22
    for y in range(first_y, pose.height):
        for x in range(pose.width):
            r, g, b, a = pixels[x, y]
            cool_metal = b >= 117 and b >= g + 2 and 5 <= b - r <= 85
            if a and cool_metal:
                blade_px[x, y] = 255
    edge = blade.filter(ImageFilter.MaxFilter(7)).load()
    for y in range(first_y - 2, pose.height):
        for x in range(pose.width):
            r, g, b, a = pixels[x, y]
            neutral = b >= r and b >= g
            blade_edge = neutral and (max(r, g, b) < 118 or min(r, g, b) >= 236)
            if blade_px[x, y] or (a and edge[x, y] and blade_edge):
                pixels[x, y] = (0, 0, 0, 0)


def make_spear():
    source = Image.open(os.path.join(SRC, 'thunder_spear.png')).convert('RGBA')
    spear = source.crop(source.getbbox())
    spear.save(os.path.join(ROOT, 'resource', 'thunder_spear.png'))
    with open(os.path.join(OUT, 'hero_meta.json'), encoding='utf-8') as f:
        meta = json.load(f)
    original = Image.open(os.path.join(OUT, 'hero.png')).convert('RGBA')
    size = meta['cell'][0]
    rows = [(i, name, n) for i, (name, n) in enumerate(meta['rows']) if name in SPEAR_GRIPS]
    sheet = Image.new('RGBA', (size * max(n for _, _, n in rows), size * len(rows)))
    spear = spear.resize((76, round(76 * spear.height / spear.width)), Image.Resampling.NEAREST)
    for row, (original_row, name, count) in enumerate(rows):
        for i in range(count):
            x, y = i * size, original_row * size
            pose = original.crop((x, y, x + size, y + size))
            remove_blades(pose, name)
            pose = only_body(pose, keep_min=12)
            hx, hy, angle = grip_at(name, i)
            facing_left = name == 'curve' and i >= 8
            weapon = ImageOps.mirror(spear) if facing_left else spear
            held = Image.new('RGBA', pose.size)
            grip = weapon.width * (0.76 if facing_left else 0.24)
            held.paste(weapon, (round(hx - grip), hy - weapon.height // 2))
            held = held.rotate(-angle if facing_left else angle, center=(hx, hy), resample=Image.Resampling.NEAREST)
            # 손가락 일부를 뇌창 위에 올려 허공에 떠 보이지 않게 한다.
            hand = pose.crop((hx - 4, hy - 3, hx + 4, hy + 3))
            pose.alpha_composite(held)
            pose.alpha_composite(hand, (hx - 4, hy - 3))
            sheet.alpha_composite(pose, (i * size, row * size))
    folder = os.path.join(ROOT, 'resource', 'hero_spear')
    os.makedirs(folder, exist_ok=True)
    sheet.save(os.path.join(folder, 'hero_spear.png'))
    meta['rows'] = [[name, n] for _, name, n in rows]
    with open(os.path.join(folder, 'hero_spear_meta.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, indent=1)
    print('saved hero_spear/hero_spear.png', sheet.size)


if __name__ == '__main__':
    if '--spear' not in sys.argv:
        main()
    make_spear()
