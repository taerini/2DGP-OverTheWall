SCREEN_W, SCREEN_H = 1280, 720

# 맵: 구간들 (이야기 흐름 순서), 왼쪽 끝은 우리 벽, 오른쪽 끝은 적 요새
MAP_LEN = 36000              # 맵 전체 길이 (구간 수와 상관없이 같다)
# 길 6줄 (윗면 y)
FLOORS = 6
TOP_FLOOR = FLOORS - 1
LANE_BASE = 27               # 맨 아래 길 높이: 바닥에 높이를 덜 쓰고 층 간격을 넓힌다
LANE_GAP = 115               # 층 간격. 맨 위층 위도 이만큼 남는다 (27 + 115 × 6 = 717)
FLOORS_MAX = 12             # 초대형 거인 판만 12층까지 올라간다
LANE_Y = [LANE_BASE + LANE_GAP * i for i in range(FLOORS_MAX)]
GROUND_FILL = (40, 56, 40)      # 맨 아래 땅 그림 밑을 채우는 색 (땅 그림 맨 아래 짙은 풀색)
GIANT_NAPE_H = {2: 150, 3: 267}   # 크기(m)별 발에서 목덜미까지 높이: 기본·왕눈이 2m, 기행종 3m (1m 는 화면에서 약 100px)
BOSS_NAPE_H = {'smart': 505, 'grin': 396, 'colossal': LANE_Y[-1] - LANE_Y[0] + 32}
ANCHOR_H = 101               # 길에서 와이어 거는 점까지 높이 (가장 높게)
ANCHOR_LOW = 30              # 가장 낮게. 이 사이에서 클릭한 높이에 건다
FIELD_CAMERA_ZOOM = 0.96    # 최상층 구조물 위까지 조금 여유 있게 보여 주는 배율
GIANT_WAKE_MARGIN = 260.0  # 대기 중인 거인이 화면 밖에서 이 거리 안에 들어오면 움직이기 시작한다
BOSS_ENTRANCE_ZOOM_SCALE = 0.92  # 여성형·짐승 등장 때 검은 띠 안에 여유를 주는 배율 비율

GRAVITY = 1500.0

HERO_HEIGHT = 61              # 주인공이 서 있을 때 화면에서의 키 (px)
GIANT_HOOK_RANGE = 1100.0    # 거인에게 와이어를 걸 수 있는 거리 (화면 안쪽쯤)
GIANT_HOOK_LOW = 0.35        # 거인에게 와이어를 걸 때 가장 낮은 자리 (키에 대한 비율). 그 위로 목덜미까지
GIANT_HOOK_AIM_V = 28.0     # 거인 몸을 조준할 때 허용하는 세로 여유
RIDE_FPS = 12.0              # 결말: 말 달리기 그림을 1초에 넘기는 장수
# 기수마다 달리기 시작 프레임과 재생 속도를 다르게 준다.
RIDE_GALLOP_TIMING = ((1.1, 0.92), (4.6, 1.08), (2.0, 0.86), (5.3, 1.14),
                      (0.2, 1.04), (3.4, 0.96), (4.1, 1.11))
RIDE_ACCEL = 300.0           # 결말: 말이 속도를 올리고 줄이는 빠르기 (초당)
RIDE_STOP = 1400.0           # 결말: 멈출 때 속도를 줄이는 빠르기 (초당). 크게 해서 딱 멈춘다
RIDE_STAND_BELOW = 20.0      # 결말: 이보다 느리면 말이 서 있는 그림
# 결말 기수 7명 (성문 출발 시차, 주인공과의 고정 간격, 그림 크기).
RIDE_COMPANIONS = (
    (0.15, -109, 1.00), (0.46, -174, 0.92), (0.76, -290, 0.98), (1.07, -353, 0.91),
    (1.37, -442, 0.96), (1.68, -555, 0.89), (1.98, -619, 0.94),
)
RIDE_BEACH_APPROACH = 410.0  # 바닷가에 가까워지면 각자 감속한다
# 기수 순서대로 바닷가에서 더 가는 거리와 감속 세기.
RIDE_BEACH_STOPS = ((22, 1050), (64, 530), (46, 1100), (113, 480),
                    (100, 590), (177, 370), (156, 515))
