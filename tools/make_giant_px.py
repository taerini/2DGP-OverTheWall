"""PixelLab 거인 시트 합치기 (왼쪽을 보는 거인 프레임을 줄마다 골라 한 장으로 붙인다).

PixelLab 에서 만든 거인 프레임을 resource/<거인>_src/<동작>/west/ 에 받아 두고,
아래 GIANTS 설정대로 줄마다 프레임을 골라 붙인다. 여성형의 내려치기는 PixelLab 전신 프레임을 사용한다.
- 칸 크기(cell)·발바닥 높이(foot)는 거인마다 정한다. 발바닥이 칸 아래 BASE(4) 위에 오도록 놓고, 칸 밖으로 나간 부분은 자른다.
- 목덜미 좌표: 걷기 첫 프레임의 머리를 본으로 잡고, 프레임마다 머리 위치를 찾아 그만큼 옮긴다.
  엎드린 death 뒤쪽 프레임은 머리가 누워서 따로 정한다.
- 맞았을 때 번쩍이는 하얀 판: 검은 외곽선만 두고 나머지를 흰색으로.

실행: python tools/make_giant_px.py [basic|thin ...]   (안 주면 전부)
  →  resource/giant_px.png · giant_px_flash.png · giant_px_meta.json  (기본 거인)
     resource/giant_thin.png · giant_thin_flash.png · giant_thin_meta.json  (기행종: 날뛰는 거인)
     resource/giant_female*.png · giant_female_meta.json  (여성형 거인)
     resource/giant_beast_px*.png · giant_beast_px_meta.json  (짐승 거인. giant_beast.png 는 make_sprites.py 의 예전 그림)
(필요: pillow, numpy)
"""
import json
import math
import os
import sys
from functools import cache

import numpy as np
from PIL import Image, ImageChops, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'resource')

CELL_DEFAULT = 128               # 칸 크기 (거인마다 cell 로 바꿀 수 있다: 큰 원본은 큰 칸)
BASE = 4
FOOT_DEFAULT = 106               # 프레임 안 발바닥 높이 (124 캔버스). 거인마다 foot 로 바꾼다

# 거인 종류별 설정
#   src: PixelLab 원본 폴더, out: 결과 이름(out.png, out_flash.png, out_meta.json)
#   height: 서 있을 때 키 (발바닥 106 - 머리 꼭대기)
#   head_box / nape_pt: 목덜미 본 = walk 0번 프레임의 머리 부분과 그 안의 목덜미 점 (프레임 픽셀 좌표)
#   rows: (시트 줄 이름, PixelLab 애니메이션 폴더, 쓸 프레임 번호)
#   lying: death 에서 엎드려 누운 프레임, lying_nape: 누운 프레임의 그림 왼쪽 위에서 목덜미까지
#   blend: death 에서 넘어지는 중간 프레임 → (앞 프레임, 뒤 프레임) 사이를 잇는다
COLOSSAL_WALK_STAGES = (0, 2, 4, 7, 9, 11, 13, 16, 18, 20)   # 걷기 그림을 만든 마르기 장 번호

