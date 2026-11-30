"""PixelLab 동료(리바이·미카사, 주인공과 같은 128px 설정) 시트 합치기.

PixelLab 에서 만든 동료의 오른쪽(east) 동작 프레임을 resource/<이름>_src/<동작>/east/ 에 받아 두고,
주인공 시트(resource/hero/hero_meta.json)와 같은 줄 이름·같은 장수로 맞춰 한 장으로 붙인다.
그래서 동료(ally.Mate)는 주인공 그리기 코드를 그대로 써서 그린다.
- 동작마다 쓸 프레임 구간을 골라, 주인공 줄의 장수에 맞게 고르게 뽑는다 (모자라면 같은 장을 되풀이).
- 주인공 시트에 없는 줄(jog: 느릴 때의 가벼운 달리기)은 고른 장수 그대로 넣는다.
- 달리기(run_hero)는 주인공 달리기 그림에서 뽑은 뼈대(관절 18개)를 동료 그림에 입혀 만든다
  (PixelLab estimate_skeleton → animate_with_skeleton_v3). 그래서 주인공과 같은 자세·보폭으로 달린다.
- 시작 자세를 지정해 만든 동작은 캔버스가 달라서, 기준 프레임과 그림 위치(왼쪽·발)가 맞도록 옮긴다 (match).
- 몸과 떨어진 칼바람 조각은 지운다 (only_body).
- 키: 128px 그림을 정확히 절반으로 그려야 또렷해서, 동료는 키를 맞추지 않고 늘 절반으로 그린다 (meta half).

실행: python tools/make_mates.py [levi|mikasa]
  →  resource/<이름>/<이름>.png, resource/<이름>/<이름>_meta.json
(필요: pillow)
"""
import json
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = range

# 인물별: cell 칸 크기(PixelLab 동작 캔버스), rows (줄 이름, 동작 폴더, 쓸 프레임),
# match {동작 폴더: (기준 폴더, 기준 프레임)}, only_body {동작 폴더}, stand 서 있는 기준 프레임 (발 높이·키를 잰다)
CHARS = {
    'levi': dict(cell=176, stand=('run', 0), rows=[
        ('run',        'run_hero',        list(R(0, 10))),   # 주인공 달리기 뼈대를 입힌 달리기 (주인공과 같은 자세·보폭)
        ('slash',      'run_slash',       list(R(1, 17))),   # 칼을 거꾸로 쥐고 벤다
        ('wire_slash', 'wire_slash_spin', list(R(1, 17))),   # 날다가 드릴처럼 한 바퀴 돌며 벤다
        ('wire',       'wire_fly',        list(R(6, 16))),   # 몸을 눕힌 뒤부터
        ('air',        'air_turn',        list(R(1, 13))),   # 공중제비 (리바이는 공중에서 몸을 돌린다)
        ('spinE',      'spin_slash',      list(R(1, 17))),   # 회전 베기 (회오리 베기 W)
        ('hit',        'hit2',            list(R(5, 13))),   # 맞아서 뒤로 튕겨 날아간다 (앞 5장은 서 있는 중)
        ('death',      'hit2',            list(R(5, 13))),   # 쓰러지는 동작은 아직 없다: 맞기로 채운다
        ('curve',      'run_hero',        list(R(0, 10))),   # 방향 바꾸기는 아직 없다: 달리기로 채운다
        ('launch',     'wire_launch',     list(R(1, 13))),
        ('fall',       'fall2',           list(R(1, 13))),
        ('land',       'land',            list(R(4, 13))),
        ('hit_slash',  'run_slash',       list(R(1, 17))),
        ('idle',       'east',            [0]),
    ], match={'run3': ('run', 12), 'wire_slash_spin': ('wire_fly', 10), 'wire_slash3': ('wire_fly', 10)},
        only_body=set()),
    'mikasa': dict(cell=172, stand=('run', 0), rows=[
        ('run',        'run_hero',        list(R(0, 10))),   # 주인공 달리기 뼈대를 입힌 달리기
        ('slash',      'run_slash3',      list(R(1, 17))),   # 달리던 그대로 두 칼로 가로 베기
        ('wire_slash', 'wire_slash',      list(R(1, 17))),   # 날다가 칼을 젖혔다 크게 휘두른다
        ('wire',       'wire_fly',        list(R(6, 16))),
        ('air',        'fall',            list(R(1, 13))),   # 공중 동작은 아직 없다: 떨어지기로 채운다
        ('spinE',      'wire_slash',      list(R(1, 17))),   # 미카사는 회오리 베기를 쓰지 않는다
        ('hit',        'hit2',            list(R(6, 13))),   # 맞아서 뒤로 튕겨 날아간다 (앞 6장은 서 있는 중)
        ('death',      'hit2',            list(R(6, 13))),
        ('curve',      'run_hero',        list(R(0, 10))),
        ('launch',     'wire_launch',     list(R(1, 13))),
        ('fall',       'fall',            list(R(1, 13))),
        ('land',       'land',            list(R(4, 13))),
        ('hit_slash',  'run_slash3',      list(R(1, 17))),
        ('idle',       'east',            [0]),
    ], match={'run3': ('run', 12), 'wire_slash': ('wire_fly', 13), 'run_slash3': ('run3', 1)},
        only_body=set()),
}
FALLBACK = {'run_slash3': 'run3'}   # 아직 받지 않은 동작은 잠시 이 동작으로 채운다


