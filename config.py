SCREEN_W, SCREEN_H = 1280, 720

# 맵: 구간들 (이야기 흐름 순서), 왼쪽 끝은 우리 벽, 오른쪽 끝은 적 요새
MAP_LEN = 36000              # 맵 전체 길이 (구간 수와 상관없이 같다)
# 길 6줄 (윗면 y)
FLOORS = 6
TOP_FLOOR = FLOORS - 1
LANE_BASE = 27               # 맨 아래 길 높이: 바닥에 높이를 덜 쓰고 층 간격을 넓힌다
LANE_GAP = 115               # 층 간격. 맨 위층 위도 이만큼 남는다 (27 + 115 × 6 = 717)
LANE_Y = [LANE_BASE + LANE_GAP * i for i in range(FLOORS)]
GROUND_FILL = (40, 56, 40)      # 맨 아래 땅 그림 밑을 채우는 색 (땅 그림 맨 아래 짙은 풀색)
GIANT_NAPE_H = {2: 150, 3: 267}   # 크기(m)별 발에서 목덜미까지 높이: 기본·왕눈이 2m, 기행종 3m (1m 는 화면에서 약 100px)
BOSS_NAPE_H = {'smart': 505, 'grin': 396}   # 키를 따로 정한 거인의 목덜미 높이. 여성형 거인(6m)은 5층 바로 위, 금발 거인(5m)은 4층 근처
ANCHOR_H = 101               # 길에서 와이어 거는 점까지 높이 (가장 높게)
ANCHOR_LOW = 30              # 가장 낮게. 이 사이에서 클릭한 높이에 건다

GRAVITY = 1500.0