GIANTS = {
    # 기본 거인 (새 그림체): 예전 기본 거인의 모습·피부색 그대로, 주인공 그림체로 크게(256) 다시 그린 그림.
    # PixelLab 그림 한 장을 움직인 프레임이라 0번은 원본 그대로 선 자세. 칸도 256 으로 크다
    'basic': dict(
        src='giant_px2_src', out='giant_px', height=218.0, cell=256, foot=237,
        head_box=(79, 19, 145, 56), nape_pt=(138, 51),
        rows=[
            ('walk',  'walk',   [1, 2, 3, 4, 5, 6, 7, 8]),
            ('grab',  'attack', [1, 2, 3, 4, 5, 6, 7, 8]),
            ('kneel', 'kneel',  [0, 3, 4, 8]),
            ('death', 'death2', [0, 1, 2, 3, 4, 5, 6, 7]),   # 무릎이 꺾여 주저앉았다가(0~2) 힘이 빠져 고꾸라져 죽음(3~7, 눈 감고 얼굴을 바닥에)
            ('guard', 'guard',  [3, 4]),
            ('run',   'run',    [1, 2, 3, 4, 5, 6, 7, 8]),
            ('reach', 'reach',  [1, 2, 3, 4, 5, 6, 7, 8]),   # 위층 주인공 밑에 붙어 섰을 때: 비스듬히 돌아서서(0~3) 고개를 들고 두 팔을 위로 뻗어 허우적(4~7)
        ],
        lying={5, 6, 7}, lying_nape=(48, 19), blend={}),
    # 기행종 (날뛰는 거인, 새 그림): 다른 거인보다 조금 마른 몸, 짧은 검은 머리.
    # 상체를 뒤로 젖히고 팔을 옆·뒤로 꺾은 채 미친 듯이 달린다 (crazy: 팔이 뒤에 있는 장만 골라 이은 달리기).
    # grab 은 웅크렸다(1~3) 앞으로 몸을 날려 덮치는(4~6) 돌진, 7 착지. death2 = 무릎 꿇기 6 + 고꾸라짐 0·2·3·4·5·7·8
    'thin': dict(
        src='giant_aber_src', out='giant_thin', height=219.0, cell=256, foot=238,
        head_box=(83, 18, 125, 58), nape_pt=(121, 57),
        rows=[
            ('walk',  'crazy',  [0, 1, 2, 3, 4, 5, 6, 7]),
            ('grab',  'lunge',  [1, 2, 3, 4, 5, 6, 7, 8]),
            ('kneel', 'kneel',  [3, 5, 6, 8]),
            ('death', 'death2', [0, 1, 2, 3, 4, 5, 6, 7]),
            ('guard', 'guard',  [3, 4]),
            ('run',   'crazy',  [0, 1, 2, 3, 4, 5, 6, 7]),
            ('reach', 'reach',  [1, 2, 3, 4, 6, 7, 8]),   # 위층 주인공 밑에 와서: 똑바로 선 채 뒤로 돌아서고(0~3) 두 팔을 위로 뻗어 허우적(4~6). 원본 0번은 달리기 그림을 차렷 자세로 고친 그림, 4~8번은 허리·엉덩이 사이 선과 Y자 그림자를 옅게 고친 그림 (5번은 가로선이 남아 뺐다)
        ],
        lying={6, 7}, lying_nape=(41, 9), blend={5: (4, 6)}),
    # 금발 거인 (3m 특수 거인): 키 크고 어깨 넓은 여성 거인, 5:5 가르마 금발 단발에 크게 웃는 얼굴. 주인공을 붙잡는다
    # death2 = 무릎 꿇기 0·1 + 고꾸라짐(collapse) 0·2·3·4·6·8
    'grin': dict(
        src='giant_grin_src', out='giant_grin', height=242.0, cell=256, foot=253,
        head_box=(104, 10, 150, 56), nape_pt=(141, 61),
        rows=[
            ('walk',  'walk',   [1, 2, 3, 4, 5, 6, 7, 8]),
            ('grab',  'attack', [1, 2, 3, 4, 5, 6, 7, 8]),
            ('kneel', 'kneel',  [0, 1, 4, 8]),
            ('death', 'death2', [0, 1, 2, 3, 4, 5, 6, 7]),
            ('guard', 'guard',  [3, 4]),
            ('run',   'run',    [1, 2, 3, 4, 5, 6, 7, 8]),
            # 붙잡기: 주인공이 있는 층에 따라 손을 뻗는 높이가 다르다. 0~3 손을 뻗어 쥐고, 4~7 쥔 주먹을 얼굴 앞으로 들어 올린다
            ('grab_low',  'grab_low',  [1, 2, 3, 4, 5, 6, 7, 8]),   # 발이 있는 층: 무릎·허리를 굽혀 바닥에서
            ('grab_mid',  'grab_mid',  [1, 2, 3, 4, 5, 6, 7, 8]),   # 그 위 층: 살짝 숙여 허리 높이에서
            ('grab_high', 'grab_high', [1, 2, 3, 4, 5, 6, 7, 8]),   # 얼굴 층: 얼굴 높이로 팔을 뻗어
            ('hold', 'hold', [0, 1, 2, 3, 4]),   # 주인공을 쥔 주먹을 가슴 앞에 든다 (거인과 주인공을 한 장에 함께 그렸다). 0 가만히, 1~4 스페이스바에 손이 양옆으로 흔들린다
        ],
        lying={5, 6, 7}, lying_nape=(54, 10), blend={4: (3, 5)}),
    # 왕눈이 거인 (보통 거인의 다른 모습): 작고 다부진 몸에 동그란 큰 눈. 새 기본 거인 그림을 그림체 참고로 그렸다.
    # death2 = 무릎 꿇기 0·2 + 고꾸라짐(collapse) 0·1·2·3·5·8
    'eyes': dict(
        src='giant_eyes_src', out='giant_eyes', height=216.0, cell=256, foot=237,
        head_box=(84, 20, 144, 58), nape_pt=(138, 62),
        rows=[
            ('walk',  'walk',   [1, 2, 3, 4, 5, 6, 7, 8]),
            ('grab',  'attack', [1, 2, 3, 4, 5, 6, 7, 8]),
            ('kneel', 'kneel',  [0, 2, 4, 8]),
            ('death', 'death2', [0, 1, 2, 3, 4, 5, 6, 7]),
            ('guard', 'guard',  [3, 4]),
            ('run',   'run',    [1, 2, 3, 4, 5, 6, 7, 8]),
            ('reach', 'reach',  [1, 2, 3, 4, 5, 6, 7, 8]),   # 위층 주인공 밑에 붙어 섰을 때: 비스듬히 돌아서서(0~3) 고개를 들고 두 팔을 위로 뻗어 허우적(4~7)
        ],
        lying={5, 6, 7}, lying_nape=(44, 17), blend={}),
    # 여성형 거인 (보스, 6m): 키 큰 8등신, 짧은 금발 단발, 빨간 근육 결 피부. 원작을 베끼지 않고 특징만 가져와 그렸다.
    # grab 은 돌려차기. 보스 공격 줄: kick 돌려차기, roar 포효, swing 주먹에 쥔 와이어로 병사를 빙빙 돌리며 걸음.
    # death2 = 무릎 꿇기 6 + 고꾸라짐(collapse) 0·2·3·4·5·7·8
    'female': dict(
        src='giant_female2_src', out='giant_female', height=252.0, cell=296, foot=254,   # 머리 위로 주먹이 올라갈 여유
        head_box=(101, 2, 143, 42), nape_pt=(133, 45),
        rows=[
            ('walk',  'walk',   [1, 2, 3, 4, 5, 6, 7, 8]),
            ('grab',  'kick',   [1, 2, 3, 4, 5, 6, 7, 8]),
            ('kneel', 'kneel',  [0, 3, 5, 8]),
            ('death', 'death2', [0, 1, 2, 3, 4, 5, 6, 7]),
            ('guard', 'guard',  [3, 4]),
            ('run',   'run',    [1, 2, 3, 4, 5, 6, 7, 8]),
            ('kick',  'kick',   [1, 2, 3, 4, 5, 6, 7, 8]),
            ('roar',  'roar',   [1, 2, 3, 4, 5, 6, 7, 8]),
            ('swing', 'swingwalk', [3, 4, 5, 6, 7, 8]),
            ('slam',  'slam',   list(range(12))),
            ('sit',   'sit',    [0, 1, 2, 3, 4, 5, 6, 7]),   # 붙잡혀 힘이 빠짐: 다리가 풀려 털썩 엉덩이를 바닥에 대고 무릎을 세워 앉아 허리를 숙이고 고개를 떨군다 (뼈대를 직접 짜서 만들었다)   # 팔꿈치를 굽혀(바벨 든 자세) 주먹을 가슴 앞에 쥔 채 걷는다. 와이어와 매달린 병사는 게임에서 주먹을 중심으로 세로 원을 그리며 그린다
        ],
        raw_rows={'slam': 284}, lying={5, 6, 7}, lying_nape=(46, 10), blend={4: (3, 5)}),
    # 짐승 거인 (돌 던지는 거인 보스): 털북숭이 유인원 몸, 긴 팔, 짧은 뿔
    # 거인화한 주인공 (거인화 스킬, 여성형 거인과 같은 키): 헝클어진 검은 머리, 뺨까지 드러난 이빨, 권투 자세.
    # Q 주먹(punch), W 발차기(kick), 변신 직후 포효(roar). 죽는 줄은 없다
    'hero_titan': dict(
        src='hero_titan_src', out='hero_titan', height=253.0, cell=264, foot=254,
        head_box=(100, 2, 146, 44), nape_pt=(140, 48),
        rows=[
            ('walk',  'walk',  [1, 2, 3, 4, 5, 6, 7, 8]),
            ('run',   'run',   [1, 2, 3, 4, 5, 6, 7, 8]),
            ('punch', 'punch', [1, 2, 3, 4, 5, 6, 7, 8]),
            ('kick',  'kick',  [1, 2, 3, 4, 5, 6, 7, 8]),
            ('roar',  'roar',  [1, 2, 3, 4, 5, 6, 7, 8]),
        ],
        lying=set(), lying_nape=(0, 0), blend={}),
    # 짐승 거인 (새 그림, 4판 보스): 작은 수염 난 사람 얼굴, 거대한 통몸, 아주 긴 팔. 칸 아래쪽에 70% 크기로 그려 팔을 들어도 안 잘린다.
    # grab = 투구, sweep = 팔 휘두르기, death = 고꾸라짐 (5번은 발이 칸 밖이라 뺐다)
    'beast2': dict(
        src='giant_beast4_src', out='giant_beast2', height=184.0, cell=256, foot=252,
        head_box=(110, 72, 142, 104), nape_pt=(138, 104),
        rows=[
            ('walk',  'walk',   [0, 1, 2, 3, 4, 5, 6, 7]),
            ('grab',  'throw4', [0, 1, 2, 3, 4, 5, 6, 7]),
            ('sweep', 'smash2', list(range(10))),   # 내려찍기: 팔을 머리 위로 치켜들었다가 몸을 숙이며 땅을 찍고 쓴다 (PixelLab 뼈대 동작, 온몸을 한 번에)
            ('kneel', 'kneel',  [0, 1, 2, 3, 4]),
            ('death', 'down',   [0, 1, 2, 3, 4, 6, 7]),
            ('guard', 'idle',   [0, 2]),
            ('run',   'walk',   [0, 1, 2, 3, 4, 5, 6, 7]),
        ],
        lying={5, 6}, lying_nape=(30, 10), blend={}, ground_all=True),
    # 초대형 거인 (새 그림, 4판 마지막 보스): 근육만 있는 몸, 아주 작은 머리.
# mwalk0~9 = 마르기 21장 중 아래 10장을 시작 자세로, 같은 뼈대 걸음을 PixelLab(animate_with_skeleton_v3)으로 입혔다.
#   단계가 바뀌어도 같은 번호의 장은 발 위치가 같아 걷는 도중에 자연스럽게 마른다. 6번째 장은 몸이 정면으로 돌아 뺐다.
#   PixelLab 이 오른쪽을 보고 걷게 그려서 좌우를 뒤집는다 (flip:)
    # walk = 증기를 뿜을수록 점점 마르는 21장 (게임이 남은 체력으로 장을 고른다), kneel·death = 무릎 꿇고 고꾸라짐
    'colossal2': dict(
        src='giant_colossal_src', out='giant_colossal2', height=249.0, cell=256, foot=254,
        head_box=(108, 4, 136, 32), nape_pt=(132, 38),
        rows=[
            ('walk',  'thinning3', list(range(21))),
            ('grab',  'thinning3', [0, 0]),
            ('kneel', 'collapse4', [0, 2, 4, 6]),
            ('death', 'collapse4', [4, 5, 6, 7, 8, 9, 10, 11, 12]),
            ('guard', 'thinning3', [0, 0]),
            ('run',   'thinning3', [0, 0]),
        ] + [(f'mwalk{k}', f'flip:walk_thin/s{stage:02d}', [0, 1, 2, 3, 4])   # 걸으며 마르기: 10단계 × 걸음 5장
             for k, stage in enumerate(COLOSSAL_WALK_STAGES)],
        lying={5, 6, 7, 8}, lying_nape=(40, 10), blend={}, ground_all=True),
    'beast': dict(
        src='giant_beast_src', out='giant_beast_px', height=86.0,
        head_box=(40, 19, 74, 47), nape_pt=(68, 40),
        rows=[
            ('walk',  'walk',    [0, 1, 2, 3, 4, 5, 6, 7]),
            ('grab',  'attack2', [0, 1, 2, 3, 4, 5, 6, 7]),
            ('kneel', 'kneel',   [0, 2, 3, 4]),
            ('death', 'death',   [0, 1, 2, 3, 4, 5, 6, 7]),
            ('guard', 'guard',   [1, 2]),
            ('run',   'run',     [0, 1, 2, 3, 4, 5, 6, 7]),
        ],
        lying={7}, lying_nape=(-13, -12), lying_from='right', blend={6: (5, 7)}),
    # 수박 거인 (1구간 보스): 귀여운 수박 머리에 덩굴 몸. 프레임 캔버스가 120 이라 모든 프레임을 발 기준선에 붙인다.
    # 약점(목덜미)은 수박과 덩굴 줄기가 이어지는 목. inhale(숨 들이켜기) · spit(씨 뱉기) 줄은 수박 거인만 쓴다
    'melon': dict(
        src='giant_melon_src', out='giant_melon', height=82.0, ground_all=True,
        head_box=(36, 26, 86, 72), nape_pt=(63, 75),
        rows=[
            ('walk',   'walk',   [0, 1, 2, 3, 4, 5, 6, 7]),
            ('grab',   'spit',   [2, 3, 4, 5]),              # 가까이 붙으면 머리로 들이받기 (뱉는 동작으로)
            ('kneel',  'kneel',  [0, 1, 2, 3]),
            ('death',  'death',  [0, 1, 2, 3, 4, 5, 6, 7]),  # 앞으로 넘어져 수박이 옆으로 구른다
            ('guard',  'walk',   [0, 0]),
            ('run',    'walk',   [0, 1, 2, 3, 4, 5, 6, 7]),
            ('inhale', 'inhale', [0, 1, 2, 3, 4, 5]),
            ('spit',   'spit',   [2, 3, 4, 5]),              # 0·1번 장은 얼굴 쪽이 일자로 납작하게 그려져서 뺀다
            ('jump',   'jump',   [0, 1, 2, 3, 4, 5, 6, 7]),  # 무릎 굽히기 → 뛰어오름 → 공중에서 다리 접기 → 내려옴
            ('crouch', 'fold:walk:0', [6, 12, 18, 22]),     # 몸을 숙임: 덩굴 다리만 접고 수박은 그대로 내린다 (숫자 = 내려간 높이)
        ],
        raw_rows={'jump': 102},                          # 점프 줄은 땅에 붙이지 않고 그림 속 높이 그대로 (102 = 서 있을 때 발바닥)
        lying={5, 6, 7}, lying_nape=(26, 32), blend={4: (3, 5)},
        clear_puff={'grab', 'spit'}),    # 입 앞으로 나오는 밝은 바람 덩어리만 지운다 (씨는 게임에서 따로 날린다)
}
GROUND_ROWS = {'death'}          # 바닥에 붙여 놓을 줄 (떠 있는 프레임을 내려서 무너지듯 쓰러지게)