HERO_STRIDE = 150.0           # 달리기 그림 한 바퀴(두 걸음)에 나아가는 거리: 발 움직임이 실제 속도와 맞는다
HERO_TURN_TIME = 0.3          # 느리게 달리다 방향을 바꿀 때 달리면서 앞모습을 지나 도는 시간 (초)
HERO_JOG = 70.0               # 달리기 애니메이션의 최소 진행 속도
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
GIANT_COLLAPSE_SINK = (0.026, 9.0)  # 쓰러진 몸이 발판에 붙는 깊이 (키에 대한 비율, 최대 픽셀)
HERO_WIRE_SLASH_TIME = 0.46   # 와이어로 날며 크게 베는 시간 (초)
HERO_WIRE_SLASH_HIT = 0.3     # 그중 칼을 내리치는 시점 (0~1). 앞쪽 젖히는 동작은 빠르게 지나간다
HERO_WIRE_SLASH_DASH = 1.45   # 내리치는 순간 앞으로 튀어 나가는 속도 배율
HERO_WIRE_SPRING = 0.11       # 땅에서 와이어로 튀어 오르는 그림 시간
GIANT_ATTACK_WARNING_EXTRA = 0.16  # 휘두르기·붙잡기·돌진·반격 직전 추가로 예고하는 시간
MARK_BLINK = (2.0, 12.0)     # 바위가 떨어질 자리 빨간 표시가 깜빡이는 빠르기 (처음, 떨어지기 직전. 초당 번)
ROCK_WARNING_HEIGHT = 64.0   # 바위 낙하 경고 아이콘 높이
ROCK_WARNING_OFFSET = 10.0   # 낙하 지점에서 아이콘 밑면까지의 거리
FLARE_COLORS = {'green': (52, 171, 84), 'red': (211, 49, 49), 'black': (24, 28, 35)}
FLARE_ZONES = 5             # 화면을 가로로 나눈 신호탄 발사 구역 수
FLARE_RISE, FLARE_HOLD, FLARE_FADE = 0.44, 2.0, 0.70
FLARE_FORECAST_GAP = 0.9     # 앞쪽 거인 배치를 다시 살피는 간격
WALL_BREAK_FRAMES, WALL_BREAK_FPS = 14, 12   # 벽이 무너지는 그림 장 수와 넘기는 빠르기 (tools/make_wall_px.py)
WALL_BREAK_PAD = 180        # 무너지는 그림에서 벽 앞(오른쪽)으로 잔해가 쏟아져 나온 폭
GRIN_FLARE_LEAD = 1200.0     # 금발 거인 등장 지점보다 이만큼 앞에서 검은 신호탄을 쏜다
GRIN_FLARE_QUIET = 4.0       # 검은 신호탄 뒤 이 시간 동안은 다른 신호탄을 쏘지 않는다
WIRE_CLICK_R = 160.0          # 와이어는 클릭한 곳에서 가로로 이만큼 안에 있는 나무·거인에만 걸린다 (없으면 안 걸린다)
WIRE_REPICK = 1.0             # 와이어를 건 나무는 이 시간(초) 안에 다시 고르면 건너뛰고 다음으로 가까운 나무에 건다
# 붙잡기 (금발 거인만): 휘두른 손에 맞으면 손에 쥐인다. 스페이스바 연타로 빠져나온다
HOLD_PRESSES = 10             # 빠져나오는 데 눌러야 하는 횟수
HOLD_TIME = 2.0               # 이 시간(초) 안에 못 빠져나오면 꽉 쥐여 피해를 입는다 (초당 5번)
HOLD_HERO_DY = 25            # 잡혔을 때 주먹 가운데에서 주인공 발까지 아래로 (px). 풀려날 때 이 자리에서 떨어져 나온다
# 생명: 저절로 차지 않는다. 카드(응급 처치·재생력)로만 회복한다
REGEN_TICK = 5.0             # 재생력 카드: 이 간격마다 회복한다
REGEN_CARD_PCT = 0.05        # 재생력 한 장이 한 번에 회복하는 생명 (최대 생명에 대한 비율). 겹치면 더해진다
REGEN_CARD_MAX = 2           # 재생력 카드는 두 장까지
ARMOR_TEST_REGEN = 0.10      # 갑옷 거인 연습(python main.py armor): 처음부터 REGEN_TICK 마다 생명 10% 회복
REGEN_HIT_DELAY = 3.0        # 맞은 뒤 이만큼은 재생력이 멈춘다 (싸우는 중에는 차지 않는다)
HEAL_CARD_BELOW = 0.9        # 생명이 이 비율보다 적을 때만 응급 처치 카드가 나온다
HEAL_CARD_LOW = 0.5          # 생명이 이 비율보다 적으면 응급 처치가 다른 카드보다 HEAL_CARD_LOW_WEIGHT 배 잘 나온다
HEAL_CARD_LOW_WEIGHT = 2.0
HEAL_CARD_SURE = 0.25        # 생명이 이 비율보다 적으면 응급 처치가 반드시 나온다
HOLD_DMG = 0.25               # 그때 깎이는 체력: 최대 체력에 대한 비율
HOLD_INVULN = 1.2             # 빠져나온 뒤 / 내던져진 뒤 무적 시간
HOLD_CD = 4.0                 # 놓아준 뒤 다시 휘두르기까지 (초)
HOLD_HAND = (0.28, 0.50)      # 손에 쥔 주인공 위치: 거인 앞쪽으로 키의 28%, 높이는 키의 50%
HERO_CURVE_NEAR = 2.0         # 거인이 베기 거리의 이 배 안에 있으면 급회전 시간을 줄인다
HERO_CURVE_TIME_NEAR = 0.3    # 싸우는 중 급회전 시간 (초): 큰 커브 대신 짧게 돈다
HERO_AIR_SPEED = 260.0        # 공중에서 방향키로 낼 수 있는 가로 속도 (와이어로 얻은 속도는 유지)
HERO_AIR_ACCEL = 420.0        # 공중에서 방향키로 바꾸는 가로 속도의 변화량 (px/s²)
WIRE_LANDING_PAD = 12.0      # 위층 나무에 도착하면 발판 끝에서 이만큼 안쪽에 착지하도록 제동
WIRE_LANDING_HEIGHT = 54.0   # 나무에 도착할 때 발판보다 높이 유지하는 최대 높이
WIRE_LANDING_LIFT = 75.0     # 나무에 도착한 뒤 가볍게 뜨는 속도
WIRE_LANDING_RECOVERY = (0.08, 0.16)  # 빠르게 착지했을 때도 짧게 자세를 잡는다
HERO_FALL_GRAVITY = 1.4       # 떨어질 때 중력 배율 (묵직하게)
HERO_FALL_MAX = 1200.0        # 떨어지는 최대 속도
GIANT_ANKLE_STAGGER_HITS = 2  # 2m 거인과 기행종은 발목을 이 횟수만큼 베면 주저앉는다
FEM_ANKLE_STAGGER_HITS = 6    # 여성형 거인의 발목을 베어 주저앉히는 데 필요한 횟수
HERO_LAND_SPEED = 330.0       # 이 속도 이상으로 떨어지면 세게 착지한다