HERO_HEIGHT = 61              # 주인공이 서 있을 때 화면에서의 키 (px)
HERO_STRIDE = 150.0           # 달리기 그림 한 바퀴(두 걸음)에 나아가는 거리: 발 움직임이 실제 속도와 맞는다
HERO_TURN_TIME = 0.3          # 느리게 달리다 방향을 바꿀 때 달리면서 앞모습을 지나 도는 시간 (초)
HERO_JOG = 70.0               # 가장 느린 달리기 속도: 주인공은 서 있지 않고, 목표 바로 앞까지 천천히 달린다
HERO_CURVE_SPEED = 230.0      # 이 속도 이상으로 달리다 반대로 꺾으면 멈추지 않고 커브를 돈다 (아래면 HERO_TURN_TIME 의 일반 턴)
HERO_CURVE_TIME = 0.62        # 커브 한 번에 걸리는 시간 (초): 감속하며 들어가 돌고 빠져나오기까지
HERO_CURVE_MIN = 0.42         # 커브 한가운데의 실제 달리는 속력 (들어올 때 속력에 대한 비율)
HERO_CURVE_EXIT = 0.62        # 커브를 빠져나오는 순간의 속력 비율. 여기서 다시 가속한다
HERO_CURVE_RECOVER = 0.4      # 빠져나온 뒤 천천히 가속하는 시간 (초)
HERO_CURVE_ACCEL = 620.0      # 그동안의 가속도 (평소 1700)
HERO_CURVE_LEAN = 0.22        # 커브 안쪽으로 몸을 기울이는 각도 (라디안)
HERO_CURVE_DEPTH = 0.16       # 커브 한가운데서 화면 쪽으로 다가오며 커 보이는 정도
HERO_CURVE_DROP = 7.0         # 화면 쪽으로 다가오며 아래로 내려오는 높이 (px)
HERO_SLASH_TIME = 0.34        # 칼을 휘두르는 시간 (초)
HERO_SLASH_HIT = 0.3          # 그중 칼이 닿아 피해가 들어가는 시점 (0~1)
HERO_HIT_SLASH_TIME = 0.55    # 땅에서 맞출 거인이 있을 때: 앞으로 도약해 베고 착지해 달려 나가기까지 (초)
HERO_HIT_SLASH_HIT = 0.3      # 그중 칼이 닿는 시점 (0~1). 도약하며 칼을 뻗는 7장은 이 안에 빠르게 지나간다
HERO_LEAP_SPEED = 360.0       # 도약하는 동안 앞으로 나아가는 속도 (달리던 속도가 더 빠르면 그대로)
HERO_LEAP_LIFT = 6.0         # 그림 속 도약에 더해 몸을 띄우는 높이 (px)
# 맞췄을 때의 타격감 (헛스윙이면 아무것도 안 한다)
HERO_IMPACT_TIME = 0.14       # 도약 베기 뒤 착지해 버티는 동안 느려지는 시간 (초). 끝나면 다시 가속한다
HERO_IMPACT_SLOW = 0.6        # 그동안 달리는 속도 배율
HITSTOP_BODY = 0.055          # 몸통을 베었을 때 멈칫하는 시간 (목덜미는 play_mode.neck_juice)
GIANT_FLINCH_TIME = 0.18      # 맞은 거인이 움찔하는 시간
GIANT_FLINCH = 0.03           # 움찔하며 밀리는 거리: 키에 대한 비율 (목덜미는 두 배)
HERO_WIRE_SLASH_TIME = 0.46   # 와이어로 날며 크게 베는 시간 (초)
HERO_WIRE_SLASH_HIT = 0.3     # 그중 칼을 내리치는 시점 (0~1). 앞쪽 젖히는 동작은 빠르게 지나간다
HERO_WIRE_SLASH_DASH = 1.45   # 내리치는 순간 앞으로 튀어 나가는 속도 배율
HERO_WIRE_WINDUP = 0.13       # 땅에서 와이어를 걸 때 웅크리는 시간 (이 동안 와이어가 날아간다)
HERO_WIRE_SPRING = 0.11       # 웅크렸다 튀어 오르는 그림 시간
WIRE_REPICK = 1.0             # 와이어를 건 나무는 이 시간(초) 안에 다시 고르면 건너뛰고 다음으로 가까운 나무에 건다
# 붙잡기 (금발 거인만): 휘두른 손에 맞으면 손에 쥐인다. 스페이스바 연타로 빠져나온다
HOLD_PRESSES = 10             # 빠져나오는 데 눌러야 하는 횟수
HOLD_TIME = 2.0               # 이 시간(초) 안에 못 빠져나오면 꽉 쥐여 피해를 입는다 (초당 5번)
HOLD_HERO_DY = 25            # 잡혔을 때 주먹 가운데에서 주인공 발까지 아래로 (px). 풀려날 때 이 자리에서 떨어져 나온다
HOLD_DMG = 0.25               # 그때 깎이는 체력: 최대 체력에 대한 비율
HOLD_INVULN = 1.2             # 빠져나온 뒤 / 내던져진 뒤 무적 시간
HOLD_CD = 4.0                 # 놓아준 뒤 다시 휘두르기까지 (초)
HOLD_HAND = (0.28, 0.50)      # 손에 쥔 주인공 위치: 거인 앞쪽으로 키의 28%, 높이는 키의 50%
STEER_MARK_TIME = 0.6         # 클릭한 기준점에 고리를 보여 주는 시간 (초)
STEER_DEAD = 20               # 마우스가 기준점에서 이만큼(px) 안이면 보던 방향으로 계속 달린다
STEER_CRUISE = 0.6            # 그때 달리는 속도: 최고 속도에 대한 비율
STEER_FOLLOW = 0.5            # 기준점이 마우스를 뒤따라오는 시간 (초): 방향은 '최근에 마우스를 어느 쪽으로 끌었나'로 정해진다
STEER_FLIP = 40               # 반대 방향으로 꺾으려면 이만큼(px) 넘게 끌어야 한다 (가던 방향 유지는 STEER_DEAD 면 된다)
STEER_NEAR = 2.0              # 거인이 벨 수 있는 거리의 이 배 안에 있으면 '싸우는 중': 방향 전환을 빠르게
STEER_FLIP_NEAR = 25          # 싸우는 중 반대로 꺾는 문턱 (px). 버티는 시간 없이 바로 꺾는다
HERO_CURVE_TIME_NEAR = 0.3    # 싸우는 중 급회전 시간 (초): 큰 커브 대신 짧게 돈다
STEER_HOLD = 0.1              # 반대쪽으로 이 시간(초) 넘게 끌려 있어야 꺾는다 (휙 흔들었다 돌아오는 떨림은 무시)
HERO_FALL_GRAVITY = 1.4       # 떨어질 때 중력 배율 (묵직하게)
HERO_FALL_MAX = 1200.0        # 떨어지는 최대 속도
HERO_LAND_SPEED = 330.0       # 이 속도 이상으로 떨어지면 세게 착지한다

MUTE = False                  # True 면 배경 음악과 효과음을 모두 끈다
CAMERA_TEST = True            # 카메라 시험 키: - 뒤로 빼기, = 당기기, 0 되돌리기, C 연출 (짐승 거인 등장처럼)
BGM_VOLUME = 80               # 배경 음악 크기 (0~128)
# 효과음 크기 (0~128). 여기 없는 소리는 default
# 구간에서 쓰러졌을 때의 엔딩 {구간 번호(0부터): 띄울 문장들, 틀 곡}. 여기 없는 구간은 평범한 '임무 실패' 화면
DEATH_ENDINGS = {
    1: dict(lines=('이번 벽 외 원정으로 인한 비용과 손실은', '조사병단의 지지기반을 악화시키기에 충분했다.'),
            bgm='ending_sad'),     # 거목의 숲(2구간): 슬픈 피아노
}
SFX_VOLUME = {'default': 100, 'slash': 80, 'wire': 35, 'giant_attack': 90, 'gate_open': 110, 'skid': 40, 'dash': 70, 'land': 95}