def frame(src, folder, i):
    if folder.startswith('flip:'):
        return frame(src, folder[5:], i).transpose(Image.FLIP_LEFT_RIGHT)
    if folder == 'slam':
        return female_slam(src, i)
    if folder == 'sweep':
        return beast_sweep(src, i)
    if folder.startswith('fold:'):
        _, base, n = folder.split(':')
        return fold_legs(frame(src, base, int(n)), i)
    path = os.path.join(OUT, src, folder, 'west', 'frame_%03d.png' % i)
    if not os.path.exists(path):                 # 뼈대 애니메이션으로 받은 동작은 west 폴더 없이 바로 프레임
        path = os.path.join(OUT, src, folder, 'frame_%03d.png' % i)
    return Image.open(path).convert('RGBA')


# 왼팔을 오른쪽 위에서 접었다가 왼쪽 아래로 쓸어낸다. 팔꿈치, 손, 상체 기울기 순서다.
BEAST_SWEEP_POSES = (
    ((154, 155), (152, 213), 0),
    ((172, 128), (184, 93), 7),
    ((181, 109), (197, 72), 10),
    ((173, 99), (181, 61), 8),
    ((150, 97), (124, 80), 2),
    ((125, 120), (88, 105), -7),
    ((115, 112), (66, 157), -13),
    ((111, 140), (90, 192), -9),
    ((142, 162), (125, 210), -3),
    ((154, 155), (152, 213), 0),
)