HERO_IDLE_SPEED = 12.0        # 정지 자세를 쓰는 가로 속도
MATE_ARRIVE = 24.0            # 합류 위치에 이만큼 가까우면 멈춘다
MATE_CATCHUP_DISTANCE = 330.0
MATE_SUPPORT_REACH = 360.0   # 주인공 곁의 거인만 돕는 거리
MATE_SUPPORT_LEASH = 500.0   # 이미 노린 거인을 놓기 전까지의 거리
MATE_NECK_ANCHOR_REACH = 360.0  # 목덜미로 접근할 때 살펴보는 나무 거리
MATE_FINISH_HP = 1.0          # 동료의 지원 공격 뒤 남겨 두는 최소 체력
MATE_BOSS_REACH = 550.0       # 에렌이 교전 중인 가까운 보스만 지원한다
MATE_BOSS_LEASH = 720.0       # 이미 지원 중인 보스를 놓기 전까지의 거리
MATE_BOSS_POWER = 0.25        # 보스를 벨 때의 피해 비율
MATE_BOSS_REST = 5.0          # 보스를 한 번 벤 뒤 다시 지원하기까지 (초)
MATE_BOSS_DAMAGE_LIMIT = 0.20 # 보스 한 마리에게 동료 전원이 줄 수 있는 누적 피해 비율
FOREST_FEMALE_AT = 0.80       # 실제 숲 길이 중 여성형이 등장하는 지점의 비율
FOREST_FEMALE_LEAD = 490.0    # 여성형이 달려와 멈추는 곳과 주인공 사이 거리
BEAST_TEST_LEAD = 120.0       # 테스트(python main.py beast): 시간시나 입구 이만큼 앞에서 시작
FOREST_FEMALE_ENTRY_SPEED = 700.0  # 등장 장면에서 오른쪽에서 달려오는 속도
FOREST_FEMALE_MARKER = (26, 32, (255, 68, 64))  # 방향 표시의 화면 가장자리 여백, 글자 크기, 색
FOREST_FEMALE_ENTRY_PAD = 48.0     # 화면 오른쪽 밖의 여유 거리
FOREST_FEMALE_CLEAR = (650.0, 2300.0)  # 여성형 등장 지점 앞뒤의 일반 거인 배치 제외 거리
FOREST_EXTEND_MARGIN = 2200.0  # 화면에 땅 끝이 닿기 전에 숲을 이어 깐다
FOREST_EXTEND_CHUNK = 6000.0
GIANT_ZONE_CROSS_MARGIN = 300.0  # 구간 경계 양쪽에서 기행종의 무작위 방향 전환을 늦추는 거리
GIANT_CHASE_EXIT_MARGIN = 100.0  # 쫓는 중에는 이만큼 더 멀어져야 주인공을 놓친다
GIANT_CHASE_RETRY = 0.65         # 주인공을 놓친 직후 추격이 켜졌다 꺼지는 것을 막는 시간
FOREST_EXIT_CLEARANCE = 650.0  # 전투가 길어졌을 때 격파 지점 앞에 남겨 두는 숲
FOREST_ROAR_REINFORCEMENTS = (
    ('normal', 0), ('normal', 3), ('erratic', 1),
    ('normal', 4), ('normal', 2), ('erratic', 2),
)                             # 종류와 출발 층 (0부터). 5층의 일반 거인은 6층까지 친다
FOREST_ROAR_SPAWN_GAP = 0.65  # 포효 뒤 증원은 한 마리씩 들어온다
FOREST_ROAR_SPAWN_PAD = 220.0  # 포효에 응한 거인이 화면 오른쪽 바깥(여성형 뒤)에서 나오는 거리
FEM_SLAM_FLOORS = (3, 5)      # 내려치기가 닿는 4~6층 (층 인덱스는 0부터)
FEM_SLAM_DWELL = 3.0          # 4~6층에 연속으로 머물러야 내려치기를 준비하는 시간
FEM_SLAM_FRAMES = (0.0, 0.11, 0.23, 0.36, 0.49, 0.58, 0.63, 0.68, 0.74, 0.82, 0.97, 1.09)
FEM_SLAM_TIME = 1.20
FEM_SLAM_ACTIVE = (5, 8)      # 주먹이 위에서 앞으로 내려오는 프레임
FEM_SLAM_RADIUS = 52.0        # 주먹에 맞는 범위와 조준 여유
FEM_SLAM_SWEEP_X = 125.0      # 전방 내려치기 가로 판정의 여유
FEM_KICK_DAMAGE_SCALE = 0.84  # 여성형 돌려차기 피해 25 → 21
BEAST_ROCK_ALLY_CHANCE = 0.20 # 투석이 동료를 노리거나 범위 안의 동료에게 맞을 확률
BEAST_THROW_GAP = 2.4        # 짐승 거인의 투척 대기 시간
BEAST_THROW_R = 2500.0       # 화면 밖 투석에서 짐승의 직접 투척으로 바뀌는 거리
BEAST_SWEEP_TIME = 1.3        # 팔을 치켜들고 버티다가(예고) 한순간에 내려찍고 거두는 시간. 맞는 순간 = 끝나기 0.3초 전
BEAST_SWEEP_FRAMES = (0.0, 0.14, 0.30, 0.46, 0.84, 0.92, 1.0, 1.1, 1.2, 1.27)   # 3번(치켜듦)에서 버티고 6번에 땅을 친다
BEAST_SWEEP_HIGH = 1.03       # 가까운 상대는 목덜미 높이까지 팔을 내려쳐 공격한다
BEAST_GUARD_DUR = 0.95
BEAST_GUARD_GAP = (5.0, 8.0) # 다음 방어까지 기다리는 시간
BEAST_GUARD_FRAME = 2        # 팔을 들어 몸 앞을 막는 자세
BEAST_DEATH_SINK = 22.0      # 바닥에 쓰러진 짐승 거인 그림이 더 내려가는 거리
BOSS_GUARD_DAMAGE_SCALE = 0.5
BEAST_SHOW_X = 6400.0        # 시간시나 입구에서 짐승 거인 등장 연출까지의 거리
BEAST_AFTER_SHOW = 4600.0    # 등장 연출 지점에서 짐승 거인까지의 거리
BEAST_CLEAR = 700.0         # 짐승 거인 앞에서 와이어 기둥을 비워 두는 거리
BEAST_FIRST_ROCKS = 6        # 등장 연출 뒤 첫 실전 투석의 바위 수
BEAST_ROCKS_PER_THROW = 8    # 이후 한 번에 던지는 바위 수
BEAST_ROCK_SIZE = 40.0       # 전투 중 날아오는 바위의 그림 폭
BEAST_CUT_ROCK_SIZE = 56.0   # 등장 연출에서 던지는 바위의 그림 폭 기준
BEAST_ENTRANCE_GIANTS = (
    ('normal', -526), ('erratic', -420), ('normal', -278), ('climber', -184),
    ('normal', 208), ('erratic', 344), ('armed', 498),
)                              # 등장 장면에 서 있다가 전진하는 호위의 종류와 위치
BEAST_ENTRANCE_ADVANCE = 1900.0  # 등장한 호위가 처음 자리에서 앞으로 이동하는 거리
BEAST_ACTIVE_GUARDS = 3      # 후속 호위가 합류할 때 채우는 수
BEAST_APPROACH_LIMIT = 5     # 보스 등장 전 화면과 양옆에 남아 있을 수 있는 일반 거인 수
BEAST_PLATFORM_ANCHORS = 2  # 시간시나 공중 발판 한 곳에 놓는 기둥 수
BEAST_ANCHOR_SPACE = 340.0  # 시간시나 공중 발판의 같은 층 기둥 사이 최소 거리
BEAST_GROUND_ENTRY_GAP = 710.0  # 숲과 시간시나 경계 양쪽에서 비워 둘 지상 거리
BEAST_OPENING_GROUPS = (
    (1200, (('normal', 0), ('normal', 2), ('normal', 1))),
    (1950, (('normal', 2), ('normal', 0), ('normal', 1))),
    (3050, (('normal', 1), ('erratic', 2), ('normal', 3))),
    (4200, (('normal', 4), ('normal', 2), ('normal', 0))),
    (5350, (('normal', 1), ('normal', 4), ('erratic', 2), ('normal', 3))),
)
BEAST_GROUP_LEAD = 240       # 화면 오른쪽 바깥에서 이동을 시작하는 거리
BEAST_OPENING_LEAD = 145     # 초반 거인이 화면 바깥에서 출발할 거리
BEAST_GROUP_ARRIVAL = 180    # 초반 거인이 화면 안쪽으로 들어오는 거리
BEAST_GROUP_INTERVAL = 0.38  # 같은 무리의 거인이 출발하는 사이 시간
BEAST_GIANT_PACE = 1.75      # 짐승 거인 판에서 일반 거인이 달리는 속도 배율
BEAST_GUARD_INTERVAL = 0.65  # 후속 호위는 한 마리씩 이 간격으로 들어온다
MUTE = False                  # True 면 배경 음악과 효과음을 모두 끈다
CAMERA_TEST = False           # 카메라 시험 키: - 뒤로 빼기, = 당기기, 0 되돌리기, C 연출 (짐승 거인 등장처럼)
BGM_VOLUME = 80               # 배경 음악 크기 (0~128)
BATTLE_BGM_VOLUME = {'boss': 62, 'colossal': 66}
MID_BOSS_BGM_RANGE = 1550.0    # 중간 보스가 보이기 직전에 전투곡을 시작하는 거리
MID_BOSS_BGM_EXIT_MARGIN = 400.0  # 화면 근처를 오갈 때 곡이 자주 바뀌지 않게 하는 여유
# 효과음 크기 (0~128). 여기 없는 소리는 default
# 구간에서 쓰러졌을 때의 엔딩 {구간 번호(0부터): 띄울 문장들, 틀 곡}. 여기 없는 구간은 평범한 '임무 실패' 화면
DEATH_ENDINGS = {
    1: dict(lines=('이번 벽 외 원정으로 인한 비용과 손실은', '조사병단의 지지기반을 악화시키기에 충분했다.'),
            bgm='ending_sad'),     # 거목의 숲(2구간): 슬픈 피아노
}
SFX_VOLUME = {'default': 100, 'slash': 80, 'wire': 35, 'giant_attack': 90, 'gate_open': 110, 'skid': 40, 'dash': 70, 'land': 95}
SFX_VOLUME.update(ending_hooves_group=64, ending_grass=20, ending_bird=70, ending_sand=34)
SFX_VOLUME.update(thunder_spear_launch=76, thunder_spear_blast=104, armor_attack_windup=68, female_titan_roar=99,
                  thunder_spear_equip=80, blade_draw=72, colossal_steam=82, colossal_step=100)