def only_body(im):
    """이어져 있는 덩어리 중 가장 큰 것(몸)만 남긴다 (make_hero.py 와 같은 방법)"""
    px = im.load()
    seen, best = set(), []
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
    out = Image.new('RGBA', im.size, (0, 0, 0, 0))
    for p in best:
        out.putpixel(p, px[p])
    return out


def build(name):
    c = CHARS[name]
    src = os.path.join(ROOT, 'resource', name + '_src')
    cell = c['cell']

    def folder_of(folder):
        if folder == 'east' or os.path.isdir(os.path.join(src, folder)):
            return folder
        print(f'  {folder} 없음: 잠시 {FALLBACK[folder]} 로 채운다')
        return FALLBACK[folder]

    def load(folder, i):
        path = os.path.join(src, 'east.png') if folder == 'east' else os.path.join(src, folder, 'east', 'frame_%03d.png' % i)
        with Image.open(path) as source:
            im = source.convert('RGBA')
        return only_body(im) if folder in c['only_body'] else im

    def offset(folder):
        """이 동작의 프레임을 칸 어디에 붙일지 (dx, dy)"""
        if folder == 'east':
            im = load(folder, 0)
            return (cell - im.width) // 2, stand[3] - im.getbbox()[3]
        if folder in c['match']:
            ref = load(*c['match'][folder]).getbbox()
            own = load(folder, 0).getbbox()
            return ref[0] - own[0], ref[3] - own[3]
        im = load(folder, 0)
        return (cell - im.width) // 2, cell - im.height

    def pick(frames, n):
        if n is None or len(frames) == n:
            return frames
        return [frames[min(len(frames) - 1, int(i * len(frames) / n))] for i in range(n)]

    stand = load(*c['stand']).getbbox()
    with open(os.path.join(ROOT, 'resource', 'hero', 'hero_meta.json')) as f:
        counts = dict(json.load(f)['rows'])
    rows = []
    for row, folder, frames in c['rows']:
        real = folder_of(folder)
        if real != folder:                          # 임시로 채우는 동작: 그 동작의 장 전부
            frames = list(range(len(os.listdir(os.path.join(src, real, 'east')))))
        rows.append((row, real, frames if row == 'idle' else pick(frames, counts.get(row))))
    n_max = max(len(f) for _, _, f in rows)
    sheet = Image.new('RGBA', (cell * n_max, cell * len(rows)), (0, 0, 0, 0))
    for r, (row, folder, frames) in enumerate(rows):
        dx, dy = offset(folder)
        for k, i in enumerate(frames):
            box = Image.new('RGBA', (cell, cell), (0, 0, 0, 0))
            im = load(folder, i)
            box.paste(im, (dx, dy), im)               # 칸 밖으로 나가는 부분은 잘린다
            sheet.alpha_composite(box, (k * cell, r * cell))
    meta = dict(cell=[cell, cell], base=cell - stand[3], height=stand[3] - stand[1], half=True,
                rows=[[row, len(frames)] for row, _, frames in rows])
    out = os.path.join(ROOT, 'resource', name)
    os.makedirs(out, exist_ok=True)
    sheet.save(os.path.join(out, name + '.png'))
    with open(os.path.join(out, name + '_meta.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    print(f'saved {name}/{name}.png', sheet.size, meta['base'], meta['height'])


if __name__ == '__main__':
    for n in sys.argv[1:] or list(CHARS):
        build(n)