def swing_limb(art, source_start, source_end, start, end, canvas):
    """텍스처의 뼈 축을 원근 길이에 맞추고, 팔 두께는 살려서 배치한다."""
    sx, sy = source_end[0] - source_start[0], source_end[1] - source_start[1]
    dx, dy = end[0] - start[0], end[1] - start[1]
    source_length, length = math.hypot(sx, sy), math.hypot(dx, dy)
    factor = source_length / length
    sx, sy = sx / source_length, sy / source_length
    dx, dy = dx / length, dy / length
    a, b = sx * factor * dx + sy * dy, sx * factor * dy - sy * dx
    d, e = sy * factor * dx - sx * dy, sy * factor * dy + sx * dx
    c = source_start[0] - a * start[0] - b * start[1]
    f = source_start[1] - d * start[0] - e * start[1]
    return art.transform(canvas, Image.Transform.AFFINE, (a, b, c, d, e, f),
                         resample=Image.Resampling.NEAREST)


def beast_sweep(src, i):
    body = frame(src, 'idle', 0)
    if i in (0, len(BEAST_SWEEP_POSES) - 1):
        return body
    # 대기 자세에서 앞팔을 지우고, 원본의 위팔과 아래팔을 팔꿈치에서 겹친다.
    shoulder = (148, 112)
    mask = Image.new('L', body.size, 255)
    ImageDraw.Draw(mask).polygon(
        [(153, 119), (148, 126), (151, 142), (148, 180), (147, 227),
         (180, 227), (180, 115), (162, 115)], fill=0)
    body.putalpha(ImageChops.multiply(body.getchannel('A'), mask))
    source = frame(src, 'throw4', 3)
    elbow, hand, lean = BEAST_SWEEP_POSES[i]
    upper = swing_limb(source.crop((61, 96, 118, 125)), (51, 12), (5, 13), shoulder, elbow, body.size)
    forearm = swing_limb(source.crop((9, 96, 74, 125)), (57, 13), (9, 17), elbow, hand, body.size)
    arm = Image.alpha_composite(upper, forearm)
    pose = Image.alpha_composite(arm, body) if i < 3 else Image.alpha_composite(body, arm)
    # 발 위치를 고정한 채 어깨를 뒤로 젖혔다가 앞으로 싣는다.
    shear = lean / (254 - shoulder[1])
    return pose.transform(pose.size, Image.Transform.AFFINE, (1, shear, -254 * shear, 0, 1, 0),
                          resample=Image.Resampling.NEAREST)