GIANT_STRIKE_SFX = {
    'normal': 'titan_normal_strike', 'eyes': 'titan_eyes_strike', 'erratic': None,   # 기행종: 소리 없음
    'climber': 'titan_climber_strike', 'swarm': 'titan_swarm_strike', 'armed': 'titan_armed_strike',
    'grin': 'titan_grin_grab', 'smart': 'female_titan_kick', 'thrower': 'beast_arm_smash',
}
SFX_VOLUME.update(titan_normal_strike=72, titan_eyes_strike=67, titan_erratic_lunge=82,
                  titan_climber_strike=67, titan_swarm_strike=61, titan_armed_strike=74, titan_grin_grab=85,
                  female_titan_kick=84, female_titan_slam=88, female_titan_spin=63,
                  beast_rock_throw=82, beast_arm_smash=96, armored_titan_impact=92, colossal_wall_break=104,
                  titan_grin_entrance=92)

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
GIANT_SPAWN_LANE_PAD = 24.0  # 증원이 위층 발판 끝에서 떨어지지 않도록 띄우는 거리
FIRST_BOSS_RAMP = 15

# 시연용: n 번째 카드 고르기에 반드시 나오는 카드 (upgrade.UPGRADES 의 이름). 비우면 모두 무작위
DEMO_CARDS = ['회오리 베기 (W)']

