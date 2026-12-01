import json
import math
import random
from bisect import bisect_right

import camera
import effect
import game_world
import map_data
import play_mode
import render
import ripple
import sound
from config import *
from projectile import Rock, Seed, rock_target, rock_landing_lane

with open('resource/giant_meta.json') as f:         # 갑옷 거인 시트(giant_armor.png)는 예전 320px 칸 형식 그대로
    ARMOR_META = json.load(f)
ARMOR_ROWS = [r for r, _ in ARMOR_META['rows']]
ARMOR_FRAMES = dict(ARMOR_META['rows'])


class Sheet:
    """거인 픽셀 시트 하나 (tools/make_giant_px.py 가 만든 png + meta)"""
    def __init__(self, name):
        with open(f'resource/{name}_meta.json') as f:
            self.meta = json.load(f)
        self.name = name
        self.cell = self.meta['cell']            # 셀 크기 (그림 단위)
        self.cell_px = self.meta['cell_px']      # 시트에서 실제 픽셀 크기
        self.h = self.meta['height']             # 그림 단위 키
        self.rows = [r for r, _ in self.meta['rows']]
        self.frames = dict(self.meta['rows'])
        self.nape = self.meta['nape']
        self.walk_nape = sum(dy for _, dy in self.nape['walk']) / len(self.nape['walk']) / self.h
        self.run_nape = sum(dy for _, dy in self.nape['run']) / len(self.nape['run']) / self.h
        self.kneel_nape = self.nape['kneel'][-1][1] / self.h


SHEETS = {'basic': Sheet('giant_px'), 'thin': Sheet('giant_thin'),
          'female': Sheet('giant_female'), 'beast': Sheet('giant_beast_px'),
          'melon': Sheet('giant_melon'), 'eyes': Sheet('giant_eyes'),
          'grin': Sheet('giant_grin'),
          'beast2': Sheet('giant_beast2'), 'colossal2': Sheet('giant_colossal2')}
# 날뛰는 거인은 마른 거인, 영리한 거인(보스)은 여성형 거인, 돌 던지는 거인(보스)은 짐승 거인 그림. 나머지는 기본 거인
KIND_SHEET = {'erratic': 'thin', 'smart': 'female', 'thrower': 'beast2', 'colossal': 'colossal2', 'melon': 'melon', 'grin': 'grin'}
GUARD_AGGRO = 1100.0      # 호위 거인이 주인공을 알아차리는 거리
GUARD_LEASH = 2500.0      # 호위 거인이 지키는 자리에서 쫓아 나가는 최대 거리
GUARD_STAND = 40.0        # 지키는 자리에 이만큼 가까우면 서 있는다
CUT_ROCK_COUNT = 20       # 짐승 등장 연출에만 날리는 바위 수
ROCK_SPREAD = 850.0       # 그 바위들이 떨어지는 범위: 노린 자리 좌우로 이만큼
THROW_TIME, THROW_RELEASE = 1.6, 0.4   # 짐승: 투수처럼 던지는 시간, 남은 시간이 이만큼일 때 돌이 손을 떠난다
# 보통 거인은 이 그림들 중 하나를 무작위로 쓴다 (모습만 다르고 능력은 같다)
NORMAL_LOOKS = ('basic', 'eyes')
STAND_FRAME = {'giant_px': 4, 'giant_eyes': 7, 'giant_thin': 6}   # 서 있는 그림이 없어서: 걷기 줄에서 두 발을 모으고 가장 똑바로 선 장
LOOK_KINDS = ('normal', 'climber', 'swarm')     # 기본 거인 그림을 쓰는 종류 (갑옷 거인은 갑옷 그림이라 뺀다)


def giant_height(k, sh=SHEETS['basic']):
    """크기 k 거인의 키. 서 있을 때 목덜미가 (서 있는 층 + k - 1)층 한가운데쯤 오게 맞춘다."""
    nape = GIANT_NAPE_H.get(k, (k - 1) * LANE_GAP + 70 - (k - 1) * 6.25)
    return nape / sh.walk_nape


def max_lane(k):
    """거인이 설 수 있는 가장 높은 층 (0부터). 머리가 화면 위로 나가지 않게: 2m → 4, 3m → 3, 5m 이상 → 1층 이하"""
    return max(0, FLOORS - k)


# 종류별 능력치. size 는 키(m): 기본·왕눈이 2m, 기행종 3m, 금발 5m, 여성형 6m
KINDS = {
    'normal':   dict(size=(2,), speed=(55, 80), hp=1.0),
    'erratic':  dict(size=(3,), speed=(115, 140), hp=1.10, top=2),  # 기행종: 빠르게 달리고, 3층까지 올라간다
    'climber':  dict(size=(2,), speed=(50, 70), hp=1.0),
    'swarm':    dict(size=(2,), speed=(85, 110), hp=0.8),
    'armed':    dict(size=(2,), speed=(48, 66), hp=1.3),
    'grin':     dict(size=(5,), speed=(89, 89), hp=1.0, mid='금발 거인'),   # 중견 5m: 들판 후반에 한 번. 주인공을 붙잡는다
    'smart':    dict(size=(6,), speed=(172, 172), hp=1.0, boss='여성형 거인'),   # 6m 보스. 빠르게 쫓아오고 목덜미를 가린다
    'thrower':  dict(size=(4,), speed=(26, 26), hp=3.0, boss='짐승 거인'),
    'colossal': dict(size=(5,), speed=(20, 20), hp=3.0, boss='초대형 거인'),
    'melon':    dict(size=(4,), speed=(30, 30), hp=3.2, boss='수박 거인'),   # 키 4층, 수박씨를 뱉는다
}
KNEEL_TIME = 2.6
WAKE_DIST = 1300.0       # 미리 서 있는 거인은 주인공이 이만큼 가까워지면 움직이기 시작한다
RUN_MULT = 2.6           # 달릴 때 걷는 속도의 몇 배
RUN_FAR = 1400.0         # 주인공과 이만큼 멀면 늘 달린다 (먼 요새에서 벽까지 금방 온다)
NO_RUN = ('thrower', 'colossal', 'melon')    # 느릿느릿 걷는 보스
CHASE_R = 450.0          # 보스가 아닌 거인은 주인공이 이 반경(+몸 크기) 안에 오면 뛰어와서 공격한다
REACH_R = 90.0           # 주인공이 위층에 있고 가로로 이만큼(+키의 20%) 안이면 멈춰 서서 팔을 뻗는다
REACH_KEEP = 70.0        # 한번 뻗기 시작하면 이만큼 더 멀어져도 계속 뻗는다 (조금 움직일 때마다 다시 걷지 않게)
REACH_TURN_FRAME = 0.05  # 돌아서는 그림 한 장 시간 (초). 빨리 돈다
REACH_FRAME = 0.14       # 팔을 뻗어 허우적거리는 그림 한 장 시간 (초)
REACH_TURN = 4           # 그중 처음 몇 장은 돌아서는 그림 (한 번만), 나머지는 허우적거림 반복
# 마른 거인(날뛰는 거인)의 돌진: 쫓아가다 멈춰 서서 앞쪽에 빨간 범위를 띄우고 → 앞으로 확 덮친다
LUNGE_CHASE_R = 340.0    # 빨라서 쫓기 시작하는 반경은 조금 좁게
LUNGE_START = 170.0      # 주인공과 이 거리(+키의 20%) 안이면 멈춰 서서 돌진 준비
LUNGE_WARN = 0.55 + GIANT_ATTACK_WARNING_EXTRA  # 웅크리고 빨간 범위를 보여 주는 시간
LUNGE_TIME = 0.22        # 덮치는 시간
LUNGE_DIST = 230.0       # 덮치며 나아가는 거리 (+키의 40%)
LUNGE_END = 0.35         # 덮친 뒤 웅크린 채 멈춰 있는 시간
LUNGE_CD = 1.6           # 다음 돌진까지
LUNGE_WARN_FRAMES = (0, 1, 2)   # grab 줄: 멈춰 서서 웅크림 (기행종)
LUNGE_FRAMES = (3, 4, 5)        # grab 줄: 앞으로 몸을 날려 팔을 뻗고 덮침
LUNGE_END_FRAME = 7
DEATH_FRAME = 0.11       # 쓰러지는 모션 한 장 시간 (8장: 무릎 꿇고 → 앞으로 엎어짐)
DEAD_FADE = (2.8, 3.6)   # 바닥에 누운 채 이 시간부터 흐려져서 사라진다
GRAB_TIME = 0.7          # 예고 뒤 손을 뻗기 시작해서 거두기까지
GRAB_CD = 1.2            # 잡기를 거둔 뒤 다음 잡기까지
SWAT_WARN = 0.45 + GIANT_ATTACK_WARNING_EXTRA   # 목 뒤로 손을 올리고 후려치기까지
COUNTER_WARN = 0.35 + GIANT_ATTACK_WARNING_EXTRA  # 베인 뒤 목덜미 반격 준비 시간
COUNTER_RATE = 0.6       # 목덜미를 베였는데 버텼을 때 목 뒤를 후려치는 확률
SWAT_MEMORY = 4.0        # 베인 뒤 이 시간(초) 안에만 목 뒤를 후려친다 (베이지 않았으면 목 뒤로 손을 올리지 않는다)
SWAT_CD = (2.2, 3.4)     # 후려친 뒤 다음 후려치기까지
SWAT_SWING = 0.3         # 손을 올린 뒤 실제로 휘두르는 시간 (주인공이 떠나도 끝까지 휘두른다)
SWAT_FRAMES = (3, 4, 5, 6)   # 휘두를 때 쓰는 공격(grab) 줄 프레임: 큰 궤적
HIT_GRAB_CD = 0.6        # 맞으면 공격 쿨다운을 이만큼으로 줄여 반격한다 (한 번 베고 빠질 틈은 준다)
GRAB_CANCEL_CD = 0.8     # 손이 닿기 전에 베여 휘두르기가 끊긴 뒤 다시 휘두르기까지 (보스 제외)
GRAB_REACT = (0.4, 0.6)  # 주인공이 공격 거리에 들어온 뒤 알아차리고 휘두르기까지 (초). 망설이지 않으면 먼저 벤다
GUARD_REACT = 0.8        # 서 있다가 목을 베이면 이만큼 손으로 목을 가린다 (그동안 목덜미 피해 15%)
# 휘두르기 공격 범위: 앞쪽으로 키 × GRAB_FRONT + GRAB_PAD, 높이는 발밑부터 키의 GRAB_HIGH 까지
# (목덜미는 키의 약 69% 높이라 목 높이에서 베는 주인공은 맞지 않는다)
GRAB_FRONT = 0.6         # 실제로 맞는 앞쪽 거리 (예전 0.3의 2배)
GRAB_START = 0.5         # 이 거리 안에 들어오면 휘두르기 시작 (예전 0.25의 2배)
GRAB_PAD = 40            # 예전 20의 2배
GRAB_HIGH = 0.65         # 예전 15~55% 에서 0~65% 로
GRAB_FLOOR_TOP = 0.6     # 맨 위 공격 층에서 이 높이(층 간격 비율)까지 닿는다 (그 층에 선 주인공의 몸까지)
BLAST_WARN = 1.2         # 거대 거인 폭발 전에 위험 지역을 보여 주는 시간
BLAST_R = 240
# 여성형 거인(보스) 전용 공격: 포효, 와이어 돌리기, 위층 내려치기. 돌려차기는 휘두르기(grab) 줄을 쓴다
FEM_ATTACK_CD = (3.5, 5.0)  # 전용 공격 사이 간격 (초)
FEM_ATTACK_RANGE = 900.0    # 주인공이 이만큼 안에 있으면 전용 공격을 한다
FEM_GUARD_TIME = 1.4     # 여성형 거인: 목덜미를 베이면 이 시간 동안 목을 가린다
ROAR_TIME = 1.8          # 포효 전체 시간
FEM_ROAR_HP = 0.35       # 여성형 거인: 체력이 이 비율 아래로 떨어지면 위기 — 딱 한 번 포효한다
ROAR_AT = 0.55           # 포효를 시작하고 이만큼 뒤 소리가 터진다
ROAR_PUSH_R = 650.0      # 이 거리 안의 주인공은 밀려난다 (피해는 없음)
STEP_SHAKE_STRIDE = 0.22  # 여성형 거인: 이만큼(키 × 값) 걸을 때마다 발을 디뎌 화면이 울린다
ROAR_CALL_RUN = 12.0     # 포효를 들은 거인이 목표 지점까지 질주하는 최대 시간
RALLY_SPEED = 3.0        # 모일 때 달리는 빠르기: 평소 질주 속도의 배율
KICK_FRONT = 0.95        # 여성형 거인 돌려차기가 닿는 앞쪽 거리: 키 × 이 값 (보통 휘두르기 0.6)
KICK_HIGH = 0.8          # 돌려차기가 닿는 높이: 발밑부터 키의 이만큼
SWING_TIME = 4.5         # 와이어 돌리며 걷는 시간
SWING_SPEED = 70.0       # 그동안 걷는 속도
SWING_SPIN = 70.0        # 와이어 도는 빠르기 (라디안/초, 초당 11바퀴 남짓). 원처럼 보일 만큼 빠르다
SWING_DMG = 3            # 원에 맞으면 들어가는 피해 세기 (보통 공격 1~2). 범위가 좁은 대신 세다
SWING_WIND = ((1.16, 0.0, 1.1), (1.3, 2.1, 0.8), (1.22, 4.2, 1.0))   # 원 바깥을 도는 바람 선: (반지름 배율, 시작 각, 길이 라디안)
SWING_R = 40.0           # 원 반지름 (원본 그림 픽셀). 화면에서는 거인 크기만큼 커진다
SWING_TRAIL = 16         # 뒤따르는 잔상 줄 수 (한 바퀴 가까이 채워 원으로 보이게)
SWING_GAP = 0.36         # 잔상 줄 사이 각도 (라디안)
# swing 줄(와이어 쥐고 걷기) 프레임별 주먹 자리 (원본 256 그림 픽셀). 와이어 원의 가운데
FEM_FIST = [(68, 93), (75, 81), (79, 79), (77, 79), (75, 80), (73, 83)]
FEM_FOOT = 254
FEM_SOLDIER = [None, None]   # 와이어에 매달린 병사 그림 (주인공 그림의 맞은 장), 처음 그릴 때 불러온다
HOLD_GRAB_FRAME = 4      # 붙잡고 있는 동안 쓰는 휘두르기(grab) 줄 프레임: 팔을 앞으로 뻗은 자세
# 금발 거인의 붙잡기 줄: 주인공이 있는 층 (거인 발 기준 0, 1, 2층) 에 따라 고른다
GRAB_ROWS = ('grab_low', 'grab_mid', 'grab_high')
GRAB_CONTACT = 3         # 붙잡기 줄에서 손을 다 뻗어 쥐는 프레임. 4~7 은 쥔 주먹을 얼굴 앞으로 들어 올린다
HOLD_SQUIRM = 0.12       # 스페이스바 한 번에 손이 흔들린 그림을 보여 주는 시간 (초)
HOLD_LIFT = 0.35         # 쥔 주먹을 얼굴 앞으로 들어 올리는 시간 (초)
HOLD_FRONT = 0.45        # 붙잡는 거인의 손이 닿는 앞쪽 거리: 키 × 이 값 + GRAB_PAD
HOLD_WINDUP = 0.22       # 붙잡는 거인: 예고 뒤 손을 뻗기 시작해서 쥐기까지 (초)
HOLD_REACT = (0.15, 0.25)   # 붙잡는 거인: 주인공이 손 닿는 거리에 들어온 뒤 알아차리기까지 (초)
HOLD_HIGH = 0.95         # 붙잡는 거인은 발밑부터 키의 이만큼 (얼굴 높이) 까지 손이 닿는다
# 붙잡기 줄 프레임 3~7 의 주먹 자리 (원본 256 그림 픽셀). 주인공을 이 자리에 쥐고 있는다
GRIN_FIST = {
    'grab_low':  [(85, 232), (85, 230), (80, 196), (72, 130), (82, 55)],
    'grab_mid':  [(92, 122), (92, 122), (87, 107), (87, 75), (92, 56)],
    'grab_high': [(72, 32), (70, 37), (77, 40), (82, 40), (90, 42)],
}
# hold 줄 (주인공을 쥔 주먹을 가슴 앞에 든 그림. 거인과 주인공을 한 장에 함께 그렸다) 프레임별 주먹 가운데
GRIN_HOLD_FIST = [(90, 76), (91, 74), (92, 72), (92, 70), (92, 73)]
GRIN_FOOT = 253          # 원본 그림에서 발바닥 높이 (make_giant_px.py 의 foot)
GRAB_HIT_AT = 0.3        # state_t 가 이 값 아래로 내려가는 순간 잡는다 (뻗은 지 0.4초 뒤)
PART_RATE = {'neck': 1.0, 'ankle': 0.3, 'body': 0.15, 'raw': 1.0, 'wall_cannon': 1.0}
PART_NAME = {'neck': '목덜미', 'ankle': '발목', 'body': '몸통'}
DMG_SPREAD = (0.85, 1.15)    # 벨 때마다 피해가 이 범위에서 흔들린다
CRIT_RATE = 0.2
CRIT_MULT = 1.5
HP_BY_SIZE = {2: 245, 3: 300, 4: 380, 5: 520, 6: 784}   # 크기(m)별 기본 체력. 2m·3m 는 정해진 횟수로 쓰러진다 (FIXED_*)
FIXED_HITS = {2: 5, 3: 6}   # 이 크기의 일반 거인은 몸통을 이 횟수만큼 베면 쓰러진다 (보스·중견 제외)
FIXED_NECK = {2: 2, 3: 3}   # 목덜미는 이 횟수만큼 베면 쓰러진다
# 수박 거인: 숨을 들이켜고(입 크게 벌림) → 수박씨를 가로로 곧게 뱉는다.
# 주인공이 있는 층을 노린다: 입보다 높은 층은 점프, 낮은 층은 쭈그려서. 1층(발밑)은 안전하다
MELON_INHALE = 0.8       # 숨 들이켜는 시간 (노린 층에 빨간 띠로 예고)
MELON_SPIT = 2.0         # 씨를 뱉는 시간
MELON_SEEDS = 10         # 한 번에 뱉는 씨 수
MELON_CD = 3.0           # 다 뱉고 나서 다음 공격까지
MELON_RANGE = 1000.0     # 주인공이 가로로 이만큼 안에 있으면 공격한다
MELON_RECOVER = 0.35     # 뱉고 나서 원래 자세로 돌아오는 시간
MELON_MOUTH = (0.21, 0.57)   # 입 위치: 키에 대한 비율 (앞쪽으로, 발밑에서 위로). giant_melon 그림에서 잰 값
MELON_HEIGHT = 520.0     # 키: 수박 머리 2.5층, 덩굴 몸 1.5층 (서 있으면 입이 3층, 목이 2층 높이)
MELON_POSE_GAP = 60.0    # 입 높이 차이가 이보다 크면 점프 / 쭈그리기 자세를 쓴다
MELON_JUMP_HOLD = (4, 5)     # 씨를 뱉는 동안 번갈아 쓰는 공중 프레임 (jump 줄)
MELON_JUMP_RISE = 14.0       # 공중 프레임에서 그림이 떠 있는 높이 (그림 단위)
MELON_CROUCH_DROP = 22.0     # 가장 깊이 숙인 프레임(crouch 3번)에서 수박이 내려간 높이 (그림 단위)