# PixelLab 전신 원본에서 잰 프레임별 주먹 중심. 원본 256px 칸의 좌표다.
SLAM_FISTS = (
    (122, 142), (88, 81), (156, 60), (140, 21), (109, 15), (68, 23),
    (52, 45), (51, 87), (62, 122), (69, 128), (77, 119), (129, 142),
)
SLAM_CROP = (23, 5, 233, 242)
SLAM_SIZE = (256, 289)


@cache
def slam_sheet(src):
    with Image.open(os.path.join(OUT, src, 'slam', 'pixellab.png')) as im:
        return im.convert('RGBA')


def female_slam(src, i):
    """기본 스프라이트의 크기로 되돌리고 머리 위 공간을 남긴다."""
    left, top, right, bottom = SLAM_CROP
    x = i * 256
    return slam_sheet(src).crop((x + left, top, x + right, bottom)).resize(SLAM_SIZE, Image.NEAREST)


NECK_Y = 74      # 수박 거인: 서 있는 그림에서 수박과 덩굴 몸이 나뉘는 높이 (그림 px)


def fold_legs(im, drop):
    """수박 거인이 몸을 숙인 그림: 목 아래 덩굴 다리만 세로로 접고(줄이고), 수박은 모양 그대로 그만큼 내린다"""
    bb = im.getbbox()
    feet = bb[3]
    head = im.crop((0, 0, im.width, NECK_Y))
    legs = im.crop((0, NECK_Y, im.width, feet))
    h = max(2, legs.height - drop)
    legs = legs.resize((legs.width, h), Image.NEAREST)
    out = Image.new('RGBA', im.size, (0, 0, 0, 0))
    out.alpha_composite(legs, (0, feet - h))
    out.alpha_composite(head, (0, drop))
    return out