# 글꼴: 갈무리 픽셀 글꼴 (resource/fonts/, SIL OFL 1.1 - Galmuri-OFL.txt)
# 픽셀 글꼴은 제 크기의 정수배일 때만 또렷하다. 그래서 글자 크기를 아래 (기본 크기: 파일) 중
# 정수배가 가장 가까운 것으로 맞춘다 (render.text). 예: 16 → 갈무리14 14px, 20 → 갈무리11 22px
PIXEL_FONTS = {11: 'resource/fonts/Galmuri11-Bold.ttf', 14: 'resource/fonts/Galmuri14.ttf'}
FONT_UI = PIXEL_FONTS[11]
FONT_TITLE = PIXEL_FONTS[11]

# 오브젝트 레이어
LAYER_WALL_CANNON, LAYER_BUILDING, LAYER_GIANT, LAYER_ALLY, LAYER_PLAYER, LAYER_PROJECTILE, LAYER_EFFECT = range(7)

# 구간 = 이야기의 한 장면. 오른쪽으로 갈수록 이야기가 나아간다.
#   bg: 배경 그림 식별자 (sky_px / far_px / mid_px), prop: 와이어 지점 그림, fx: 떠다니는 입자 움직임
#   rim · skin · particle · fog: 림 라이트, 거인 피부, 입자, 안개 색
#   gap: 와이어 지점 간격, kind: 처음부터 서 있는 거인 종류, boss: 처음 들어가면 요새에서 나오는 보스
#   boss_at: 있으면 보스가 요새가 아니라, 주인공이 구간의 이 비율만큼 들어갔을 때 화면 오른쪽 바깥에서 나온다
#   story: 처음 들어갈 때 띄우는 한 줄, crowd: 거인 수 배율 (기본 1), preset_crowd: 초기 배치만 따로 조절
ALL_ZONES = [
    dict(name='벽 밖 들판', bg=1, prop='pine', fx='dust', shafts=True,
         rim=(225, 232, 234), skin=(232, 222, 205), particle=(245, 245, 245), fog=(205, 214, 214),
         gap=(430, 620), kind='normal', crowd=1.18, mid='grin', mid_at=0.8,
         story='성문이 열렸다. 넓은 들판 너머, 거인들이 걸어온다'),
    dict(name='거목의 숲', bg=2, prop='bigtree', fx='firefly', shafts=True,
         rim=(170, 225, 140), skin=(176, 196, 168), particle=(200, 255, 120), fog=(80, 120, 92),
         gap=(190, 290), kind='normal',
         crowd=0.55, preset_crowd=1.18, ambient_cap=4,   # 서 있는 거인은 들판(crowd 1.18)과 같은 간격
         preset_wake=(900.0, 380.0, 380.0),  # 화면 밖에서도 일부는 주인공이 가까워지면 먼저 움직인다
         story='건물만 한 나무가 빽빽하다. 숲 안으로 들어간다'),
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
    dict(name='처음 본 바다', bg=8, prop='post', fx='sand',
         rim=(244, 240, 220), skin=(232, 222, 205), particle=(255, 255, 250), fog=(200, 222, 236),
         gap=(300, 420), kind='normal', story='벽 밖의 끝, 바다다. 잠시 숨을 고르자'),
    dict(name='바다 너머 공업 도시', bg=5, prop='crane', fx='ash',
         rim=(185, 168, 205), skin=(180, 174, 190), particle=(205, 195, 195), fog=(100, 92, 112),
         gap=(270, 380), kind='armed', story='바다를 건넜다. 불빛이 꺼지지 않는 적의 도시'),
    dict(name='항구 요새', bg=9, prop='crane', fx='ash',
         rim=(226, 196, 160), skin=(200, 180, 160), particle=(220, 200, 170), fog=(150, 128, 104),
         gap=(260, 360), kind='armed', story='끝없이 행진하는 거인 무리 너머, 요새를 함락하라'),
]
# 지금 쓰는 구간 (ALL_ZONES 번호). 맵 길이를 고르게 나눠 갖는다. 나머지 구간은 나중에 다시 넣는다
ZONE_PICK = [0, 1]           # 벽 밖 들판, 거목의 숲
ZONE_W = MAP_LEN // len(ZONE_PICK)   # 기존 두 구간의 배치 기준
MAP_W = MAP_LEN
SHIGANSHINA_START = 1.30 * ZONE_W  # 숲을 지나 시간시나 구로 들어가는 위치
FOREST_FEMALE_X = ZONE_W + (SHIGANSHINA_START - ZONE_W) * FOREST_FEMALE_AT
MIKASA_CARD_X = (ZONE_W + FOREST_FEMALE_X) / 2  # 숲 입구와 여성형 등장 지점 사이의 중간
BEAST_TOWN = dict(ALL_ZONES[3], name='시간시나 구', bg='beast_town', street=True,
                  prop='town_beam', gap=(600, 790), kind='normal', crowd=0.8)