# 첫 보스(1구간 보스)를 쓰러뜨리기 전까지 나오는 일반 거인 수: {크기: 마리}. 다 나오면 보스를 잡을 때까지 더 안 나온다
# (처음부터 길에 서 있는 거인 중 보스가 나오는 자리 앞쪽 것도 여기에 든다)
FIRST_BOSS_BUDGET = {2: 26, 3: 5}    # 2m 기본·왕눈이, 3m 기행종 (가끔)
# 크기별로 섞여 나오기 시작하는 때 (익숙해진 정도 0~1: 시작 → 남은 수만큼 다 섞임).
# 익숙해진 정도 = 첫 보스 전에 쓰러뜨린 거인 수 / FIRST_BOSS_RAMP. 길에 서 있는 거인은 보스 자리까지 얼마나 먼가로 잰다
FIRST_BOSS_UNLOCK = {2: (0.0, 0.0), 3: (0.0, 0.0)}
ERRATIC_FROM = 0.35          # 기행종은 들판을 이만큼(비율) 들어간 뒤부터 나온다
ERRATIC_RATE = 0.12          # 그 뒤로 길에 서 있는 거인 중 기행종 비율 (가끔)
GIANT_LEAP_GAP = 320.0       # 거인이 길 끝에 오면 같은 층 다음 길이 이만큼 안에 있을 때 건너뛴다 (아니면 아래층으로 떨어진다)
GIANT_LEAP_RATE = 0.9        # 건너뛸 수 있을 때 건너뛰는 확률 (나머지는 떨어져서 층이 섞인다)
FIRST_BOSS_RAMP = 15

# 시연용: n 번째 카드 고르기에 반드시 나오는 카드 (upgrade.UPGRADES 의 이름). 비우면 모두 무작위
DEMO_CARDS = ['회오리 베기 (W)', '동료: 리바이']

# 글꼴: 갈무리 픽셀 글꼴 (resource/fonts/, SIL OFL 1.1 - Galmuri-OFL.txt)
# 픽셀 글꼴은 제 크기의 정수배일 때만 또렷하다. 그래서 글자 크기를 아래 (기본 크기: 파일) 중
# 정수배가 가장 가까운 것으로 맞춘다 (render.text). 예: 16 → 갈무리14 14px, 20 → 갈무리11 22px
PIXEL_FONTS = {11: 'resource/fonts/Galmuri11-Bold.ttf', 14: 'resource/fonts/Galmuri14.ttf'}
FONT_UI = PIXEL_FONTS[11]
FONT_TITLE = PIXEL_FONTS[11]

# 오브젝트 레이어
LAYER_BUILDING, LAYER_GIANT, LAYER_ALLY, LAYER_PLAYER, LAYER_PROJECTILE, LAYER_EFFECT = range(6)