def find_head(arr, tmpl, near=None, r=90):
    """본 머리와 가장 비슷한 위치 (왼쪽 위 좌표). near 를 주면 그 둘레 r 안에서만 찾는다 (큰 그림에서 빠르게)"""
    th, tw = tmpl.shape[:2]
    ta = tmpl[..., 3:] / 255.0
    best, pos = None, (0, 0)
    ys = range(0, arr.shape[0] - th + 1)
    xs = range(0, arr.shape[1] - tw + 1)
    if near is not None:
        ys = range(max(0, near[1] - r), min(arr.shape[0] - th, near[1] + r) + 1)
        xs = range(max(0, near[0] - r), min(arr.shape[1] - tw, near[0] + r) + 1)
    for y in ys:
        for x in xs:
            win = arr[y:y + th, x:x + tw]
            d = (np.abs(win[..., :3] - tmpl[..., :3]) * ta).sum() + np.abs(win[..., 3] - tmpl[..., 3]).sum()
            if best is None or d < best:
                best, pos = d, (x, y)
    return pos


def shrink_region(im, box, anchor, f):
    """box 안 그림을 anchor(아래 가운데 손목 자리)를 기준으로 f 배로 줄여 그 자리에 다시 붙인다"""
    a = np.asarray(im).copy()
    x0, y0, x1, y1 = box
    part = Image.fromarray(a[y0:y1, x0:x1].copy(), 'RGBA')
    a[y0:y1, x0:x1] = 0
    out = Image.fromarray(a, 'RGBA')
    w, h = max(1, round(part.width * f)), max(1, round(part.height * f))
    small = part.resize((w, h), Image.NEAREST)
    ax, ay = anchor
    out.alpha_composite(small, (round(ax - (ax - x0) * f), round(ay - (ay - y0) * f)))
    return out