ARMOR_TOWN = dict(ALL_ZONES[3], name='시간시나 구', bg='armor_town', prop='town_beam', kind='normal')
ZONES = [ALL_ZONES[i] for i in ZONE_PICK] + [BEAST_TOWN]
ZONE_STARTS = [0.0, float(ZONE_W), SHIGANSHINA_START]
WALL_X = 150                 # 우리 벽 오른쪽 면
WALL_HEIGHT = 720            # 성벽 스프라이트의 난간 꼭대기
WALL_VIEW_MARGIN = 20       # 감시 화면과 위·오른쪽 화면 가장자리 사이 간격
WALL_VIEW_SIZE = (352, 198)
WALL_VIEW_ZOOM = 0.85
WALL_VIEW_LEFT = WALL_X - 390
WALL_CANNON_FIRST_X = WALL_X - 32
WALL_CANNON_SPACING = 58.0   # 성벽 바깥쪽 끝 구조물 안의 대포 사이 간격
WALL_CANNON_PIVOT_Y = WALL_HEIGHT + 24  # 난간 위 포신 회전축 높이
WALL_CANNON_MOUNT_DROP = 27  # 나무 받침 그림 중심은 포신 회전축보다 아래에 둔다
WALL_CANNON_VIEW_REACH = 700  # 성벽 가까이에서는 꼭대기까지 화면에 넣는다
WALL_CANNON_MUZZLE = 59.0    # 성 대포의 회전축에서 포구까지 거리
WALL_CANNON_FRAME_W = 124    # 성 대포 포신 시트의 프레임 너비
WALL_CANNON_RELOAD = 1.0     # 대포 한 문이 다음 포탄을 쏘기까지 걸리는 시간
WALL_CANNON_HITS = {'normal': 10, 'erratic': 16, 'boss': 75}  # 최대 체력에서 처치까지 필요한 명중 수
WALL_CANNON_RECOIL_TIME = 0.28  # 발사 뒤 조준 각도로 돌아오는 시간
WALL_CANNON_RECOIL_PITCH = 0.24  # 발사 직후 포신이 위로 들리는 각도 (라디안)
WALL_CANNON_FLASH_TIME = 0.12  # 발사 순간 포구 화염이 보이는 시간
FORTRESS_X = MAP_W - 310     # 적 요새 왼쪽 면


ZONE_SHIFT = 0.0             # 구간 경계를 이만큼 앞당긴다 (결말: 성문에서 나와 조금만 달리면 모래밭). boss_stage 가 바꾼다


def zone_of(x):
    x += ZONE_SHIFT
    return next(i for i in range(len(ZONES) - 1, -1, -1) if i == 0 or x >= ZONE_STARTS[i])