def floor_of(y):
    return max(0, min(map_data.top_floor(), int((y - LANE_Y[0]) // LANE_GAP)))   # 초대형 구간은 계단 꼭대기까지


class Giant:
    def __init__(self, kind, x, lane, k, hp_mult=1.0):
        info = KINDS[kind]
        self.kind = kind
        self.boss = info.get('boss')
        self.mid = info.get('mid')               # 중견 거인 이름 (보스는 아니지만 체력 막대를 띄운다)
        self.k = k
        look = random.choice(NORMAL_LOOKS) if kind in LOOK_KINDS else 'basic'
        self.sh = SHEETS[KIND_SHEET.get(kind, look)]
        self.size = MELON_HEIGHT if kind == 'melon' else giant_height(k, self.sh)
        if kind in BOSS_NAPE_H:                  # 키를 따로 정한 거인 (여성형 거인 6m, 금발 거인 5m)
            self.size = BOSS_NAPE_H[kind] / self.sh.walk_nape
        elif kind == 'thrower':                  # 짐승 거인은 여성형과 같은 키로 맞춘다
            self.size = BOSS_NAPE_H['smart'] / SHEETS['female'].walk_nape
        self.speed = random.uniform(*info['speed']) * (1.12 - 0.08 * k)
        self.max_hp = HP_BY_SIZE[k] * info['hp'] * hp_mult
        self.hp = self.max_hp
        self.mate_damage = 0.0
        self.armor = info.get('armor', 0)
        self.max_armor = self.armor
        self.x, self.y = float(x), float(LANE_Y[lane])
        self.lane = lane
        self.vy = 0.0
        self.leap_vx = 0.0                       # 길 끝에서 건너뛰는 가로 속도 (떨어질 때는 0)
        self.dir = -1
        self.scale = self.size / self.sh.h
        self.state, self.state_t = 'walk', 0.0
        self.anim_t = random.uniform(0, 3)
        self.kneel_t = 0.0
        self.kneel_age = 0.0                     # 이번에 주저앉은 뒤 지난 시간 (모션용)
        self.ankle_hits = 0
        self.grab_cd = 0.0
        self.notice = 0.0                        # 주인공이 공격 거리 안에 머문 시간 (나가면 줄어든다)
        self.react = random.uniform(*(HOLD_REACT if self.holder() else GRAB_REACT))  # 이만큼 머물러야 휘두른다 (붙잡는 거인은 빨리 알아챈다)
        self.grab_total = GRAB_TIME + GIANT_ATTACK_WARNING_EXTRA
        self.fem_cd = 3.0                        # 여성형 거인: 다음 전용 공격까지
        self.fem_high_t = 0.0                    # 에렌이 위층에 연속으로 머문 시간
        self.fem_last_attack = None
        self.fem_roared = False                  # 여성형 거인: 위기에 한 번 쓰는 포효를 이미 썼나
        self.slam_hit = set()                    # 내려치기 한 번에 맞은 대상
        self.roared = False                      # 이번 포효가 터졌나
        self.spin = 0.0                          # 와이어 각도
        self.swing_channel = None                # 와이어 돌리기 효과음 채널
        self.rally_t, self.rally_x = 0.0, 0.0    # 포효를 듣고 보스 곁으로 모이는 남은 시간, 모일 자리
        self.rally_pace, self.rally_left = RUN_MULT * RALLY_SPEED, False
        self.run_pace = RUN_MULT
        self.since_hit = 99.0                    # 마지막으로 베인 뒤 지난 시간 (목 뒤 후려치기 조건)
        self.turn_t = random.uniform(2, 5)       # 날뛰는 거인: 방향 바꾸기
        self.climb_cd = random.uniform(2, 5)     # 벽 타는 거인
        self.swat_cd = random.uniform(1.5, 3.0)   # 목 뒤 후려치기 (보스는 아직 안 쓴다)
        self.swat_warn = SWAT_WARN
        self.guard_t, self.guard_cd = 0.0, 3.0   # 목덜미 가리기 또는 짐승 거인의 주기적인 방어
        self.throw_cd = 2.5                      # 돌 던지는 거인
        self.throw_target = None                 # 정해 두면 주인공 대신 이 자리로 던진다 (등장 연출)
        self.throw_glide = None                  # 등장 연출 바위의 (날아가는 시간, 포물선 높이)
        self.planted = False                     # 제자리에 서 있기만 한다 (짐승 거인 판)
        self.entrance_x = None                  # 여성형이 등장 연출에서 달려와 멈출 곳
        self.idle = False                        # 지키는 자리에 서 있다 (서 있는 그림)
        self.cinematic_march = False             # 짐승이 화면에 들어오면 연출 중에도 전진하는 호위
        self.guard = None                        # 지키는 자리 x: 벽으로 가지 않고 그 둘레를 지키다 다가온 주인공을 친다 (짐승 거인 호위)
        self.blast_cd = 8.0                      # 거대 거인
        self.steaming, self.steam_cycle = False, 0.0
        self.steam_health_step = 0              # 증기 공격에 반영한 마지막 체력 구간
        self.steam_pattern = 'lower'
        self.steam_patterns = []                # 아래·위·동시 비율에 맞춰 섞은 분출 순서
        self.march_speed = None                  # 초대형: 우리 벽으로 걷는 속도 (걷기 시작하면 정해진다)
        self.breached = False                    # 초대형: 벽을 부쉈다
        self.marching = False                    # 초대형: 지금 걷고 있다 (걷기 그림을 쓴다)
        self.melon_cd = 2.0                      # 수박 거인: 다음 씨 뱉기까지
        self.melon_floor = 3                     # 수박 거인: 노리는 층 (0부터)
        self.seeds_left = 0
        self.steam_t = 0.0
        self.flash_t = 0.0
        self.flinch_t, self.flinch_px = 0.0, 0.0   # 맞아서 움찔: 남은 시간, 밀리는 거리 (+ 오른쪽)
        self.crit = False                        # 마지막으로 맞은 공격이 치명타였나
        self.waiting = False                     # 미리 배치된 거인: 주인공이나 화면이 가까워질 때까지 대기
        self.wake_dist = WAKE_DIST
        self.running = False
        self.chasing = False                     # 주인공을 쫓아가는 중
        self.chase_retry = 0.0                   # 주인공을 다시 쫓기까지 남은 시간
        self.run_t = 0.0                         # 남은 질주 시간
        self.run_cd = random.uniform(1.5, 5.0)   # 다음 질주까지
        self.step = random.uniform(0, 100)       # 걸어온 거리 (걷기·달리기 모션용)
        self.grabbed = False
        self.grab_row = None                     # 붙잡는 거인: 이번에 손을 뻗는 높이 (GRAB_ROWS)
        self.squirm_t, self.squirm_n = 0.0, 0    # 손에 쥔 주인공이 버둥거린 그림: 남은 시간, 횟수
        self.reach_t = -1.0                      # 위층 주인공 밑에 붙어 서서 팔을 뻗은 지 지난 시간 (뻗지 않으면 음수)
        self.sheet = render.image(self.sh.name + '.png', pixel=True)
        self.sheet_flash = render.image(self.sh.name + '_flash.png', pixel=True)   # 맞았을 때 하얗게 번쩍이는 판
        self.sheet_armor = render.image('giant_armor.png')
        self.nape_img = render.image('nape.png')
        self.ring = render.image('ring.png')
        self.ring_dash = render.image('ring_dash.png')
        self.blast = render.image('dot.png')

    # ------------------------------------------------ 상태 조회
    def alive(self):
        return self.state != 'dead'

    def guarding(self):
        return self.guard_t > 0 and self.kneel_t <= 0

    def ankle_stagger_hits(self):
        if self.kind == 'smart':
            return FEM_ANKLE_STAGGER_HITS
        return GIANT_ANKLE_STAGGER_HITS if self.k == 2 or self.kind == 'erratic' else 0

    def frame(self):
        if self.idle and self.state == 'walk':   # 지키는 자리에 선 거인: 걷기 그림 중 가장 똑바로 선 장
            return 'walk', STAND_FRAME.get(self.sh.name, 0)
        if self.state == 'dead':
            return 'death', min(self.sh.frames['death'] - 1, int(self.state_t / DEATH_FRAME))
        if self.kneel_t > 0:
            # 주저앉은 채 또 베여도 다시 일어섰다 앉지 않는다: 앉는 모션은 처음 한 번만
            k = min(self.kneel_age, self.kneel_t)
            return 'kneel', min(self.sh.frames['kneel'] - 1, int(k / 0.08))
        if self.state == 'lunge_warn':
            k = 1 - self.state_t / LUNGE_WARN
            return 'grab', LUNGE_WARN_FRAMES[min(len(LUNGE_WARN_FRAMES) - 1, int(k * len(LUNGE_WARN_FRAMES)))]
        if self.state == 'lunge':
            k = 1 - self.state_t / LUNGE_TIME
            return 'grab', LUNGE_FRAMES[min(len(LUNGE_FRAMES) - 1, int(k * len(LUNGE_FRAMES)))]
        if self.state == 'lunge_end':
            return 'grab', LUNGE_END_FRAME
        if self.state == 'roar':
            n = self.sh.frames['roar']
            return 'roar', min(n - 1, int((ROAR_TIME - self.state_t) / ROAR_TIME * n))
        if self.state == 'swing':
            n = self.sh.frames['swing']
            return 'swing', int(self.step / 20.0) % n
        if self.state == 'slam':
            return 'slam', bisect_right(FEM_SLAM_FRAMES, FEM_SLAM_TIME - self.state_t) - 1
        if self.state == 'hold':
            # 쥐자마자 주먹을 가슴 앞에 쥔 그림(hold)으로. hold 그림이 없는 거인만 주먹을 얼굴 앞으로 들어 올린다
            if self.grab_row in self.sh.frames:
                e = HOLD_TIME - self.state_t
                if 'hold' not in self.sh.frames:
                    return self.grab_row, GRAB_CONTACT + 1 + min(2, int(e / HOLD_LIFT * 3))
                if self.squirm_t > 0:    # 스페이스바: 주인공이 버둥거려 쥔 손이 양옆으로 흔들린다
                    return 'hold', 1 + self.squirm_n % (self.sh.frames['hold'] - 1)
                return 'hold', 0         # 가만히 쥐고 있다
            return 'grab', HOLD_GRAB_FRAME
        if self.state == 'grab' and self.holder() and self.grab_row in self.sh.frames:
            if self.state_t >= GRAB_HIT_AT:      # 손을 뻗어 쥐기까지
                k = max(0.0, (GRAB_HIT_AT + HOLD_WINDUP - self.state_t) / HOLD_WINDUP)
                return self.grab_row, min(GRAB_CONTACT, int(k * (GRAB_CONTACT + 1)))
            # 놓쳤다: 뻗은 손을 거둔다
            return self.grab_row, max(0, min(GRAB_CONTACT, int(self.state_t / GRAB_HIT_AT * (GRAB_CONTACT + 1))))
        if self.state in ('grab', 'wall'):
            if self.state == 'wall':
                return 'grab', int(self.state_t / 0.15) % self.sh.frames['grab']
            if self.kind == 'thrower':
                elapsed = self.grab_total - self.state_t
                return 'sweep', max(0, bisect_right(BEAST_SWEEP_FRAMES, elapsed) - 1)
            n = self.sh.frames['grab']
            elapsed = max(0.0, GRAB_TIME - self.state_t)
            return 'grab', min(n - 1, int(elapsed / GRAB_TIME * n))
        if self.state in ('inhale', 'spit', 'melon_end'):
            return self.melon_frame()
        if self.state == 'throw':
            # 짐승: 투수처럼 던지는 동작 (grab 줄)
            return 'grab', min(self.sh.frames['grab'] - 1, int((THROW_TIME - self.state_t) / (THROW_TIME / self.sh.frames['grab'])))
        if self.kind == 'colossal' and self.state != 'dead' and self.kneel_t <= 0:
            # 초대형: 증기를 뿜어 체력이 줄수록 점점 마른 그림. 걷는 중에는 같은 걸음의 마르기 단계 그림
            thin = self.colossal_wear()
            if self.marching and 'mwalk0' in self.sh.frames:
                k = round(thin * (COLOSSAL_WALK_STAGES - 1))
                d = self.step / (self.size / self.sh.h) % sum(COLOSSAL_WALK_FEET)   # 한 바퀴 안에서 걸은 거리 (그림 단위)
                for i, foot in enumerate(COLOSSAL_WALK_FEET):              # 디딘 발이 밀린 만큼씩 장을 넘긴다 (미끄러지지 않게)
                    if d < foot:
                        return f'mwalk{k}', i
                    d -= foot
                return f'mwalk{k}', len(COLOSSAL_WALK_FEET) - 1
            n = self.sh.frames['walk']
            return 'walk', round(thin * (n - 1))
        if self.state == 'swat':
            if self.state_t > SWAT_SWING:
                return 'guard', 0      # 손을 목 뒤로 올린 자세
            k = (SWAT_SWING - self.state_t) / SWAT_SWING
            return 'grab', SWAT_FRAMES[min(len(SWAT_FRAMES) - 1, int(k * len(SWAT_FRAMES)))]
        if self.guarding():
            if self.kind == 'thrower':
                return 'sweep', BEAST_GUARD_FRAME
            return 'guard', int(self.anim_t * 3) % 2
        if self.reach_t >= 0:
            # 돌아서서 등을 보이고(처음 한 번), 두 팔을 위로 뻗어 허우적거린다(반복)
            turn = REACH_TURN * REACH_TURN_FRAME
            if self.reach_t < turn:
                return 'reach', int(self.reach_t / REACH_TURN_FRAME)
            n = int((self.reach_t - turn) / REACH_FRAME)
            return 'reach', REACH_TURN + n % (self.sh.frames['reach'] - REACH_TURN)
        if self.running:
            return 'run', int(self.step / (18 * self.k ** 0.5) * self.sh.frames['run'] / 6) % self.sh.frames['run']
        return 'walk', int(self.step / (11 * self.k ** 0.5) * self.sh.frames['walk'] / 6) % self.sh.frames['walk']

    def nape(self):
        """판정용 목덜미 위치. 무릎을 꿇으면 바로 주저앉은 높이로 계산한다."""
        if self.kneel_t > 0:
            dx, dy = self.sh.nape['kneel'][-1]
        else:
            row, fr = self.frame()
            dx, dy = self.sh.nape[row][fr]
            if row in ('walk', 'reach'):         # 등을 보인 그림도 목덜미 높이는 서 있을 때와 같다
                dy = self.sh.walk_nape * self.sh.h
            elif row == 'run':
                dy = self.sh.run_nape * self.sh.h
        lift, sq = self.melon_pose()
        if self.state == 'dead':
            lift -= self.collapse_sink()
        return self.x + dx * self.scale * (-self.dir), self.y + lift + dy * self.scale * sq

    def neck_floor(self):
        return floor_of(self.nape()[1])

    def reach_x(self):
        return self.size * 0.14 + 22

    def get_bb(self):
        h = self.size * (self.sh.kneel_nape + 0.12 if self.kneel_t > 0 else 1.0)
        lift, sq = self.melon_pose()
        return self.x - self.size * 0.15, self.y + lift, self.x + self.size * 0.15, self.y + lift + h * sq

    # ------------------------------------------------ 수박 거인
    def melon_weight(self):
        """공격 자세(점프·쭈그리기)로 얼마나 바뀌었나 0~1"""
        if self.kind != 'melon' or self.kneel_t > 0:
            return 0.0
        if self.state == 'inhale':
            k = min(1.0, (1 - self.state_t / MELON_INHALE) / 0.4)
            return k * k * (3 - 2 * k)
        if self.state == 'spit':
            return 1.0
        if self.state == 'melon_end':
            return max(0.0, self.state_t / MELON_RECOVER)
        return 0.0

    def melon_need(self):
        """노린 층에 입을 맞추려면 서 있을 때보다 얼마나 높여야(+) / 낮춰야(-) 하나"""
        stand = self.size * MELON_MOUTH[1]                     # 서 있을 때 입 높이 (발밑에서)
        want = LANE_Y[self.melon_floor] + 22 - self.y           # 노린 층에서 주인공 몸 가운데 높이
        return want - stand

    def melon_style(self):
        """이번 공격 자세: 'jump' / 'crouch' / 'stand'"""
        need = self.melon_need()
        if need > MELON_POSE_GAP:
            return 'jump'
        if need < -MELON_POSE_GAP:
            return 'crouch'
        return 'stand'

    def melon_pose(self):
        """(그림 위에 더 띄울 높이, 세로로 찌그러진 비율). 점프·쭈그리기는 그림이 하고, 모자란 만큼만 채운다"""
        if self.kind == 'colossal':
            return -COLOSSAL_SINK, 1.0               # 초대형: 발이 풀밭에 조금 묻히게 내린다
        w = self.melon_weight()
        if w <= 0:
            return 0.0, 1.0
        style, need = self.melon_style(), self.melon_need()
        if style == 'jump':
            if self.state == 'inhale':
                return 0.0, 1.0                                # 무릎 굽혀 뛰어오르는 중: 그림만
            return max(0.0, need - MELON_JUMP_RISE * self.scale) * w, 1.0
        return 0.0, 1.0                                        # 쭈그리기는 그림이 몸을 숙인다 (수박은 찌그러뜨리지 않는다)

    def mouth(self):
        """입 위치. 씨를 뱉을 때는 노린 층 높이에 맞춰져 있다"""
        h = self.size * MELON_MOUTH[1]
        style = self.melon_style()
        if self.state in ('spit', 'melon_end') and style == 'jump':
            h += self.melon_need() * self.melon_weight()
        elif style == 'crouch':
            h -= MELON_CROUCH_DROP * self.scale * self.melon_weight()   # 숙인 그림의 입 높이
        return self.x + self.dir * self.size * MELON_MOUTH[0], self.y + h

    def melon_frame(self):
        """수박 거인 공격 프레임: 선 채로는 숨 들이켜기·뱉기 그림, 점프·쭈그리기는 그 줄 그림"""
        style = self.melon_style()
        if self.state == 'inhale':
            k = 1 - self.state_t / MELON_INHALE
            if style == 'jump':
                return 'jump', min(3, int(k * 4))                     # 무릎 굽히기 → 뛰어오르기
            if style == 'crouch':
                return 'crouch', min(3, int(k * 4))
            n = self.sh.frames['inhale']
            return 'inhale', min(n - 1, int(k * n))
        if self.state == 'spit':
            if style == 'jump':
                return 'jump', MELON_JUMP_HOLD[int(self.anim_t * 8) % 2]
            if style == 'crouch':
                return 'crouch', 3
            return 'spit', int(self.anim_t * 14) % self.sh.frames['spit']
        k = 1 - self.state_t / MELON_RECOVER                          # melon_end: 원래 자세로
        if style == 'jump':
            return 'jump', min(7, 6 + int(k * 2))                      # 내려와 착지
        if style == 'crouch':
            return 'crouch', max(0, 3 - int(k * 4))
        return 'walk', 0

    def melon_start(self):
        """주인공이 가까우면 그쪽을 보고 숨을 들이켠다. 노릴 층은 이때 정한다"""
        p = play_mode.player
        if self.melon_cd > 0 or p.dead or abs(p.x - self.x) > MELON_RANGE:
            return False
        if not (camera.x + 60 < self.x < camera.x + camera.view_w() - 60):
            return False                        # 화면에 보일 때만 (안 보이는 곳에서 쏘지 않는다)
        self.dir = 1 if p.x > self.x else -1
        self.melon_floor = max(1, min(TOP_FLOOR, p.floor()))
        self.state, self.state_t = 'inhale', MELON_INHALE
        sound.sfx_at('melon_inhale', self.x)
        self.seeds_left = MELON_SEEDS
        return True

    def update_melon(self):
        if self.state == 'inhale':
            if self.state_t <= 0:
                self.state, self.state_t = 'spit', MELON_SPIT
                sound.sfx_at('melon_blow', self.x)
                camera.shake(0.15, 5)
                # 처음 내뿜는 순간: 입 앞으로 바람 덩어리가 한꺼번에 확 나온다 (큰 것 조금, 작은 것 여럿)
                mx, my = self.mouth()
                effect.wind(mx + self.dir * 20, my, self.dir, 7, sizes=(1, 2, 2, 3), speed=(500, 800), spread=30)
                self.wind_n = 0
            return
        if self.state == 'spit':
            # 뱉는 동안에도 바람이 계속 새어 나온다. 처음엔 자주·크게, 갈수록 드문드문·작게
            t = MELON_SPIT - self.state_t
            due = int(t * 9 - t * t * 1.5)
            while self.wind_n < due:
                self.wind_n += 1
                mx, my = self.mouth()
                effect.wind(mx + self.dir * 16, my, self.dir, 1,
                            sizes=(0, 1, 1, 2) if t < 1.0 else (0, 0, 1), spread=20)
            # 2초 동안 고르게 나눠 뱉는다
            due = MELON_SEEDS - int(self.state_t / MELON_SPIT * MELON_SEEDS)
            while MELON_SEEDS - self.seeds_left < min(MELON_SEEDS, due):
                self.seeds_left -= 1
                mx, my = self.mouth()
                game_world.add_object(Seed(mx, my, self.dir), LAYER_PROJECTILE)
                effect.steam(mx, my, 1, 6, (255, 220, 210), 14)
            if self.state_t <= 0:
                self.state, self.state_t = 'melon_end', MELON_RECOVER
            return
        if self.state_t <= 0:                   # melon_end: 원래 자세로 돌아왔다
            self.state = 'walk'
            self.melon_cd = MELON_CD

    def part_for(self, floor):
        """그 층에서 베면 어디를 베는가. 목 층 이상이면 목, 서 있는 층이면 발목, 그 사이는 몸통"""
        if self.lane is None:
            return None
        neck = self.neck_floor()
        top = self.get_bb()[3]
        # 목 층 바로 위층에서도 머리가 그 층 위로 솟아 있으면 목을 벤다.
        # 여성형 거인은 빼고: 목덜미가 위층에서 멀고 공격도 그 층엔 닿지 않으니 위층에서 베면 헛친다
        over = floor == neck + 1 and floor <= map_data.top_floor() and top > LANE_Y[floor] and self.kind != 'smart'
        if floor == neck or over:
            return 'neck'
        if floor > neck:
            return None
        if floor == self.lane:
            return 'ankle'
        if floor > self.lane:
            return 'body'
        return None

    # ------------------------------------------------ 피해
    def hit_wall_cannon(self):
        """성 대포 한 발의 피해는 거인 종류와 최대 체력으로 정한다."""
        category = 'boss' if self.boss or self.mid else self.kind
        damage = self.max_hp / WALL_CANNON_HITS.get(category, WALL_CANNON_HITS['normal'])
        if math.isclose(self.hp, damage):
            damage = self.hp
        return self.hit('wall_cannon', damage)

    def support_damage_room(self):
        room = self.hp - MATE_FINISH_HP
        if self.boss:
            room = min(room, self.max_hp * MATE_BOSS_DAMAGE_LIMIT - self.mate_damage)
        return max(0.0, room)

    def limit_support_damage(self, damage):
        damage = min(damage, self.support_damage_room())
        if self.boss:
            self.mate_damage += damage
        return damage

    def hit(self, part, dmg, *, support=False, fixed_damage_scale=1.0):
        """피해를 준다. (실제로 들어간 피해, 이번에 쓰러졌는가)를 돌려준다."""
        self.waiting = False
        self.crit = False
        self.since_hit = 0.0
        if not self.alive():
            return 0.0, False
        nx, ny = self.nape()
        stagger_hits = self.ankle_stagger_hits() if part == 'ankle' else 0
        dmg *= PART_RATE['body' if stagger_hits else part]
        if self.kind == 'thrower' and self.guarding():
            dmg *= BOSS_GUARD_DAMAGE_SCALE
        if part == 'neck':
            if self.armor > 0:
                effect.add(effect.Spark(nx, ny, (255, 220, 160)))
                return 0.0, False
            if self.kind != 'thrower' and self.guarding():
                dmg *= 0.15
            if self.kind == 'colossal' and self.steam_active():
                _, low, _, high = self.steam_zone()
                if low <= ny < high:
                    dmg *= COLOSSAL_STEAM_GUARD
        elif part == 'ankle' and not stagger_hits:
            if self.armor > 0:
                self.armor -= 1
                effect.add(effect.Spark(self.x, self.y + 20, (255, 220, 160)))
            self.start_kneel()
            if self.state in ('grab', 'throw', 'lunge_warn', 'lunge', 'lunge_end', 'inhale', 'spit', 'melon_end', 'slam'):
                if self.kind == 'melon':
                    self.melon_cd = MELON_CD
                self.state = 'walk'
        elif self.armor > 0 and part != 'wall_cannon':
            dmg *= 0.4
        # 손을 뻗는 중에 손이 닿기 전에 베이면 휘두르기가 끊긴다 (보스는 끊기지 않는다).
        # 걷다가 베이면 잠깐 뒤 반격할 준비 (손이 닿으면 휘두른다)
        if self.state == 'grab' and not self.grabbed and not self.boss:
            self.state = 'walk'
            self.grab_cd = GRAB_CANCEL_CD
        elif self.state == 'walk' and self.kneel_t <= 0:
            self.grab_cd = min(self.grab_cd, HIT_GRAB_CD)
        # 매번 조금씩 다른 피해, 가끔 치명타
        if part != 'wall_cannon':
            self.crit = part != 'raw' and random.random() < CRIT_RATE
            dmg *= random.uniform(*DMG_SPREAD) * (CRIT_MULT if self.crit else 1.0)
        if not support and self.k in FIXED_HITS and not self.boss and not self.mid and part in PART_NAME:
            # 작은 거인의 기본 피해를 부위별 정해진 횟수로 계산한 뒤 공격자의 피해 비율을 적용한다.
            self.crit = False
            hits = (FIXED_NECK if part == 'neck' else FIXED_HITS)[self.k]
            if self.kind == 'erratic':
                hits += 1
            dmg = self.max_hp / hits * fixed_damage_scale + 0.01
        if support:
            dmg = self.limit_support_damage(dmg)
            if dmg <= 0:
                return 0.0, False
        self.hp -= dmg
        self.flash_t = 0.12
        if part == 'neck':
            hx, hy = nx, ny
        elif part == 'ankle':
            hx, hy = self.x, self.y + 14
        else:
            hx, hy = self.x, play_mode.player.y + 18
        effect.add(effect.Spark(hx, hy, (255, 120, 100) if part == 'neck' else (255, 240, 230)))
        if part in PART_NAME and part != 'neck':
            effect.damage_number(hx, hy + 46, dmg, self.crit, 24)
        if self.hp <= 0:
            self.die()
            return dmg, True
        if stagger_hits and self.kneel_t <= 0:
            self.ankle_hits += 1
            if self.ankle_hits >= stagger_hits:
                self.ankle_hits = 0
                if self.state == 'roar' and not self.roared:
                    self.fem_roared = False     # 소리가 터지기 전에 멈춘 포효는 일어선 뒤 다시 쓸 수 있다
                self.state = 'walk'
                self.start_kneel()
        # 서 있다가 목덜미를 베였는데 버텼다: 가끔 곧바로 목 뒤를 후려치고, 아니면 한 번 손으로 목을 가린다
        if part == 'neck' and not self.boss and self.kneel_t <= 0 and self.state == 'walk':
            if random.random() < COUNTER_RATE and self.player_near_nape(1.6):
                self.start_swat(COUNTER_WARN)
            elif self.guard_t <= 0:
                self.guard_t = GUARD_REACT
        # 여성형 거인: 목덜미를 베일 때마다 한 번 손으로 목을 가린다 (가리는 중에 또 베여도 늘리지 않는다)
        if part == 'neck' and self.kind == 'smart' and self.guard_t <= 0 and not support:
            self.guard_t = FEM_GUARD_TIME
        return dmg, False

    def start_kneel(self):
        self.stop_swing_sound()
        if self.kneel_t <= 0:
            self.kneel_age = 0.0
            camera.shake(0.08 * self.k)
            effect.steam(self.x, self.y + 6, 2 + self.k, self.size * 0.12, (170, 160, 150), 16 + 6 * self.k)
        self.kneel_t = 1.6 if self.kind == 'colossal' else KNEEL_TIME
        self.guard_t = 0.0

    def flinch(self, d, big=False):
        """주인공 칼에 맞아 d 쪽으로 움찔한다 (그림만 밀렸다 돌아온다)"""
        self.flinch_t = GIANT_FLINCH_TIME
        self.flinch_px = d * self.size * GIANT_FLINCH * (2 if big else 1)

    def die(self):
        self.stop_swing_sound()
        # 주저앉은 채 죽으면 일어서는 장면 없이 무릎 꿇은 모션부터 엎어진다
        self.state, self.state_t = 'dead', DEATH_FRAME * 2 if self.kneel_t > 0 else 0.0
        self.kneel_t = 0.0
        self.guard_t = 0.0
        nx, ny = self.nape()
        effect.steam(nx, ny, 8, self.size * 0.3, (245, 245, 245), self.size * 0.4)
        camera.shake(0.06 * self.k)
        sound.sfx_at('giant_death', self.x)
        if self.kind == 'colossal':
            self.explode(300)
        play_mode.on_giant_killed(self)

    def collapse_sink(self, duration=None):
        """쓰러짐 후반에 몸을 발판 윗면으로 조금 내려 붙인다."""
        if self.lane is None:
            return 0.0
        if duration is None:
            duration = DEATH_FRAME * (self.sh.frames['death'] - 1)
        ratio, limit = GIANT_COLLAPSE_SINK
        settle = max(0.0, min(1.0, (self.state_t / duration - 0.65) / 0.35))
        return (min(limit, self.size * ratio) + (BEAST_DEATH_SINK if self.kind == 'thrower' else 0)) * settle

    def explode(self, radius, n=1):
        cx, cy = self.x, self.y + self.size * 0.5
        effect.burst(cx, cy, 18, (255, 170, 90), 80, 320)
        effect.add(effect.Ring(cx, cy, radius, (255, 190, 140), 0.6))
        camera.shake(0.5)
        p = play_mode.player
        px, py = p.center()
        if math.hypot(px - cx, py - cy) < radius:
            p.hurt(cx, n)
        for a in play_mode.allies():
            ax, ay = a.center()
            if math.hypot(ax - cx, ay - cy) < radius:
                a.hurt(cx, 2)
        for c in play_mode.carts():
            if abs(c.x - cx) < radius:
                c.damage(4, cx)

    # ------------------------------------------------ 갱신
    def update(self, dt):
        if camera.shots and not self.boss and getattr(play_mode.stage, 'pause_ambient_on_shot', False):
            if self.cinematic_march and self.alive():
                step = self.speed * dt
                self.x += self.dir * step
                self.footstep(step)
            return
        if self.waiting:
            half_width = self.sh.cell * self.scale / 2
            near_screen = camera.visible(self.x - half_width, self.x + half_width, margin=GIANT_WAKE_MARGIN)
            if abs(play_mode.player.x - self.x) > self.wake_dist and not near_screen:
                return
            self.waiting = False
        self.anim_t += dt
        self.state_t += dt if self.state in ('dead', 'wall') else -dt
        self.flash_t = max(0.0, self.flash_t - dt)
        self.flinch_t = max(0.0, self.flinch_t - dt)
        self.squirm_t = max(0.0, self.squirm_t - dt)
        self.since_hit += dt
        self.grab_cd = max(0.0, self.grab_cd - dt)
        if self.player_in_grab_zone(GRAB_START):    # 공격 거리 안: 알아차리는 중
            self.notice = min(self.react, self.notice + dt)
        else:
            self.notice = max(0.0, self.notice - dt)
        self.guard_t = max(0.0, self.guard_t - dt)
        self.swat_cd = max(0.0, self.swat_cd - dt)
        if self.state == 'dead':
            if self.lane is None:
                self.fall(dt)
            self.steam_t -= dt
            if self.steam_t <= 0 and self.state_t < 1.8:
                self.steam_t = 0.25
                nx, ny = self.nape()
                effect.steam(nx, ny, 2, self.size * 0.2, (235, 235, 235), self.size * 0.3)
            if self.state_t > DEAD_FADE[1]:
                game_world.remove_object(self)
            return

        if self.entrance_x is not None:
            step = min(self.x - self.entrance_x, FOREST_FEMALE_ENTRY_SPEED * dt)
            self.x -= step
            self.running, self.idle = step > 0, step == 0
            self.footstep(step)
            self.notice = 0.0
            if self.x <= self.entrance_x and not camera.in_shot():
                self.entrance_x = None
            return

        if self.lane is None:
            self.fall(dt)
            return
        if self.kind == 'smart':
            low, high = FEM_SLAM_FLOORS
            player = play_mode.player
            if not player.dead and low <= player.floor() <= high:
                self.fem_high_t = min(FEM_SLAM_DWELL, self.fem_high_t + dt)
            else:
                self.fem_high_t = 0.0
        if self.kneel_t > 0:
            self.kneel_t -= dt
            self.kneel_age += dt
            return
        if self.kind == 'colossal':
            self.colossal(dt)                    # 초대형: 제자리에 서서 증기만 뿜는다 (걷거나 붙잡지 않는다)
            return

        if self.state == 'grab':
            self.update_grab()
        elif self.state == 'hold':
            return                               # 주인공을 쥔 채 서 있다 (풀어 주는 건 주인공 쪽에서 정한다)
        elif self.state == 'roar':
            self.update_roar()
        elif self.state == 'swing':
            self.update_swing(dt)
        elif self.state == 'slam':
            self.update_slam(dt)
        elif self.state in ('lunge_warn', 'lunge', 'lunge_end'):
            self.update_lunge(dt)
        elif self.state == 'swat':
            self.update_swat()
        elif self.state == 'throw':
            if self.throw_target is None and not self.grabbed and not camera.in_shot() and self.try_beast_sweep():
                return
            if self.state_t < THROW_RELEASE and not self.grabbed:
                self.grabbed = True
                self.throw_rock()
            if self.state_t <= 0:
                self.state = 'walk'
        elif self.state in ('inhale', 'spit', 'melon_end'):
            self.update_melon()
        elif self.state == 'climb':
            self.y += 70 * dt
            if self.y >= LANE_Y[self.lane + 1]:
                self.lane += 1
                self.y = LANE_Y[self.lane]
                self.state = 'walk'
        elif self.state == 'wall':
            dps = 0.22 * self.k * (2.0 if self.boss else 1.0)
            play_mode.wall.damage(dps * dt)
            if int(self.state_t / 0.6) != int((self.state_t - dt) / 0.6):
                effect.steam(WALL_X + 5, self.y + self.size * 0.6, 2, 12, (150, 140, 130), 22)
        else:
            self.walk(dt)

    def update_chase(self, dt):
        """반경 안의 주인공을 향해 돌아선다. 손이 닿을 만큼 붙으면 멈춰 선다. 쫓는 중이면 True."""
        was = self.chasing
        self.chasing = False
        self.chase_retry = max(0.0, self.chase_retry - dt)
        if not self.boss and self.chase_retry == 0:
            cx, cy = play_mode.player.center()
            dx = cx - self.x
            r = LUNGE_CHASE_R if self.lunger() else CHASE_R
            if self.guard is not None:
                r = max(r, GUARD_AGGRO)          # 호위: 더 멀리서 알아차리고 달려든다
            if was:
                r += GIANT_CHASE_EXIT_MARGIN
            self.chasing = math.hypot(dx, cy - (self.y + self.size * 0.35)) < r + self.size * 0.3
            if self.lunger() and not (self.y <= cy < self.lunge_top()) and not self.can_reach():
                self.chasing = False             # 빠른 마른 거인은 돌진이 닿는 층(크기만큼)에 있는 주인공만 쫓아 덮친다 (더 위층이면 밑에 와서 팔만 뻗는다)
            if play_mode.player.floor() < self.lane:
                self.chasing = False             # 주인공이 아래층이면 멈추지 않고 그대로 성벽으로 간다
        if self.chasing:
            if abs(dx) > self.size * 0.08 + 8:
                self.dir = 1 if dx > 0 else -1
        elif was:
            self.dir = -1                        # 놓치면 다시 벽으로
            self.chase_retry = GIANT_CHASE_RETRY
        elif not self.boss and self.guard is None and self.kind != 'erratic':
            self.dir = -1
        return self.chasing

    def can_reach(self):
        """주인공이 공격이 닿지 않는 위층에 있어 밑에서 팔을 뻗을 수 있나 (팔 뻗는 그림이 있는 거인만)"""
        if 'reach' not in self.sh.frames or self.lane is None:
            return False
        p = play_mode.player
        top = self.lunge_top() if self.lunger() else self.grab_zone(GRAB_START)[2]   # 공격이 닿는 맨 위 높이
        return p.center()[1] >= top

    def chase_close(self):
        """쫓다가 공격할 거리까지 붙었나 (더 다가가지 않고 공격한다)"""
        dx = abs(play_mode.player.center()[0] - self.x)
        if self.lunger():
            return dx < LUNGE_START + self.size * 0.2
        return dx < self.size * 0.2 + 16

    def holder(self):
        """휘두른 손으로 주인공을 붙잡는 거인인가 (금발 거인)"""
        return self.sh is SHEETS['grin'] and not self.boss

    def hand_point(self):
        """손에 쥔 주인공의 가운데 위치: 지금 그림에서 주먹 자리"""
        row, fr = self.frame()
        if row == 'hold' or (row in GRIN_FIST and fr >= GRAB_CONTACT):
            px, py = GRIN_HOLD_FIST[fr] if row == 'hold' else GRIN_FIST[row][fr - GRAB_CONTACT]
            cell = self.sh.cell
            shake = self.flinch_px * (self.flinch_t / GIANT_FLINCH_TIME) ** 2 if self.flinch_t > 0 else 0.0
            return (self.x + (px - cell / 2) * self.scale * (-self.dir) + shake,
                    self.y + (GRIN_FOOT - py) * self.scale)
        return self.x + self.dir * self.size * HOLD_HAND[0], self.y + self.size * HOLD_HAND[1]

    # ------------------------------------------------ 여성형 거인 전용 공격
    def fem_attack(self, dt):
        """체력이 낮으면 포효하고, 가까운 주인공의 높이에 맞춰 전용 공격을 고른다."""
        self.fem_cd -= dt
        p = play_mode.player
        if not self.fem_roared and self.hp <= self.max_hp * FEM_ROAR_HP and not self.guarding():
            # 위기: 체력이 FEM_ROAR_HP 아래로 떨어지면 딱 한 번 포효한다
            self.fem_roared = True
            self.dir = 1 if p.x > self.x else -1
            self.state, self.state_t, self.roared = 'roar', ROAR_TIME, False
            self.fem_cd = max(self.fem_cd, 2.0)
            return True
        dx = p.x - self.x
        if self.guarding() or abs(dx) > FEM_ATTACK_RANGE:
            return False
        if self.fem_high_t >= FEM_SLAM_DWELL and self.fem_last_attack != 'slam':
            self.dir = 1 if dx > 0 else -1
            x1, _, x2, _ = self.slam_bounds(self.slam_fists())
            if not x1 <= p.x <= x2:
                # 주먹의 궤적 안에 오도록 바로 위에서는 물러나고, 멀면 다가간다.
                if abs(dx) < min(abs(x1 - self.x), abs(x2 - self.x)):
                    self.dir *= -1
                return False
            if self.fem_cd <= 0:
                self.state, self.state_t = 'slam', FEM_SLAM_TIME
                self.fem_last_attack = 'slam'
                self.slam_hit.clear()
                self.fem_cd = random.uniform(*FEM_ATTACK_CD)
            else:
                self.idle = True
            return True
        if self.fem_cd > 0:
            return False
        self.fem_cd = random.uniform(*FEM_ATTACK_CD)
        self.dir = 1 if p.x > self.x else -1
        self.state, self.state_t, self.spin = 'swing', SWING_TIME, 0.0      # 평소 전용 공격은 와이어 돌리기
        self.fem_last_attack = 'swing'
        return True

    def slam_fists(self):
        first, last = FEM_SLAM_ACTIVE
        return [(self.x - self.dir * x * self.scale, self.y + y * self.scale)
                for x, y in self.sh.meta['slam_fist'][first:last + 1]]

    def slam_bounds(self, fists):
        xs, ys = zip(*fists)
        low, high = FEM_SLAM_FLOORS
        pad = FEM_SLAM_RADIUS
        return (min(xs) - FEM_SLAM_SWEEP_X, max(LANE_Y[low], min(ys) - pad),
                max(xs) + FEM_SLAM_SWEEP_X, min(LANE_Y[high + 1], max(ys) + pad))

    def update_slam(self, dt):
        elapsed = FEM_SLAM_TIME - self.state_t
        first, last = FEM_SLAM_ACTIVE
        fists = self.slam_fists()
        if elapsed - dt < FEM_SLAM_FRAMES[first] <= elapsed:
            x, y = fists[0]
            sound.sfx_at('female_titan_slam', x)
            camera.shake(0.18, 7.0)
            effect.burst(x, y, 8, (235, 216, 194), 26, 120)
        player = play_mode.player
        targets = ([] if player.dead else [player]) + play_mode.allies()
        for i, fist in enumerate(fists):
            start, end = FEM_SLAM_FRAMES[first + i:first + i + 2]
            if elapsed < start or elapsed - dt >= end:
                continue
            next_fist = fists[min(i + 1, last - first)]
            left, low, right, high = self.slam_bounds((fist, next_fist))
            for target in targets:
                x, y = target.center()
                if target not in self.slam_hit and left <= x <= right and low <= y < high:
                    self.slam_hit.add(target)
                    target.hurt(self.x, self.power())
        if self.state_t <= 0:
            self.state = 'walk'

    def update_roar(self):
        """고개를 젖히고 포효한다. 가까운 주인공은 밀려나고 다른 거인들이 움직인다."""
        if not self.roared and ROAR_TIME - self.state_t >= ROAR_AT:
            self.roared = True
            camera.shake(ROAR_TIME - ROAR_AT, 13.0)   # 포효가 끝날 때까지 화면이 웅웅 울린다
            hx, hy = self.x + self.dir * self.size * 0.05, self.y + self.size * 0.95
            for i in range(3):                       # 화면이 원 모양으로 일렁이며 넓게 퍼진다
                ripple.add(hx, hy, 1500 + i * 150, 1.4, 18.0 - i * 4, 100.0, i * 0.28)
            sound.sfx_at('female_titan_roar', self.x)
            p = play_mode.player
            if abs(p.x - self.x) < ROAR_PUSH_R and not p.held and not p.dead:
                p.push_away(self.x, 520.0)
            handle_roar = getattr(play_mode.stage, 'on_giant_roar', None)
            if handle_roar is None or not handle_roar(self):
                for g in play_mode.giants():
                    if g is not self and g.alive() and not g.boss:
                        side = 1 if g.x > self.x else -1
                        g.rally_to(self.x + side * (self.size * 0.22 + random.uniform(20, 320)))
        if self.state_t <= 0:
            self.state = 'walk'

    def swing_center(self):
        """와이어 원의 가운데 (쥔 주먹 자리)"""
        _, fr = self.frame()
        px, py = FEM_FIST[min(fr, len(FEM_FIST) - 1)]
        return (self.x + (px - 128) * self.scale * (-self.dir),         # 원본 256 그림의 가운데 기준 (칸 크기와 무관)
                self.y + (FEM_FOOT - py) * self.scale)

    def swing_point(self, a=None):
        cx, cy = self.swing_center()
        a = self.spin if a is None else a
        r = SWING_R * self.scale
        return cx + math.cos(a) * r * (-self.dir), cy + math.sin(a) * r

    def update_swing(self, dt):
        """와이어 끝에 매단 병사를 화면과 나란한 원으로 빠르게 돌리며 주인공 쪽으로 걷는다. 원에 닿으면 맞는다"""
        if self.state_t > 0 and self.swing_channel is None and camera.visible(self.x, self.x, 200):
            self.swing_channel = sound.sfx_loop('female_titan_spin', fade_ms=90)
        p = play_mode.player
        self.spin += SWING_SPIN * dt
        if abs(p.x - self.x) > self.size * 0.15:
            self.dir = 1 if p.x > self.x else -1
            self.x += self.dir * SWING_SPEED * dt
            self.footstep(SWING_SPEED * dt)
        cx, cy = self.swing_center()
        px, py = p.center()
        if math.hypot(px - cx, py - cy) < SWING_R * self.scale + 14 and p.invuln <= 0 and not p.dead:
            p.hurt(cx, SWING_DMG)
            camera.shake(0.35, 16.0)
            play_mode.hitstop = max(play_mode.hitstop, 0.09)   # 맞는 순간 잠깐 멈칫
            effect.add(effect.Spark(px, py, (255, 240, 220)))
            effect.add(effect.Spark(px, py, (255, 200, 170)))
        if self.state_t <= 0:
            self.state = 'walk'
            self.stop_swing_sound(fade_ms=70)

    def stop_swing_sound(self, fade_ms=0):
        sound.stop_sfx_loop(self.swing_channel, fade_ms=fade_ms)
        self.swing_channel = None

    def draw_swing(self):
        """얇은 와이어와 매달린 병사, 그리고 빨리 돌아 원처럼 보이는 잔상"""
        cx, cy = camera.to_screen(*self.swing_center())
        for i in range(SWING_TRAIL, 0, -1):
            a = self.spin - i * SWING_GAP
            x, y = camera.to_screen(*self.swing_point(a))
            k = 1 - i / (SWING_TRAIL + 1)
            render.line(cx, cy, x, y, (215, 220, 230), 70 * k)
        # 병사가 지나간 바깥 테두리: 촘촘한 원호로 이어 빠르게 도는 원처럼 보이게
        prev = None
        for i in range(48, -1, -1):
            x, y = camera.to_screen(*self.swing_point(self.spin - i * 0.13))
            if prev:
                k = 1 - i / 49
                render.line(prev[0], prev[1], x, y, (240, 242, 248), 70 + 185 * k)
            prev = (x, y)
        # 원 바깥을 원 방향으로 빠르게 도는 연하고 날카로운 바람 선 (앞쪽은 진하고 꼬리로 갈수록 가늘게 사라진다)
        r0 = SWING_R * self.scale
        for scale, off, length in SWING_WIND:
            head = self.spin * 0.85 + off
            prev = None
            for j in range(13):
                a = head - length * j / 12
                wx, wy = self.swing_center()
                px = wx + math.cos(a) * r0 * scale * (-self.dir)
                py = wy + math.sin(a) * r0 * scale
                q = camera.to_screen(px, py)
                if prev:
                    render.line(prev[0], prev[1], q[0], q[1], (235, 240, 246), 120 * (1 - j / 12) ** 1.5)
                prev = q
        x, y = camera.to_screen(*self.swing_point())
        render.line(cx, cy, x, y, (245, 248, 252), 255)     # 지금 와이어: 얇고 밝게
        if FEM_SOLDIER[0] is None:
            FEM_SOLDIER[0] = render.image('hero/hero.png', pixel=True)
            with open('resource/hero/hero_meta.json') as f:
                m = json.load(f)
            FEM_SOLDIER[1] = (len(m['rows']), [r for r, _ in m['rows']].index('hit'), m['cell'][0])
        img, (nrows, row, cell) = FEM_SOLDIER[0], FEM_SOLDIER[1]
        img.clip_composite_draw(2 * cell, (nrows - 1 - row) * cell, cell, cell, self.spin + math.pi / 2,
                                '', x, y, 46, 46)

    def rally_to(self, x, *, until_arrival=False, pace=RUN_MULT * RALLY_SPEED, only_left=False):
        self.waiting = False
        self.chasing = False
        self.rally_t = math.inf if until_arrival else ROAR_CALL_RUN
        self.rally_x = x
        self.rally_pace, self.rally_left = pace, only_left

    def rally_walk(self, dt):
        """목표 지점으로 빠르게 달려가고, 도착하면 평소대로 돌아간다."""
        self.rally_t -= dt
        dx = self.rally_x - self.x
        if self.rally_t <= 0 or abs(dx) < 30 or (self.rally_left and dx >= 0):
            self.rally_t = 0.0
            self.dir, self.running = -1, False   # 집결을 마치면 성벽 쪽으로 돌아선다
            return
        self.dir = 1 if dx > 0 else -1
        self.running = True
        step = min(abs(dx), self.speed * self.rally_pace * dt)
        self.x += self.dir * step
        self.footstep(step)
        if not map_data.segment_at(self.lane, self.x):
            self.off_edge()

    def footstep(self, d):
        """걸은 거리만큼 걸음을 늘린다. 여성형 거인(보스)은 발을 디딜 때마다 화면이 쿵 울린다"""
        before = self.step
        self.step += d
        if self.kind == 'smart' and camera.visible(self.x - 200, self.x + 200):
            stride = self.size * STEP_SHAKE_STRIDE
            if int(self.step / stride) != int(before / stride):
                camera.shake(0.2, 11.0 if self.running else 8.0)

    def jolt(self):
        """손에 쥔 주인공이 버둥거려 쥔 손만 양옆으로 흔들린다 (hold 줄 1~4. 거인 몸·머리는 그대로)"""
        self.squirm_t = HOLD_SQUIRM
        self.squirm_n += 1

    def end_hold(self):
        """주인공을 놓았다 (빠져나갔거나 내던졌다)"""
        if self.state == 'hold':
            self.state = 'walk'
        self.grab_cd = HOLD_CD

    def lunger(self):
        """돌진으로 공격하는 거인인가 (마른 거인)"""
        return self.sh is SHEETS['thin'] and not self.boss

    def lunge_top(self):
        """돌진이 닿는 맨 위 높이: 크기만큼의 층까지 (3m 기행종은 서 있는 층부터 3층)"""
        return max(self.y + self.size * GRAB_HIGH, self.y + (self.k - 1 + GRAB_FLOOR_TOP) * LANE_GAP)

    def lunge_reach(self):
        """돌진이 닿는 앞쪽 거리: 나아가는 거리 + 팔 길이"""
        return LUNGE_DIST + self.size * 0.4 + self.size * GRAB_FRONT + GRAB_PAD

    def try_lunge(self):
        """쫓다가 붙었고 주인공이 앞쪽 손 닿는 높이에 있으면 멈춰 서서 돌진 준비"""
        p = play_mode.player
        if self.grab_cd > 0 or p.invuln > 0 or not self.chasing or not self.chase_close():
            return
        cx, cy = p.center()
        rel = (cx - self.x) * self.dir
        if 0 < rel < self.lunge_reach() and self.y <= cy < self.lunge_top():
            self.state, self.state_t = 'lunge_warn', LUNGE_WARN
            self.grabbed = False

    def in_lunge_zone(self, cx, cy):
        rel = (cx - self.x) * self.dir
        return -10 < rel < self.size * GRAB_FRONT + GRAB_PAD and self.y <= cy < self.lunge_top()

    def update_lunge(self, dt):
        if self.state == 'lunge_warn':
            if self.state_t <= 0:
                self.state, self.state_t = 'lunge', LUNGE_TIME
                self.play_strike_sound()
                effect.steam(self.x, self.y + 4, 2 + self.k, self.size * 0.1, (170, 160, 150), 14 + 5 * self.k)
            return
        if self.state == 'lunge':
            # 앞으로 확 나아간다. 벽·길 끝에서는 멈춘다
            step = (LUNGE_DIST + self.size * 0.4) / LUNGE_TIME * dt
            nx = self.x + self.dir * step
            stop = WALL_X + self.size * 0.14 + 6
            if (self.lane == 0 and nx <= stop) or not map_data.segment_at(self.lane, nx):
                nx = self.x
            self.x = nx
            self.step += step
            if not self.grabbed and self.in_lunge_zone(*play_mode.player.center()):
                self.grabbed = True
                play_mode.player.hurt(self.x, self.power())
            for a in play_mode.allies():
                if self.in_lunge_zone(*a.center()):
                    a.hurt(self.x)
            if self.state_t <= 0:
                self.state, self.state_t = 'lunge_end', LUNGE_END
            return
        if self.state_t <= 0:
            self.state = 'walk'
            self.grab_cd = LUNGE_CD

    def walk(self, dt):
        if self.rally_t > 0:                     # 포효나 등장 연출에서 정한 지점으로 질주한다
            self.rally_walk(dt)
            return
        speed = self.speed
        reach = False
        self.idle = False
        if self.update_chase(dt):
            # 주인공이 휘두르기가 닿지 않는 높은 층에 있으면 밑에 붙어 서서 등을 보이고 두 팔을 위로 뻗는다
            # (2m 거인은 1·2층까지 공격하고 3층부터 뻗는다. 그 그림이 있는 거인만)
            cx = play_mode.player.center()[0]
            r = REACH_R + self.size * 0.2 + (REACH_KEEP if self.reach_t >= 0 else 0.0)
            if self.can_reach():                 # 공격이 닿지 않으니 바로 밑까지 걸어가서 팔을 뻗는다
                if abs(cx - self.x) < r:
                    speed, reach = 0.0, True
            elif self.chase_close():
                speed = 0.0
            if self.guard is not None and abs(self.x - self.guard) > GUARD_LEASH and self.dir * (self.x - self.guard) > 0:
                speed = 0.0                      # 호위: 지키는 자리에서 너무 멀어지면 더 쫓지 않고 버틴다
        elif self.guard is not None:             # 호위: 주인공이 없으면 지키는 자리로 돌아가 선다 (벽으로 가지 않는다)
            dx = self.guard - self.x
            if abs(dx) < GUARD_STAND:
                speed, self.dir, self.idle = 0.0, -1, True
            else:
                self.dir = 1 if dx > 0 else -1
        elif self.kind == 'erratic':
            margin = GIANT_ZONE_CROSS_MARGIN
            near_boundary = zone_of(self.x - margin) != zone_of(self.x + margin)
            if not near_boundary:
                self.turn_t -= dt
            if not near_boundary and self.turn_t <= 0:
                if self.dir < 0 and random.random() < 0.5:
                    self.dir, self.turn_t = 1, random.uniform(0.8, 1.6)
                else:
                    self.dir, self.turn_t = -1, random.uniform(2.0, 4.0)
            speed *= 1.0 + 0.5 * max(0.0, math.sin(self.anim_t * 2.3))
        elif self.kind == 'climber':
            self.climb_cd -= dt
            if self.climb_cd <= 0 and self.lane < max_lane(self.k):
                self.climb_cd = random.uniform(3, 6)
                seg = map_data.segment_at(self.lane + 1, self.x)
                if seg and seg[0] + 40 < self.x < seg[1] - 80:
                    self.state = 'climb'
                    return
        elif self.kind == 'smart':
            if self.fem_attack(dt):
                return
        elif self.kind == 'melon':
            self.melon_cd -= dt
            if self.melon_start():
                return
        elif self.kind == 'thrower':
            self.throw_cd -= dt
            self.guard_cd -= dt
            p = play_mode.player
            self.dir = 1 if p.x > self.x else -1
            if not camera.in_shot():
                if self.guarding() or self.try_beast_sweep():
                    return
                if self.guard_cd <= 0:
                    self.guard_t = BEAST_GUARD_DUR
                    self.guard_cd = BEAST_GUARD_DUR + random.uniform(*BEAST_GUARD_GAP)
                    return
            throw_r = BEAST_THROW_R if self.planted else 800   # 판 끝에 선 짐승은 멀리까지 던진다 (멀리서 퍼붓던 바위를 이어받는다)
            if (self.throw_cd <= 0 and not camera.shots and 0 < self.x - p.x <= throw_r
                    and not self.player_in_grab_zone(GRAB_START)):
                self.throw_cd = BEAST_THROW_GAP
                self.state, self.state_t = 'throw', THROW_TIME
                self.grabbed = False
                return
        self.reach_t = max(0.0, self.reach_t) + dt if reach else -1.0
        if self.guarding():
            speed = 0.0                          # 목을 가리는 동안은 멈춰 선다 (가리는 그림은 선 자세라 걸으면 미끄러져 보인다)

        speed = self.update_run(dt, speed)
        if self.planted:                         # 제자리에서 방향만 바꾼다
            speed = 0.0
        next_x = self.x + self.dir * speed * dt
        if self.chasing and self.lane > 0 and self.player_in_grab_zone(GRAB_START):
            if not map_data.segment_at(self.lane, next_x):
                # 발판 끝에서 이미 손이 닿으면 아래로 떨어지기 전에 공격한다
                next_x, speed = self.x, 0.0
                self.running, self.idle = False, True
        right = map_data.world_right() - (MAP_W - FORTRESS_X)
        if next_x > right:
            next_x = right
            if self.chasing:
                self.running, self.idle = False, True
            else:
                self.dir = -1
        step = abs(next_x - self.x)
        self.x = next_x
        self.footstep(step)
        stop = WALL_X + self.size * 0.14 + 6
        if self.lane == 0 and self.x <= stop:
            self.x = stop
            self.state, self.state_t = 'wall', 0.0
            return
        if not map_data.segment_at(self.lane, self.x):
            self.off_edge()
            return
        if self.guarding() and self.kind != 'smart':
            return                               # 목을 다 가린 뒤에 공격한다
        if self.lunger():
            self.try_lunge()
        else:
            self.try_grab()
        if self.state == 'walk':
            self.try_swat()

    def update_run(self, dt, speed):
        """멀리 있으면 늘 달리고, 가까이에선 가끔 갑자기 질주한다. 달리는 속도를 돌려준다."""
        self.run_t = max(0.0, self.run_t - dt)
        self.run_cd -= dt
        if self.run_cd <= 0:
            self.run_t = random.uniform(1.2, 2.6)
            self.run_cd = self.run_t + (random.uniform(1.5, 4.0) if self.kind == 'erratic' else random.uniform(3.0, 8.0))
        far = abs(play_mode.player.x - self.x) > RUN_FAR
        was = self.running
        chase = self.chasing and speed > 0
        self.running = self.kind not in NO_RUN and not self.guarding() and speed > 0 and (far or self.run_t > 0 or chase)
        if not self.running:
            return speed
        # 땅을 박차는 발걸음마다 흙먼지
        if int(self.step / (18 * self.k ** 0.5)) % 3 == 0 and camera.visible(self.x - 60, self.x + 60) and                 int((self.step - speed * dt * self.run_pace) / (18 * self.k ** 0.5)) % 3 != 0:
            effect.steam(self.x, self.y + 4, 1 + self.k // 2, self.size * 0.06, (170, 160, 150), 10 + 4 * self.k)
        if not was:
            self.step = 0.0
        return speed * self.run_pace

    def off_edge(self):
        """길 끝에 왔다. 같은 층 다음 길이 가까우면 대개 건너뛰고, 아니면 아래층으로 떨어진다
        (모두 떨어지면 거인이 1층에만 몰린다)"""
        self.lane, lane = None, self.lane
        self.vy, self.leap_vx = 0.0, 0.0
        segs = [s for s in map_data.lanes[lane] if (s[0] - self.x) * self.dir > 0 or (s[1] - self.x) * self.dir > 0]
        if self.dir < 0:
            nxt = max((s for s in segs if s[1] < self.x), key=lambda s: s[1], default=None)
            gap = self.x - nxt[1] if nxt else None
        else:
            nxt = min((s for s in segs if s[0] > self.x), key=lambda s: s[0], default=None)
            gap = nxt[0] - self.x if nxt else None
        if gap is not None and gap <= GIANT_LEAP_GAP and (self.rally_t > 0 or random.random() < GIANT_LEAP_RATE):
            self.vy = 460.0                                  # 성큼 뛰어 같은 층 다음 길로
            self.leap_vx = (gap + 50) / (2 * self.vy / GRAVITY)

    def fall(self, dt):
        self.vy -= GRAVITY * dt
        y_prev = self.y
        self.y += self.vy * dt
        self.x += self.dir * (getattr(self, 'leap_vx', 0.0) or self.speed * 0.5) * dt
        lane = map_data.landing_lane(self.x, y_prev, self.y)
        if lane is not None:
            self.y, self.lane, self.vy, self.leap_vx = LANE_Y[lane], lane, 0.0, 0.0
            effect.steam(self.x, self.y, 2 + self.k, self.size * 0.15, (170, 160, 150), 16 + 6 * self.k)
            camera.shake(0.08 * self.k)

    def player_in_grab_zone(self, front, extra=0.0):
        return self.in_grab_zone(*play_mode.player.center(), front, extra)

    def try_beast_sweep(self):
        p = play_mode.player
        px, py = p.center()
        reach, low, high = self.grab_zone(GRAB_START)
        if self.grab_cd > 0 or p.dead or not (abs(px - self.x) < reach and low < py < high):
            return False
        self.dir = 1 if px > self.x else -1
        self.start_grab()
        return True

    def grab_zone(self, front, extra=0.0):
        """휘두르기가 닿는 범위: (앞쪽 거리, 아래 높이, 위 높이).
        보통은 발밑부터 키의 GRAB_HIGH 까지 (목 높이는 안전하다).
        붙잡는 거인은 손이 짧은 대신 얼굴 높이까지 닿고, 손을 뻗기 시작하면 노린 층 한 칸만 잡는다"""
        if self.kind == 'smart':                 # 여성형 거인 돌려차기: 멀리, 높이까지 쓸어 낸다
            return self.size * KICK_FRONT + GRAB_PAD + extra, self.y, self.y + self.size * KICK_HIGH
        if self.kind == 'thrower':
            return self.size * front + GRAB_PAD + extra, self.y, self.y + self.size * BEAST_SWEEP_HIGH
        if not self.holder():
            high = self.y + self.size * GRAB_HIGH
            if not self.boss:                    # 크기만큼의 층을 공격한다: 2m 거인은 서 있는 층과 그 위 층까지
                high = max(high, self.y + (self.k - 1 + GRAB_FLOOR_TOP) * LANE_GAP)
            return self.size * front + GRAB_PAD + extra, self.y, high
        reach = self.size * min(front, HOLD_FRONT) + GRAB_PAD + extra
        if self.state == 'grab' and self.grab_row in GRAB_ROWS:
            low = LANE_Y[self.grab_floor]
            return reach, low, min(low + LANE_GAP, self.y + self.size * HOLD_HIGH)
        return reach, self.y, self.y + self.size * HOLD_HIGH

    def in_grab_zone(self, cx, cy, front, extra=0.0):
        rel = (cx - self.x) * self.dir
        reach, low, high = self.grab_zone(front, extra)
        return 0 < rel < reach and low < cy < high

    def try_grab(self):
        p = play_mode.player
        if self.grab_cd > 0 or p.invuln > 0 or self.notice < self.react:   # 아직 알아차리지 못했다
            return
        if self.player_in_grab_zone(GRAB_START):
            self.start_grab()

    def start_grab(self):
        """손을 뻗기 시작한다. 붙잡는 거인은 주인공이 있는 층에 맞춰 발이 있는 층 / 그 위 층 / 얼굴 층으로 뻗는다"""
        duration = GRAB_HIT_AT + HOLD_WINDUP if self.holder() else GRAB_TIME
        self.grab_total = BEAST_SWEEP_TIME if self.kind == 'thrower' else duration + GIANT_ATTACK_WARNING_EXTRA
        self.state, self.state_t = 'grab', self.grab_total
        self.grabbed = False
        if self.holder():
            self.grab_floor = play_mode.player.floor()                       # 노린 층 (그 층 한 칸만 잡는다)
            rel = (LANE_Y[self.grab_floor] - self.y) / self.size             # 주인공 층이 키의 어디쯤인가
            self.grab_row = GRAB_ROWS[0 if rel < 0.2 else (1 if rel < 0.6 else 2)]   # 발치 / 허리 / 얼굴 높이

    def play_strike_sound(self):
        kind = 'eyes' if self.kind == 'normal' and self.sh is SHEETS['eyes'] else self.kind
        name = GIANT_STRIKE_SFX.get(kind, 'giant_attack')
        if name:                                  # None 이면 소리를 내지 않는다
            sound.sfx_at(name, self.x)

    def swat_r(self):
        """목 뒤 후려치기가 닿는 반지름 (목덜미 중심)"""
        return 46 + self.size * 0.06

    def player_near_nape(self, scale=1.0):
        px, py = play_mode.player.center()
        nx, ny = self.nape()
        return math.hypot(px - nx, py - ny) < self.swat_r() * scale

    def start_swat(self, warn):
        self.state, self.state_t = 'swat', warn + SWAT_SWING
        self.swat_warn = warn
        self.grabbed = False

    def try_swat(self):
        """목덜미 근처에 머무는 주인공을 손바닥으로 후려친다 (보스는 아직 안 쓴다)"""
        if self.boss or self.swat_cd > 0 or play_mode.player.invuln > 0 or self.since_hit > SWAT_MEMORY:
            return
        if self.player_near_nape(1.3):
            self.start_swat(SWAT_WARN)

    def update_swat(self):
        """손을 올리고(swat_warn) → 휘두르기 시작할 때 한 번 판정 → 끝까지 휘두른 뒤 걷기로"""
        if not self.grabbed and self.state_t <= SWAT_SWING:
            self.grabbed = True
            self.play_strike_sound()
            if self.player_near_nape():
                play_mode.player.hurt(self.x, self.power())
        if self.state_t <= 0:
            self.state = 'walk'
            self.swat_cd = random.uniform(*SWAT_CD)

    def kick_fx(self):
        """여성형 거인 돌려차기: 찬 쪽 땅에서 흙먼지가 넓게 일어나고 화면이 크게 흔들린다"""
        reach, low, high = self.grab_zone(GRAB_FRONT)
        # 다리가 휘두른 부채꼴을 따라 큰 흙먼지가 일어나고, 바닥 쪽은 범위 밖까지 길게 번진다 (가장자리가 들쭉날쭉하게)
        dust = ((168, 152, 128), (150, 136, 114), (186, 172, 150))
        hx, hy = self.x, self.y + self.size * 0.42          # 엉덩이를 축으로 다리가 돈다
        for i in range(9):
            a = math.radians(random.uniform(-70, 25))
            r = reach * random.uniform(0.45, 1.0)
            effect.add(effect.Puff(hx + self.dir * math.cos(a) * r, hy + math.sin(a) * r,
                                   random.choice(dust), random.uniform(180, 360), random.uniform(1.4, 2.2),
                                   self.dir * random.uniform(60, 160), random.uniform(10, 60), 0.75))
        for i in range(8):                       # 땅을 쓸며 앞으로 번지는 낮은 먼지
            effect.add(effect.Puff(self.x + self.dir * reach * random.uniform(0.2, 1.35), low + random.uniform(-10, 50),
                                   random.choice(dust), random.uniform(160, 300), random.uniform(1.6, 2.6),
                                   self.dir * random.uniform(80, 220), random.uniform(20, 70), 0.8))
        camera.shake(0.55, 18.0)

    def update_grab(self):
        if not self.grabbed and self.state_t < GRAB_HIT_AT:
            self.grabbed = True
            self.play_strike_sound()
            if self.kind == 'smart':
                self.kick_fx()
            elif self.kind == 'thrower':
                # 내려찍은 손이 땅을 때린다: 크게 흔들리고 손 앞에서 흙먼지가 터진다
                hand = self.x + self.dir * self.size * 0.34
                camera.shake(0.5, 22.0)
                effect.wind(hand, self.y + self.size * 0.12, self.dir, 5)
                for _ in range(10):
                    effect.add(effect.Puff(hand + random.uniform(-60, 120) * self.dir, self.y + random.uniform(0, 40),
                                           random.choice(((122, 104, 84), (146, 128, 104), (98, 86, 72))),
                                           random.uniform(140, 260), random.uniform(0.9, 1.5),
                                           self.dir * random.uniform(60, 260), random.uniform(30, 120), 0.8))
            if self.player_in_grab_zone(GRAB_FRONT, 20):
                if self.holder() and play_mode.player.grab_by(self):
                    self.state, self.state_t = 'hold', HOLD_TIME
                    return
                damage_scale = FEM_KICK_DAMAGE_SCALE if self.kind == 'smart' else 1.0
                play_mode.player.hurt(self.x, self.power(), damage_scale=damage_scale)
            for a in play_mode.allies():
                if self.in_grab_zone(*a.center(), GRAB_FRONT, 20):
                    a.hurt(self.x)
        if self.state_t <= 0:
            self.state = 'walk'
            self.grab_cd = GRAB_CD

    def power(self):
        """주인공에게 주는 피해 세기. 5m 이상(금발·보스)이면 2, 2m·3m 는 1"""
        return 2 if self.k >= 4 or self.boss or self.mid else 1

    def throw_rock(self):
        hx, hy = self.x - self.size * 0.1, self.y + self.size * 1.05
        sound.sfx_at('beast_rock_throw', self.x)
        cinematic = self.throw_target is not None
        target = None if cinematic else rock_target(play_mode.player)
        tx = self.throw_target[0] if cinematic else target.x
        count = CUT_ROCK_COUNT if cinematic else BEAST_ROCKS_PER_THROW
        for i in range(count):         # 첫 바위는 노린 자리, 나머지는 그 둘레에 흩뿌린다
            ox = 0.0 if i == 0 else random.uniform(-ROCK_SPREAD, ROCK_SPREAD)
            x = max(WALL_X, min(map_data.world_right(), tx + ox))
            preferred = None if i > 0 else (0 if cinematic else target.floor())
            lane = rock_landing_lane(x, preferred)
            ly = LANE_Y[lane]
            sx, sy = hx + random.uniform(-0.04, 0.04) * self.size, hy + random.uniform(-0.04, 0.04) * self.size
            if cinematic:    # 등장 연출: 첫 바위를 카메라가 따라간다
                T, top = self.throw_glide
                glide = (T, top) if i == 0 else (T * random.uniform(0.94, 1.06), top * random.uniform(0.8, 1.1))
                size = BEAST_CUT_ROCK_SIZE if i == 0 else BEAST_CUT_ROCK_SIZE * random.uniform(0.75, 1.1)
                r = Rock(sx, sy, x, ly, ground_only=True, size=size, glide=glide)
                r.lead = i == 0
            else:
                r = Rock(sx, sy, x, ly, size=BEAST_ROCK_SIZE, lane=lane,
                         flight=random.uniform(0.85, 1.25), hit_allies=True)
            game_world.add_object(r, LAYER_PROJECTILE)

    def steam_zone(self):
        low = COLOSSAL_STEAM_SPLIT if self.steam_pattern == 'upper' else 0.0
        high = COLOSSAL_STEAM_SPLIT if self.steam_pattern == 'lower' else LANE_Y[-1] + LANE_GAP
        return self.x - COLOSSAL_STEAM_R, low, self.x + COLOSSAL_STEAM_R, high

    def colossal_wear(self):
        return max(0.0, min(1.0, (self.max_hp - self.hp) / self.max_hp))

    def emit_steam(self, low, high):
        """온몸에서 김을 사방(360도)으로 뿜는다. 높이는 표시된 구역 쪽에 몰리지만 경계에서 자르지 않고
        반대쪽으로도 옅게 번진다. 일부는 화면 쪽으로 뿜어져 몸 위에서 크게 부풀며 다가온다."""
        body_top = self.y + self.size * 0.92
        for i in range(COLOSSAL_STEAM_PUFFS):
            bottom, top = low, high
            if self.steam_pattern == 'both':
                if i % 2 == 0:
                    top = COLOSSAL_STEAM_SPLIT
                else:
                    bottom = COLOSSAL_STEAM_SPLIT
            mid, half = (bottom + top) / 2, (top - bottom) / 2
            y = max(self.y, min(body_top, random.gauss(mid, half * 0.75)))   # 가운데에 몰리고 경계 너머로 번진다
            x = self.x + random.uniform(-0.14, 0.14) * self.size
            if random.random() < COLOSSAL_STEAM_FRONT:
                # 화면 쪽으로: 거의 제자리에서 빠르게 크게 부푼다
                effect.add(effect.Puff(x, y, (242, 238, 234), random.uniform(260, 480), random.uniform(0.9, 1.4),
                                       random.uniform(-80, 80), random.uniform(20, 110), 0.88, grow=2.6))
                continue
            ang = random.uniform(0, 2 * math.pi)                 # 사방으로 (옆으로 조금 더 멀리)
            speed = random.uniform(240, 680)
            effect.add(effect.Puff(x, y, (240, 236, 232), random.uniform(280, 650), random.uniform(1.2, 2.0),
                                   math.cos(ang) * speed * 1.15, math.sin(ang) * speed * 0.7 + 90, 0.86))

    def steam_reach(self):
        """뿜기 시작한 뒤 증기 앞머리가 몸 가운데에서 퍼져 나온 거리 (위험 구역 끝까지)."""
        if not self.steam_active():
            return 0.0
        since = COLOSSAL_STEAM_ON - self.steam_cycle
        return min(COLOSSAL_STEAM_R, self.size * 0.08 + COLOSSAL_STEAM_SPREAD * since)

    def steam_active(self):
        return self.steaming and self.kneel_t <= 0 and self.steam_cycle <= COLOSSAL_STEAM_ON

    def march(self, dt):
        """증기를 뿜든 말든 우리 벽을 향해 앞으로만 걷는다. 벽에 닿으면 벽을 부순다."""
        stop = WALL_X + COLOSSAL_WALL_REACH
        self.march_speed = COLOSSAL_SPEED
        self.marching = False
        if self.breached or play_mode.demo.ON:   # 시연은 서 있는 초대형의 계단을 오른다
            return
        self.dir = -1
        step = min(self.march_speed * dt, self.x - stop)
        if step > 0:
            self.marching = True
            before = self.step
            self.x -= step
            self.step += step
            play_mode.background.burn_behind(self.x + COLOSSAL_FIRE_BEHIND)
            stride = sum(COLOSSAL_WALK_FEET) * self.size / self.sh.h / 2   # 한 걸음마다 땅이 울린다
            if int(self.step / stride) != int(before / stride):
                foot = self.x + random.uniform(-0.12, 0.12) * self.size
                if camera.visible(foot - 400, foot + 400):
                    camera.shake(0.35, 9)
                    sound.sfx('colossal_step')
                effect.steam(foot, self.y + 10, 6, 140, (150, 138, 124), 90)
            return
        self.breached = True
        wall = play_mode.wall
        wall.hp = 0
        wall.hit_t = 0.0
        camera.shake(1.4, 28)
        sound.sfx('colossal_wall_break')
        for _ in range(24):
            effect.steam(WALL_X + random.uniform(-80, 60), random.uniform(0, WALL_HEIGHT), 2, 90, (150, 140, 130), 120)
        play_mode.hud.show_message('초대형 거인이 우리 벽을 부쉈다', 3.0)

    def colossal(self, dt):
        """일정량의 체력을 잃으면 아래·위·전체 중 하나에 증기를 분출한다."""
        if camera.in_shot():
            return
        self.march(dt)
        was_warning = self.steam_cycle > COLOSSAL_STEAM_ON
        self.steam_cycle = max(0.0, self.steam_cycle - dt)
        if self.steam_cycle == 0:
            health_step = math.floor(self.colossal_wear() / COLOSSAL_STEAM_HP_STEP + 1e-9)
            if self.steaming:
                self.steaming = False
                self.steam_cycle = COLOSSAL_STEAM_OFF
            elif self.alive() and self.kneel_t <= 0 and health_step > self.steam_health_step:
                # 한 타격이나 휴지 시간 동안 여러 칸을 넘기면 예고 한 번으로 묶는다.
                self.steam_health_step = health_step
                self.steaming = True
                if not self.steam_patterns:
                    self.steam_patterns.extend(COLOSSAL_STEAM_PATTERNS)
                    random.shuffle(self.steam_patterns)
                self.steam_pattern = self.steam_patterns.pop()
                self.steam_cycle = COLOSSAL_STEAM_ON + COLOSSAL_STEAM_WARN
                camera.shake(0.6, 8)
        self.steam_t -= dt
        if self.steam_active():
            left, low, right, high = self.steam_zone()
            if was_warning and camera.visible(left, right):
                sound.sfx('colossal_steam')
            if self.steam_t <= 0:
                self.steam_t = COLOSSAL_STEAM_EVERY
                self.emit_steam(low, high)
            if abs(play_mode.player.x - self.x) < COLOSSAL_STEAM_R and random.random() < dt * 4:
                camera.shake(0.1, 3)
            p = play_mode.player
            px, py = p.center()
            if abs(px - self.x) <= self.steam_reach() and low <= py < high:   # 퍼져 나온 증기에 닿았을 때만
                p.hurt(self.x, 1)
        elif self.steam_t <= 0:
            self.steam_t = 0.4                  # 멈춘 동안에도 몸에서 옅은 김이 조금 오른다
            effect.steam(self.x + random.uniform(-0.15, 0.15) * self.size,
                         self.y + self.size * random.uniform(0.4, 0.9), 1, 30, (220, 214, 208), 60)

    # ------------------------------------------------ 그리기
    def draw_danger(self):
        """곧 공격이 들어올 자리를 빨갛게 칠한다. 들어올 때가 가까울수록 진해진다."""
        if self.kind == 'colossal' and self.alive() and self.steaming and self.kneel_t <= 0 and not camera.in_shot():
            left, low, right, high = self.steam_zone()
            sx1, sy1 = camera.to_screen(left, low)
            sx2, sy2 = camera.to_screen(right, high)
            if self.steam_active():
                a = 26                           # 뿜는 중: 옅게 남는다 (피해는 퍼져 나온 증기에 닿을 때만)
            else:
                # 예고: 뿜을 때가 가까울수록 점점 빠르게 깜빡인다
                waited = COLOSSAL_STEAM_WARN - (self.steam_cycle - COLOSSAL_STEAM_ON)
                phase = COLOSSAL_STEAM_BLINK * waited * waited
                a = 22 + 70 * (0.5 + 0.5 * math.cos(2 * math.pi * phase))
            render.rect(sx1, sy1, sx2, sy2, DANGER, a)
            render.line(sx1, sy1, sx1, sy2, DANGER, 220)
            if self.steam_pattern != 'lower':
                render.line(sx1, sy1, sx2, sy1, DANGER, 180)
            if self.steam_pattern != 'upper':
                render.line(sx1, sy2, sx2, sy2, DANGER, 180)
        if self.state == 'lunge_warn' and self.alive() and self.kneel_t <= 0:
            # 돌진: 앞으로 덮칠 길 전체 (발밑 ~ 키의 GRAB_HIGH)
            k = min(1.0, 1 - self.state_t / LUNGE_WARN)
            x1, x2 = sorted((self.x, self.x + self.dir * self.lunge_reach()))
            sx1, sy1 = camera.to_screen(x1, self.y)
            sx2, sy2 = camera.to_screen(x2, self.lunge_top())
            render.rect(sx1, sy1, sx2, sy2, DANGER, 65 + 65 * k)
            fill = (sx2 - sx1) * k
            if self.dir < 0:
                render.rect(sx1, sy1, sx1 + fill, sy1 + 4, DANGER, 230)
            else:
                render.rect(sx2 - fill, sy1, sx2, sy1 + 4, DANGER, 230)
        if self.state == 'slam' and FEM_SLAM_TIME - self.state_t < FEM_SLAM_FRAMES[FEM_SLAM_ACTIVE[0]]:
            x1, low, x2, high = self.slam_bounds(self.slam_fists())
            sx1, sy1 = camera.to_screen(x1, low)
            sx2, sy2 = camera.to_screen(x2, high)
            k = (FEM_SLAM_TIME - self.state_t) / FEM_SLAM_FRAMES[FEM_SLAM_ACTIVE[0]]
            render.rect(sx1, sy1, sx2, sy2, DANGER, 42 + 60 * k)
            render.line(sx1, sy2, sx2, sy2, DANGER, 220)
            y = sy2 - (sy2 - sy1) * k
            render.rect(sx1, y - 3, sx2, y, DANGER, 210)
        if self.state == 'grab' and not self.grabbed:
            # 휘두르기: 손이 닿는 앞쪽, 발밑부터 키의 GRAB_HIGH 높이 (in_grab_zone 과 같은 범위)
            k = min(1.0, (self.grab_total - self.state_t) / (self.grab_total - GRAB_HIT_AT))
            reach, low, high = self.grab_zone(GRAB_FRONT, 20)
            x1, x2 = sorted((self.x, self.x + self.dir * reach))
            sx1, sy1 = camera.to_screen(x1, low)
            sx2, sy2 = camera.to_screen(x2, high)
            render.rect(sx1, sy1, sx2, sy2, DANGER, 65 + 65 * k)
            # 손끝 쪽에서 몸 쪽으로 차오르는 띠: 다 차면 잡힌다
            fill = (sx2 - sx1) * k
            if self.dir < 0:
                render.rect(sx1, sy1, sx1 + fill, sy1 + 4, DANGER, 230)
            else:
                render.rect(sx2 - fill, sy1, sx2, sy1 + 4, DANGER, 230)
        if self.state == 'inhale' and self.alive() and self.kneel_t <= 0:
            # 수박씨가 날아갈 층: 입 앞쪽으로 그 층 한 줄 전체
            k = min(1.0, 1 - self.state_t / MELON_INHALE)
            mx, my = self.mouth()
            low = LANE_Y[self.melon_floor]
            x1, x2 = sorted((mx, mx + self.dir * Seed.RANGE))
            sx1, sy1 = camera.to_screen(x1, low)
            sx2, sy2 = camera.to_screen(x2, low + 60)
            render.rect(sx1, sy1, sx2, sy2, DANGER, 30 + 80 * k)
            fill = (sx2 - sx1) * k
            if self.dir < 0:
                render.rect(sx2 - fill, sy1, sx2, sy1 + 4, DANGER, 230)
            else:
                render.rect(sx1, sy1, sx1 + fill, sy1 + 4, DANGER, 230)
            # 공기를 빨아들이는 바람줄: 앞쪽에서 입으로 모여든다
            msx, msy = camera.to_screen(mx, my)
            for i in range(7):
                ph = (self.anim_t * 2.2 + i / 7) % 1.0
                ang = (i / 6 - 0.5) * 1.6
                d = 30 + 150 * (1 - ph)
                x0 = msx + self.dir * d * math.cos(ang)
                y0 = msy + d * math.sin(ang)
                ux, uy = (msx - x0) / d, (msy - y0) / d
                render.line(x0, y0, x0 + ux * 22, y0 + uy * 22, (235, 240, 245), 200 * ph)

    def draw_body(self):
        """몸은 길보다 뒤에 그린다 (큰 거인이 여러 층에 걸쳐 서 있으므로)"""
        if not camera.visible(self.x - self.size * 0.5, self.x + self.size * 0.5):
            return
        row, fr = self.frame()
        r = self.sh.rows.index(row)
        if self.armor > 0:
            img, skin = self.sheet_armor, zone_color(self.x, 'skin')
        else:
            # 기본 거인은 원본 그림 색 그대로 그린다 (구간 피부색을 곱하지 않음). 거대 거인만 붉게
            img, skin = self.sheet, (255, 255, 255)
            if self.kind == 'colossal' and self.sh is not SHEETS['colossal2']:
                skin = (255, 199, 178)
        alpha = 1.0
        if self.state == 'dead' and self.state_t > DEAD_FADE[0]:
            alpha = max(0.0, 1 - (self.state_t - DEAD_FADE[0]) / (DEAD_FADE[1] - DEAD_FADE[0]))
        if self.flash_t > 0:
            skin = (255, 255, 255)
            if self.armor <= 0:
                img = self.sheet_flash
        render.tint(img, skin, alpha)
        sx, sy = camera.to_screen(self.x, self.y)
        if self.flinch_t > 0:
            sx += self.flinch_px * (self.flinch_t / GIANT_FLINCH_TIME) ** 2   # 확 밀렸다가 돌아온다
        if img is self.sheet_armor:
            # 갑옷 시트는 줄 구성과 프레임 수, 칸 크기가 달라서 따로 맞춘다
            m = ARMOR_META
            n = ARMOR_FRAMES[row]
            fr = min(n - 1, fr * n // self.sh.frames[row])
            r, nrows, cpx, cell = ARMOR_ROWS.index(row), len(ARMOR_ROWS), m['cell_px'], m['cell']
            scale = self.size / m['height']
        else:
            sh = self.sh
            m, nrows, cpx, cell, scale = sh.meta, len(sh.rows), sh.cell_px, sh.cell, self.scale
        w = cell * scale
        lift, sq = self.melon_pose()
        if row == 'death':
            lift -= self.collapse_sink()
        img.clip_composite_draw(fr * cpx, (nrows - 1 - r) * cpx, cpx, cpx, 0,
                                'h' if self.dir > 0 else '', sx, sy + lift + (cell / 2 - m['base']) * scale * sq, w, w * sq)
        render.untint(img)

    def draw(self):
        """거인 위에 덧그리는 것 (공격 경고, 위험 범위, 갑옷·체력 막대). 길 앞에 그린다."""
        if not self.alive() or not camera.visible(self.x - self.size * 0.5, self.x + self.size * 0.5):
            return
        sx, sy = camera.to_screen(self.x, self.y)
        nx, ny = self.nape()
        nsx, nsy = camera.to_screen(nx, ny)
        # 목덜미 약점 표시(빨간 점·고리)는 그리지 않는다: 목덜미는 그림만 보고 노린다

        self.draw_danger()
        if self.state == 'swing':
            self.draw_swing()

        # 손을 뻗는 중: 곧 잡힌다는 경고
        if self.state == 'grab' and not self.grabbed:
            a = 0.6 + 0.4 * math.sin(self.anim_t * 30)
            render.threat_mark(nsx, nsy + 44, 30, a)

        if self.max_armor > 0 and self.armor > 0:
            for i in range(self.armor):
                render.rect(nsx - self.armor * 6 + i * 12, nsy + 22, nsx - self.armor * 6 + i * 12 + 9,
                            nsy + 27, (220, 180, 130), 230)
        if not self.boss and self.hp < self.max_hp:
            k = max(0.0, self.hp / self.max_hp)
            render.rect(nsx - 16, nsy + 14, nsx + 16, nsy + 17, (0, 0, 0), 140)
            render.rect(nsx - 16, nsy + 14, nsx - 16 + 32 * k, nsy + 17, (230, 90, 70), 220)