def build(g):
    src, rows = g['src'], g['rows']
    CELL = g.get('cell', CELL_DEFAULT)                 # 칸 크기 (그림 단위 = 픽셀). 256 원본은 256+ 칸
    FOOT = g.get('foot', FOOT_DEFAULT)                 # 프레임 안 발바닥 높이
    OY = CELL - BASE - FOOT
    x0, y0, x1, y1 = g['head_box']
    tmpl = np.asarray(frame(src, rows[0][1], rows[0][2][0]), dtype=float)[y0:y1, x0:x1]
    cols = max(len(p) for _, _, p in rows)
    sheet = Image.new('RGBA', (cols * CELL, len(rows) * CELL), (0, 0, 0, 0))
    meta = {'cell': CELL, 'cell_px': CELL, 'base': BASE, 'height': g['height'],
            'rows': [[name, len(p)] for name, _, p in rows], 'nape': {}}
    for r, (name, folder, picks) in enumerate(rows):
        napes = []
        for c, i in enumerate(picks):
            im = frame(src, folder, i)
            if name in g.get('shrink', {}):          # 그 줄의 일부(쥔 주먹 속 주인공)만 줄인다
                im = shrink_region(im, *g['shrink'][name])
            if name in g.get('clear_puff', ()):
                a = np.asarray(im).copy()
                rgb = a[..., :3].astype(int)
                puff = (rgb.min(axis=2) > 185) & (np.ptp(rgb, axis=2) < 60)   # 밝고 채도 낮은 크림색
                a[puff] = 0
                im = Image.fromarray(a, 'RGBA')
            bb = im.getbbox()
            ox = (CELL - im.width) // 2              # 캔버스 크기가 달라도(124 / 120 / 88) 칸 가운데에
            if name in g.get('raw_rows', {}):
                oy = CELL - BASE - g['raw_rows'][name]
            elif g.get('ground_all'):
                oy = CELL - BASE - bb[3]               # 모든 프레임의 그림 맨 아래를 발 기준선에
            else:
                oy = OY + (FOOT - bb[3] if name in GROUND_ROWS else 0)
            # 자기 칸 밖으로 나간 부분은 잘라낸다 (아래·위 줄 칸에 걸치면 그 줄을 그릴 때 조각이 딸려 나온다)
            cellim = Image.new('RGBA', (CELL, CELL), (0, 0, 0, 0))
            cellim.paste(im, (ox, oy), im)          # 빈 칸에 붙이므로 그대로 옮겨진다. 칸 밖은 잘린다
            sheet.alpha_composite(cellim, (c * CELL, r * CELL))
            if name == 'slam':
                fx, fy = SLAM_FISTS[i]
                left, top, right, bottom = SLAM_CROP
                fx = (fx - left) * im.width / (right - left)
                fy = (fy - top) * im.height / (bottom - top)
                meta.setdefault('slam_fist', []).append(
                    [round(fx + ox - CELL / 2, 2), round(CELL - BASE - fy - oy, 2)])
            if name == 'death' and i in g['lying'] and g.get('lying_from') == 'right':
                # 머리가 오른쪽에 누운 그림: 그림 오른쪽 아래에서 잰다
                nx, ny = bb[2] + g['lying_nape'][0], bb[3] + g['lying_nape'][1]
            elif name == 'death' and i in g['lying']:
                nx, ny = bb[0] + g['lying_nape'][0], bb[1] + g['lying_nape'][1]
            else:
                hx, hy = find_head(np.asarray(im, dtype=float), tmpl, (x0, y0) if CELL > 200 else None)
                nx, ny = g['nape_pt'][0] + hx - x0, g['nape_pt'][1] + hy - y0
            # 칸 가운데에서 x, 발 기준선에서 위로 y (그림 단위)
            napes.append([float(nx + ox - CELL / 2), float(CELL - BASE - (ny + oy))])
        meta['nape'][name] = napes
    d = meta['nape'].get('death', [])
    for k, (a, b) in g['blend'].items():
        t = (k - a) / (b - a)
        d[k] = [round(d[a][j] + (d[b][j] - d[a][j]) * t, 1) for j in range(2)]
    out = g['out']
    sheet.save(os.path.join(OUT, out + '.png'))
    a = np.asarray(sheet).copy()
    ink = a[..., :3].astype(int).sum(2) < 40
    a[~ink, :3] = 255
    Image.fromarray(a, 'RGBA').save(os.path.join(OUT, out + '_flash.png'))
    with open(os.path.join(OUT, out + '_meta.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    print(out, sheet.size)
    for name, v in meta['nape'].items():
        print(' ', name, v)


# 거인 시트가 아닌 그림 띠: (원본 폴더, 결과 이름, 쓸 프레임). 칸 크기는 원본 그림 크기 그대로
STRIPS = {
    'hero_bite': ('hero_titan_src/bite/east', 'hero_bite', [1, 2, 3, 4, 5, 6, 7, 8]),   # 거인화: 주인공이 손을 깨문다
}


def build_strip(name):
    folder, out, picks = STRIPS[name]
    ims = [Image.open(os.path.join(OUT, folder, 'frame_%03d.png' % i)).convert('RGBA') for i in picks]
    w, h = ims[0].size
    sheet = Image.new('RGBA', (w * len(ims), h), (0, 0, 0, 0))
    for c, im in enumerate(ims):
        sheet.alpha_composite(im, (c * w, 0))
    sheet.save(os.path.join(OUT, out + '.png'))
    a = np.asarray(sheet).copy()                  # 번개 맞은 듯 번쩍이는 하얀 실루엣판
    a[..., :3] = 255
    Image.fromarray(a, 'RGBA').save(os.path.join(OUT, out + '_white.png'))
    print(out, sheet.size)


def main():
    names = sys.argv[1:] or list(GIANTS) + list(STRIPS)
    for n in names:
        if n in STRIPS:
            build_strip(n)
        else:
            build(GIANTS[n])


if __name__ == '__main__':
    main()