def zone_weights(x, band=600):
    """구간 경계 근처에서는 두 구간을 섞는다. [(구간, 비율), ...]"""
    for i in range(1, len(ZONES)):
        t = (x + ZONE_SHIFT - ZONE_STARTS[i]) / band + 0.5
        if 0.0 < t < 1.0:
            t = t * t * (3 - 2 * t)
            return [(i - 1, 1.0 - t), (i, t)]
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

# 시간시나 갑옷 거인전의 뇌창
ARMOR_SPEAR_SPEED = 1700.0
ARMOR_SPEAR_RADIUS = 82.0
THUNDER_SPEAR_BLAST_RADIUS = 245.0  # 폭발 그림의 반지름
THUNDER_SPEAR_BLAST_SHAKE = (0.46, 25)
ARMOR_SPEAR_COOLDOWN = 6.0
ARMOR_SPEAR_DAMAGE = 8.0

# 갑옷 거인 와이어전
ARMOR_ARENA = (900.0, 3080.0)
ARMOR_PLAYER_X, ARMOR_BOSS_X = 1240.0, 2220.0
ARMOR_CITY_AFTER_BOSS = 2550.0  # 갑옷 거인 뒤에도 시가지 발판이 이어지는 거리
ARMOR_ARENA_HP = 320.0
ARMOR_ARENA_HEIGHT = 655.0
ARMOR_CAMERA_ZOOM = 0.84     # 갑옷 거인전은 공격마다 배율을 바꾸지 않는다
ARMOR_DEFEAT_PAN = 0.24      # 쓰러지는 갑옷 거인에게 카메라를 맞추는 시간
ARMOR_DEFEAT_HOLD = 0.35     # 쓰러진 자세가 화면에 남는 시간
ARMOR_ARENA_PLATES = 2
ARMOR_BLADE_HITS_TO_BREAK = 10
ARMOR_BLADE_DAMAGE_SCALE = (0.05, 0.125)  # 온전한 갑옷·한 번 깨진 갑옷
THUNDER_SPEAR_CARD_AMMO = 5
ARMOR_ARENA_SPEAR_CD = 3.0
ARMOR_ENTRY_FORWARD = 220.0  # 짐승 거인을 쓰러뜨린 뒤 앞으로 이동하면 갑옷 거인전이 시작된다
ARMOR_ENTRY_DELAY = 0.85     # 짐승 거인이 쓰러진 직후 잠깐 남겨 두는 시간
ARMOR_ENTRY_BLEND = 1.2      # 성벽 안쪽 마을 배경이 나타나는 시간
SPEAR_ROUTE_TOWN = 1600.0     # 짐승을 쓰러뜨린 자리에서 이만큼 걸으면 시가지 배경으로 다 바뀐다 (TOWN_FADE 동안 섞인다)
SPEAR_ROUTE_GET = 700.0      # 배경이 바뀐 뒤 이만큼 더 걸으면 뇌창을 얻는다
SPEAR_ROUTE_LEN = 12000.0    # 짐승을 쓰러뜨린 자리에서 이어 깔아 두는 길 (사용법을 보며 걷는 거리 포함)
ARMOR_ROUTE_AHEAD = 600.0    # 사용법이 끝나면 주인공보다 이만큼 앞을 기준으로 갑옷 거인전을 차린다 (거인은 화면 밖에서 온다)
THUNDER_SPEAR_DRAW_W = 48.0
ARMOR_ARENA_SPEAR_HIT = (22.0, 65.0, 90.0)  # 몸통, 갑옷, 열린 목덜미
COLOSSAL_SPEAR_DAMAGE = 60.0   # 초대형 거인 목덜미에 쓴 뇌창 피해
ARMOR_ARENA_TITAN_TIME = 9.0
ARMOR_ARENA_OPEN = 1.75
ARMOR_ARENA_SPEAR_OPEN = 3.5
ARMOR_HIT_GUARD_TIME = 0.95      # 간헐적으로 팔을 들어 방어하는 시간
ARMOR_GUARD_GAP = (5.0, 8.0)
ARMOR_ARENA_BACKSTEP = (0.65, 260.0)  # 물러나는 시간과 거리
ARMOR_WAVE_SPEED = 960.0
ARMOR_WAVE_REACH = 590.0
ARMOR_WAVE_WIDTH = 54.0
ARMOR_NEAR_MISS = (165.0, 150.0)   # 위험 범위 옆·위아래에서 피했을 때 생기는 빈틈
ARMOR_WARNING_LAST = 0.48          # 타격 직전 범위를 가장 선명하게 표시하는 시간
ARMOR_ARENA_PATTERNS = {      # 기본 예고 시간, 타격 뒤 회복 시간, 피해 단계
    'charge': (0.94, 0.48, 3),
    'sweep': (0.92, 0.46, 2),
    'stomp': (0.98, 0.68, 2),
    'slam': (1.13, 0.47, 3),
    'follow': (0.74, 0.52, 2),
    'counter': (0.81, 0.52, 2),
}

# 시간시나 갑옷 거인의 공격 (시간, 타격 구간, 키 대비 사거리, 피해, 밀어내기, 예고)
ARMOR_SPECIALS = {
    'armor_combo': (1.9, ((0.36, 0.47), (0.69, 0.80)), 0.46, 8.0, 145.0, '연속 펀치! 두 번째 타격까지 A로 막아라'),
    'armor_stomp': (1.75, ((0.69, 0.83),), 0.57, 13.0, 205.0, '발 구르기! 붉은 범위 밖으로 벗어나라'),
    'armor_grab': (1.45, ((0.62, 0.78),), 0.34, 14.0, 240.0, '붙잡기! 막기를 풀고 뒤로 빠져라'),
}