# 구간 = 이야기의 한 장면. 오른쪽으로 갈수록 이야기가 나아간다.
#   bg: 배경 그림 번호 (sky_N / far_N / mid_N), prop: 와이어 지점 그림, fx: 떠다니는 입자 움직임
#   rim · skin · particle · fog: 림 라이트, 거인 피부, 입자, 안개 색
#   gap: 와이어 지점 간격, kind: 처음부터 서 있는 거인 종류, boss: 처음 들어가면 요새에서 나오는 보스
#   boss_at: 있으면 보스가 요새가 아니라, 주인공이 구간의 이 비율만큼 들어갔을 때 화면 오른쪽 바깥에서 나온다
#   story: 처음 들어갈 때 띄우는 한 줄, rest: 쉬어 가는 구간 (가스가 빨리 찬다), crowd: 거인 수 배율 (기본 1)
ALL_ZONES = [
    dict(name='벽 밖 들판', bg=1, prop='pine', fx='dust', shafts=True,
         rim=(225, 232, 234), skin=(232, 222, 205), particle=(245, 245, 245), fog=(205, 214, 214),
         gap=(430, 620), kind='normal', mid='grin', mid_at=0.8,   # 금발 거인(중견): 들판 후반에 한 번
         story='성문이 열렸다. 넓은 들판 너머, 거인들이 걸어온다'),
    dict(name='거목의 숲', bg=2, prop='bigtree', fx='firefly', shafts=True,
         rim=(170, 225, 140), skin=(176, 196, 168), particle=(200, 255, 120), fog=(80, 120, 92),
         gap=(190, 290), kind='normal', boss='smart', boss_at=0.75,   # 여성형 거인: 숲 후반부에 나오는 보스
         crowd=0.45,   # 거인 수 배율: 나무가 빽빽한 숲은 거인을 덜 낸다
         story='건물만 한 나무 사이를 날아라. 영리한 거인이 뒤쫓는다'),
    dict(name='달밤의 고성', bg=3, prop='tower', fx='cold', moon=True,
         rim=(150, 182, 255), skin=(170, 180, 214), particle=(190, 210, 255), fog=(80, 96, 140),
         gap=(290, 400), kind='climber', story='무너진 성에 갇혔다. 성벽을 타고 거인이 오른다'),
    dict(name='무너진 벽 아래', bg=6, prop='pillar', fx='dust',
         rim=(236, 230, 214), skin=(228, 214, 196), particle=(240, 236, 226), fog=(196, 204, 212),
         gap=(320, 460), kind='armed', story='벽이 뚫렸다. 단단한 거인이 무너진 틈으로 들어온다'),
    dict(name='노을 평야', bg=7, prop='pine', fx='dust',
         rim=(255, 186, 140), skin=(226, 176, 150), particle=(255, 210, 170), fog=(170, 110, 110),
         gap=(360, 520), kind='swarm', story='빼앗긴 동료를 되찾으러 해 지는 평야를 달린다'),
    dict(name='불타는 마을', bg=4, prop='chimney', fx='ember',
         rim=(255, 150, 80), skin=(214, 150, 122), particle=(255, 170, 70), fog=(160, 84, 56),
         gap=(250, 360), kind='swarm', boss='colossal', story='밤새 행군해 되찾은 마을이 불탄다. 거대한 거인이 깨어난다'),
    dict(name='처음 본 바다', bg=8, prop='post', fx='sand', rest=True,
         rim=(244, 240, 220), skin=(232, 222, 205), particle=(255, 255, 250), fog=(200, 222, 236),
         gap=(300, 420), kind='normal', story='벽 밖의 끝, 바다다. 잠시 숨을 고르자 (가스가 빨리 찬다)'),
    dict(name='바다 너머 공업 도시', bg=5, prop='crane', fx='ash',
         rim=(185, 168, 205), skin=(180, 174, 190), particle=(205, 195, 195), fog=(100, 92, 112),
         gap=(270, 380), kind='armed', story='바다를 건넜다. 불빛이 꺼지지 않는 적의 도시'),
    dict(name='항구 요새', bg=9, prop='crane', fx='ash',
         rim=(226, 196, 160), skin=(200, 180, 160), particle=(220, 200, 170), fog=(150, 128, 104),
         gap=(260, 360), kind='armed', story='끝없이 행진하는 거인 무리 너머, 요새를 함락하라'),
]
# 지금 쓰는 구간 (ALL_ZONES 번호). 맵 길이를 고르게 나눠 갖는다. 나머지 구간은 나중에 다시 넣는다
ZONE_PICK = [0, 1]           # 벽 밖 들판, 거목의 숲
ZONES = [ALL_ZONES[i] for i in ZONE_PICK]
ZONE_COUNT = len(ZONES)
ZONE_W = MAP_LEN // ZONE_COUNT   # 구간 하나의 길이
MAP_W = ZONE_W * ZONE_COUNT
WALL_X = 150                 # 우리 벽 오른쪽 면
FORTRESS_X = MAP_W - 310     # 적 요새 왼쪽 면


def zone_of(x):
    return max(0, min(ZONE_COUNT - 1, int(x // ZONE_W)))


def zone_weights(x, band=600):
    """구간 경계 근처에서는 두 구간을 섞는다. [(구간, 비율), ...]"""
    b = round(x / ZONE_W) * ZONE_W
    t = (x - b) / band + 0.5
    if 0 < b < MAP_W and 0.0 < t < 1.0:
        t = t * t * (3 - 2 * t)
        return [(int(b // ZONE_W) - 1, 1.0 - t), (int(b // ZONE_W), t)]
    return [(zone_of(x), 1.0)]


def zone_color(x, key):
    r = g = b = 0.0
    for z, w in zone_weights(x):
        c = ZONES[z][key]
        r += c[0] * w
        g += c[1] * w
        b += c[2] * w
    return int(r), int(g), int(b)

DANGER = (255, 50, 40)       # 거인 공격이 들어올 자리를 칠하는 색

SLASH_REACH = 85.0           # Q 판정을 거인 몸 폭보다 이만큼 더 넓게 봐준다
