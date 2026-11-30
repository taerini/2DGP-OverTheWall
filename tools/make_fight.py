"""격투(2판 이후) 거인 시트 합치기: 에렌 거인, 여성형 거인.

원래 거인 동작(resource/hero_titan_src, resource/giant_female2_src 의 <동작>/west)과
격투용으로 새로 만든 동작(resource/fight_src/<인물>_<동작>: PixelLab 뼈대 애니메이션 —
원래 그림에서 뽑은 뼈대를 움직여 그렸다)을 한 장으로 붙인다. 칸은 256, 모두 왼쪽(west)을 본다.
줄마다 첫 장의 발(그림 맨 아래)을 FOOT 높이에 맞춘다 (뼈대 애니메이션은 발 위치가 조금씩 다르다).

실행: python tools/make_fight.py
  →  resource/fight/titan.png, titan_meta.json, female.png, female_meta.json
(필요: pillow)
"""
import json
import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, 'resource')
OUT = os.path.join(RES, 'fight')
CELL = 256
FOOT = 254               # 칸 위에서 발바닥까지
R = range

# (줄 이름, 프레임 폴더 (resource 기준), 쓸 프레임 번호)
FIGHTERS = {
    'titan': [
        ('idle',  'fight_src/titan_idle',       list(R(0, 8))),   # 권투 자세로 가볍게 들썩인다
        ('walk',  'hero_titan_src/walk/west',   list(R(1, 9))),
        ('punch', 'hero_titan_src/punch/west',  list(R(1, 9))),
        ('kick',  'hero_titan_src/kick/west',   list(R(1, 9))),
        ('guard', 'fight_src/titan_guard',      list(R(1, 7))),   # 두 팔로 얼굴을 막는다 (마지막 장은 정면이라 뺀다)
        ('hit',   'fight_src/titan_hit',        list(R(0, 7))),
        ('grab',  'fight_src/titan_grab',       list(R(0, 8))),   # 달려들어 붙잡아 내던진다
        ('down',  'fight_src/titan_down',       list(R(0, 8))),   # 쓰러졌다 일어난다 (2~4번 누운 자세)
        ('tired', 'fight_src/titan_tired',      list(R(0, 8))),   # 지침: 어깨를 늘어뜨리고 숨을 몰아쉰다
        ('roar',  'hero_titan_src/roar/west',   list(R(1, 9))),
    ],
    'female': [
        ('idle',   'fight_src/female_idle',        list(R(0, 8))),
        ('walk',   'giant_female2_src/walk/west',  list(R(1, 9))),
        ('run',    'giant_female2_src/run/west',   list(R(1, 9))),
        ('jab',    'fight_src/female_jab2',        list(R(0, 6))),
        ('kick',   'giant_female2_src/kick/west',  list(R(1, 9))),   # 돌려차기
        ('harden', 'fight_src/female_harden',      list(R(1, 7))),   # 두 팔을 교차해 굳혀 막는다
        ('hit',    'fight_src/female_hit',         list(R(0, 6))),
        ('down',   'fight_src/female_down2',       list(R(0, 8))),
        ('climb',  'fight_src/female_climb4',      list(R(0, 8))),   # 옆모습으로 벽에 붙어 고개를 들어 위를 보며 팔과 무릎을 번갈아 올린다 (뼈대를 직접 짜서 만들었다)
        ('roar',   'giant_female2_src/roar/west',  list(R(1, 9))),
    ],
}
FALLBACK = {   # 아직 받지 않은 동작
}


def frame(folder, i):
    return Image.open(os.path.join(RES, folder, 'frame_%03d.png' % i)).convert('RGBA')


def build(name):
    rows = []
    for row, folder, frames in FIGHTERS[name]:
        if not os.path.isdir(os.path.join(RES, folder)):
            print(f'  {folder} 없음: 잠시 {FALLBACK[folder][0]} 로 채운다')
            folder, frames = FALLBACK[folder]
        rows.append((row, folder, frames))
    n_max = max(len(f) for _, _, f in rows)
    sheet = Image.new('RGBA', (CELL * n_max, CELL * len(rows)), (0, 0, 0, 0))
    for r, (row, folder, frames) in enumerate(rows):
        dy = FOOT - frame(folder, frames[0]).getbbox()[3]          # 줄 첫 장의 발을 FOOT 에 맞춘다
        for c, i in enumerate(frames):
            im = frame(folder, i)
            box = Image.new('RGBA', (CELL, CELL), (0, 0, 0, 0))
            box.paste(im, (0, dy), im)
            sheet.alpha_composite(box, (c * CELL, r * CELL))
    idle = frame(rows[0][1], rows[0][2][0]).getbbox()
    meta = dict(cell=CELL, foot=FOOT, height=idle[3] - idle[1], rows=[[row, len(f)] for row, _, f in rows])
    os.makedirs(OUT, exist_ok=True)
    sheet.save(os.path.join(OUT, name + '.png'))
    with open(os.path.join(OUT, name + '_meta.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    print(f'saved fight/{name}.png', sheet.size, meta['height'])


if __name__ == '__main__':
    for n in FIGHTERS:
        build(n)