# 초대형 거인 (2판): 왼쪽의 계단을 오르며, 위아래 번갈아 뿜는 증기를 피한다
COLOSSAL_STEAM_ON = 3.0      # 예고 뒤 실제로 증기를 뿜는 시간
COLOSSAL_STEAM_OFF = 4.5     # 다음 증기를 예고하기 전 최소 휴지 시간
COLOSSAL_STEAM_HP_STEP = 2 / 50  # 체력 50칸 중 2칸을 잃을 때마다 증기 반격을 예약한다
COLOSSAL_STEAM_WARN = 1.6    # 붉은 위험 구역을 먼저 보여 주는 시간 (점점 빠르게 깜빡인다)
COLOSSAL_STEAM_BLINK = 3.0   # 예고 깜빡임이 빨라지는 정도 (끝에서 1초에 약 2 × 값 × 예고 시간 번)
COLOSSAL_STEAM_SPREAD = 650.0  # 뿜은 증기 앞머리가 몸에서 바깥으로 퍼지는 속도 (닿아야 피해)
COLOSSAL_STEAM_R = 1040.0    # 증기 열기가 닿는 가로 거리 (몸 가운데에서)
COLOSSAL_STEAM_SPLIT = LANE_Y[FLOORS_MAX // 2]  # 위·아래 증기 구역을 나누는 높이
COLOSSAL_STEAM_PATTERNS = ('lower',) * 2 + ('upper',) * 2 + ('both',) * 6
COLOSSAL_STEAM_GUARD = 0.2   # 증기가 목덜미를 덮을 때 들어가는 피해 비율
COLOSSAL_STEAM_EVERY = 0.065  # 증기를 뿜는 간격 (처음 0.075)
COLOSSAL_STEAM_PUFFS = 9      # 한 번에 온몸에서 뿜는 김 덩어리 수 (처음 8)
COLOSSAL_STEAM_FRONT = 0.3    # 그중 화면 쪽으로 뿜는 비율 (제자리에서 크게 부푼다)
COLOSSAL_STAIRS = (2600.0, 160.0)   # 초대형에게 접근하는 시연과 보급 배치에 쓰는 거리
COLOSSAL_SPEED = 210.0       # 초대형 거인이 우리 벽으로 걷는 속도 (무릎 꿇은 동안은 멈춘다). 이야기대로 오면 약 3분에 벽에 닿는다
FIRE_START_RADIUS = 2800.0   # 초대형이 변신할 때 붙은 불이 번지는 거리 (변신한 자리 둘레, 주인공이 서 있던 곳까지)
FIRE_SKY_TINT = 55           # 불탄 자리 하늘 전체에 까는 붉은 기운 (0~255, 땅 쪽은 여기에 더 진해진다)
FIRE_HAZE_FRAMES = 6         # 시가지 뒤 불길 그림 장 수 (town_fire_haze_px.png)
FIRE_GROW = 2.6              # 불붙은 자리가 다 커지기까지 걸리는 시간
FIRE_SMOKE_FRAMES = 12       # 연기 기둥 그림 장 수 (town_smoke_px.png)
FIRE_SMOKE_FPS = 5.0         # 연기 무늬가 위로 흘러가는 빠르기 (1초에 넘기는 장)
TOWN_FADE = 1500.0           # 시간시나 시가지 배경이 숲·들판 배경으로 바뀌는 거리
COLOSSAL_SINK = 30.0         # 초대형 그림·목덜미를 땅 쪽으로 내리는 높이 (발이 풀밭에 묻히게)
COLOSSAL_WALL_REACH = 420.0  # 몸 가운데가 벽에서 이만큼까지 오면 벽을 부순다
PX_PER_METER = 100.0         # 1m 의 길이 (여성형 거인 6m = 키 약 580 에 맞춘 어림)
COLOSSAL_WARN_METERS = 60.0  # 우리 벽까지 이만큼 남으면 거리 글자가 빨개진다
# 걷기 그림(mwalk) 장마다 땅을 디딘 발이 뒤로 밀리는 거리 (그림 단위, 걸음 뼈대에서 잼). 몸이 이만큼 나아가야 다음 장으로
COLOSSAL_WALK_FEET = (13.4, 10.3, 11.3, 13.4, 21.6)
COLOSSAL_WALK_STAGES = 10     # 걸으며 마르는 그림 단계 수 (시트의 mwalk0~9)
COLOSSAL_FIRE_BEHIND = 260.0 # 몸 가운데에서 이만큼 뒤부터 마을이 불탄다
HIGH_LANE_PERIOD = 1150.0    # 위층(7~12층) 발판 하나 + 구멍 하나의 길이 (층마다 조금씩 다르다)
HIGH_LANE_GAP = 190.0        # 위층 발판 사이 구멍: 떨어져 내려갈 수 있다
HIGH_LANE_MARGIN = 1400.0    # 화면 양옆으로 이만큼 더 위층을 깔아 둔다 (와이어가 닿는 거리보다 넉넉히)
