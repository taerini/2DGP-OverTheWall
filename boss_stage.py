"""2판(시간시나 탈환전)과 3판(엔딩)의 규칙. play_mode 위에서 돈다 (1판의 stage1 과 같은 자리).

prepare('beast') 또는 prepare('ending') 이 구간(ZONES)을 바꾸고 play_mode 를 돌려준다.
- 숲에서 이어질 때는 enter_shiganshina()가 같은 월드에서 짐승 거인전을 시작한다.
- 2판 짐승: 시간시나 구. 일반 거인과 싸우며 전진하면 짐승 거인이 등장하고 투석이 시작된다.
  짐승을 쓰러뜨리고 오른쪽으로 전진하면 같은 월드에서 갑옷 거인 와이어전이 이어진다.
  갑옷을 이기면 같은 맵에서 병사가 초대형 거인으로 변신한다.
- 2판 초대형: 같은 시간시나에서 병사가 변신한다. 시가지 전체의 길이 12층까지 열린다.
  아래층과 위층에 번갈아 증기를 뿜는다. 쓰러뜨리면 이야기 장면(s4_end) 뒤 3판으로.
- 3판(결말): 이야기 장면 없이 걷는 장면. 들판 → 모래 언덕이 있는 모래밭 → 언덕 앞에 높은 벽이 길게 나타난다
  (벽 너머로는 언덕이 없다) → 벽 끝을 지나면 바다가 보인다.
  대사는 화면 아래 자막으로 흐른다 (ENDING_LINES). 바닷가에서는 파도 소리를 들으며 돌아갈 때까지 머무른다.
구간 목록은 config.ZONES 를 그 자리에서 바꾼다 (다른 모듈이 같은 목록을 보고 있으므로). 타이틀로 돌아가면 reset 으로 1판 구간을 되돌린다.
"""
import math
import random

from background import SEA_HORIZON_Y
import camera
import effect
import map_data
import game_framework
import game_world
import play_mode
import render
import sound
from config import *

ORIGINAL = [dict(z) for z in ZONES]        # 1판 구간 (되돌릴 때 쓴다)
STAGES = {
    'beast': [
        dict(BEAST_TOWN,
             story='일반 거인을 베며 전진하고, 투석이 시작되면 붉은 낙하 표시를 피해 싸워라'),
        dict(BEAST_TOWN, name='시간시나 공터', crowd=0.5,
             story='벽 앞 공터'),
    ],
    'armor': [ARMOR_TOWN] * 2,
    'colossal': [
        dict(ALL_ZONES[5], name='불타는 시간시나', kind='swarm', boss='colossal', boss_at=0.12, crowd=0.4,
             story='우리 벽으로 걸어오는 초대형을 따라가며 증기를 피하고, 목덜미가 드러나면 베어라'),
        dict(ALL_ZONES[5], name='불타는 시간시나', kind='swarm', crowd=0.4,
             story='불타는 마을'),
    ],
    'ending': [
        dict(ALL_ZONES[0], name='벽 밖 들판', kind='normal', crowd=0.02,
             story='끝까지 걸어 보자'),
        dict(ALL_ZONES[6], name='모래밭', bg=10, kind='normal', crowd=0.02, ground='sand',
             story='모래 언덕 너머, 소금 냄새가 난다'),
    ],
}
BANNER = {'beast': ('시간시나 탈환전', '850년 · 월 마리아'), 'colossal': ('초대형 거인', '불타는 시간시나'),
          'ending': ('벽 너머', '월 마리아 밖')}
WIN_DELAY = 3.0           # 초대형을 쓰러뜨린 뒤 이야기 장면까지
# 결말 (3판): 말을 타고 저절로 달리며 아래쪽 자막이 흐른다. 초원 → 벽 발견 → 바다 (정적, 바다 소리, 끝)
SAND_AT = 4000.0                 # 결말: 성문에서 나와 초원을 달리다 이 자리부터 모래밭 (구간 경계를 앞당긴다)
ENDING_SPEED = 320.0             # 결말: 말을 타고 이 속도로 달린다
MEADOW_BIRD_TIMES = (2.4, 7.2)    # 풀밭에 들어선 뒤 새소리가 들리는 시각 (초)
WALL_START = SAND_AT + 2600.0   # 결말: 모래밭을 걷다 이 자리에서 벽이 나타난다
WALL_END = SAND_AT + 7000.0     # 벽 끝. 지나면 바다가 보인다 (벽을 보며 대사 세 줄이 다 나올 만큼 길게)
ENDING_LINES = [             # 성문이 열릴 때부터 초원을 달리는 동안 (말하는 사람, 대사)
    ('', '초대형 거인의 첫 습격으로부터 6년.'),
    ('', '조사병단은 월 마리아 바깥으로 벽 외 조사를 개시했다.'),
]
WALL_LINES = [               # 벽이 화면에 보이기 시작하면 차례로
    ('', '틀림없어.', 2.4),          # 짧은 말은 짧게 (세 번째 값: 떠 있는 시간)
    ('', '여기서 에르디아인들을 거인으로 만든 거다.'),
    ('', '그리고 저 너머에..'),
]
WALL_SEEN = 300.0         # 벽이 화면 오른쪽에서 이만큼 들어오면 벽 대사를 시작한다
SEA_SEEN = 100.0          # 벽 끝 너머 바다가 이만큼 보이면 정적을 시작한다
QUIET_TIME = 2.0          # 발굽을 멈춘 뒤 아무 소리 없는 시간
WAVES_FADE = 4000          # 바다 소리가 서서히 커지는 시간 (ms)
WAVES_TIME = 5.0          # 파도 소리만 들려준 뒤 기록을 띄우기까지
ENDING_RECORD_FADE = 2.5  # 바다가 보이도록 어둡게 덮고 기록이 떠오르는 시간
ENDING_RECORD_SHADE = 140
SUB_TIME = 4.2            # 자막 한 줄이 떠 있는 시간
CINEMA_BAR = 96             # 결말: 위아래 검은 띠 높이
SUB_TYPE = 26.0           # 자막이 써지는 빠르기 (초당 글자)
SEA_AT = WALL_END + 900.0      # 결말: 벽 끝을 지나 이만큼 오면 바닷가 (끝)
WALL_P = 0.6                   # 벽이 언덕보다 앞이라 언덕보다 조금 빨리 지나간다 (가로 시차)
END_FADE = 1.5            # 엔터를 누르면 파도와 화면이 사라지는 시간
TALL_ZOOM = 0.6          # 초대형 판: 높은 층에 올랐을 때의 카메라 배율
# 임시: 초대형 판에서 배율이 오르내리면 어지러워서, 변신 뒤에는 12층이 모두 보이는 화면으로 고정한다 (False 면 예전처럼)
COLOSSAL_FIXED_VIEW = True
COLOSSAL_VIEW_ZOOM = 0.5      # 변신 뒤 처음 화면: 12층이 모두 보인다. 마우스 휠로 아래 범위 안에서 당기고 뺀다
COLOSSAL_ZOOM_NEAR = FIELD_CAMERA_ZOOM   # 휠로 가장 당긴 화면: 평소 카메라
COLOSSAL_ZOOM_FAR = max(camera.ZOOM_MIN, (SCREEN_H - LANE_Y[0]) / (LANE_BASE + LANE_GAP * 15 - LANE_Y[0]))  # 가장 뺀 화면: 15층 높이까지
COLOSSAL_ZOOM_STEP = 0.1      # 휠 한 칸에 바뀌는 배율 비율
colossal_zoom = COLOSSAL_VIEW_ZOOM
COLOSSAL_VIEW_Y = LANE_Y[0] - LANE_Y[0] / COLOSSAL_VIEW_ZOOM   # 땅이 평소처럼 화면 바닥 바로 위에 온다
COLOSSAL_OVERVIEW, COLOSSAL_OVERVIEW_Y = 0.36, -175   # 초대형 온몸 보기 (12층 키에 맞춰 머리 위로 약 330 여유)
# 변신 연출: 다가가기 → 클로즈업과 대사 → 넓게 빼기 → 손 깨물기 → 번개 → 초대형
COLOSSAL_APPROACH_TIME, COLOSSAL_CLOSEUP_MOVE, COLOSSAL_CLOSEUP_HOLD = 1.05, 0.72, 5.85
COLOSSAL_CLOSEUP_END = COLOSSAL_APPROACH_TIME + COLOSSAL_CLOSEUP_MOVE + COLOSSAL_CLOSEUP_HOLD
COLOSSAL_BITE_AT = COLOSSAL_CLOSEUP_END + 0.63
COLOSSAL_BOLT_AT, COLOSSAL_REVEAL_AT = COLOSSAL_BITE_AT + 0.85, COLOSSAL_BITE_AT + 1.23
COLOSSAL_DIALOGUE_START = 1.92
COLOSSAL_SUB_TYPE = 22.0  # 변신 대사가 써지는 빠르기 (초당 글자)
COLOSSAL_DIALOGUE = (     # 자막이 끝나는 시각, 대사
    (4.22, '그래, 이건 누구의 탓도 아닌 어쩔 수 없는거야.'),
    (5.62, '왜냐면 이 세계는,'),
    (COLOSSAL_CLOSEUP_END, '이토록 잔혹한 곳이니까'),
)
COLOSSAL_WIDE_ZOOM = 0.64      # 다가갈 때와 손을 깨물 때의 넓은 화면
SOLDIER_CELL_W, SOLDIER_CELL_H, SOLDIER_FEET = 144, 160, 155
SOLDIER_SCALE = 0.70
ENTRANCE_GAP = 1500.0     # 보스가 나타나는 자리: 주인공 앞으로 이만큼
BEAST_AT = BEAST_SHOW_X + BEAST_AFTER_SHOW   # 짐승 거인이 서 있는 위치
HORDE_KINDS = [('normal', 4), ('erratic', 2), ('climber', 2), ('armed', 1), ('swarm', 1)]   # 등장 장면과 후속 증원의 호위 전체
HORDE_GO_X = BEAST_AT - 1750.0  # 보스에 가까워지면 무리가 움직이기 시작한다
BARRAGE_FIRST = 0.6       # 연출이 끝나고 첫 낙하 표시가 뜨기까지 (초)
BARRAGE_FLIGHT = 1.5      # 그 바위가 화면 오른쪽 위에서 떨어질 때까지
BARRAGE_SPREAD = (-540.0, 950.0)   # 투석 낙하지점의 가로 범위
BEAST_PAN = 1.0           # 등장 연출에서 짐승에게 카메라를 옮기는 시간
BEAST_THROW_AT = BEAST_PAN + 0.1  # 카메라가 도착한 뒤 투구 동작을 시작한다
BEAST_HOLD = 1.4          # 투구 동작을 보여 주고 바위를 따라간다
BEAST_ROCK_AHEAD = 260.0  # 등장 연출의 바위는 주인공 앞 이만큼에 떨어진다 (카메라가 주인공에게 돌아왔을 때)
BEAST_ROCK_TOP = 560.0    # 그 바위가 날아가는 포물선 꼭대기 높이 (화면 안)
BEAST_ROCK_T = 1.5        # 카메라가 날아가는 바위를 따라가는 시간
BEAST_BACK = 0.4          # 카메라가 주인공에게 돌아오는 시간

mode = 'beast'
beast_origin = 0.0
horde = []
horde_reserve = []
entrance_giants = []
approaching_groups = []
opening_queue = []
opening_lanes = set()
guard_delay = 0.0
last_guard_lane = None
opening_delay = 0.0
pause_ambient_on_shot = False
spawn_paused = False
started = False
route_from, route_phase = 0.0, None   # 짐승 격파 뒤 갑옷 거인까지 걸어가는 길: 시작 x, 단계 (walk → card → guide → armor)
done_t = None             # 판을 끝낸 뒤 지난 시간
shown = set()             # 등장 연출을 이미 보여 준 보스
sub = None                # 지금 자막 [말하는 사람, 대사, 지난 시간]
sub_i = 0                 # 다음에 나올 걷기 자막
wall_i = 0                # 다음에 나올 벽 대사
quiet_t = None            # 바다가 보인 뒤 지난 시간 (정적 → 파도 → 돌아가기 안내)
ending_record = None      # 마지막 전투까지의 처치, 강화, 플레이 시간
ending_loops = {}
meadow_t = 0.0
bird_i = 0
transform_t = None
transform_x = 0.0
transform_bolt = None


def prepare(name, *, record=None):
    """다음 판을 고른다. 넘어갈 모드(play_mode)를 돌려준다"""
    global mode, beast_origin, ending_record
    mode, beast_origin = name, 0.0
    ending_record = record
    import config
    config.ZONE_SHIFT = ZONE_W - SAND_AT if name == 'ending' else 0.0
    ZONE_STARTS[2] = SHIGANSHINA_START
    # 갑옷 거인전부터 바로 시작해도 맵은 이야기와 같다 (우리 벽 → 들판 → 숲 → 시간시나)
    ZONES[:] = [dict(z) for z in (ORIGINAL if name == 'armor' else STAGES[name])]
    play_mode.stage = __import__('armor_stage' if name == 'armor' else 'boss_stage')
    return play_mode


def reset():
    """처음(1판)으로: 구간과 판 규칙을 되돌린다"""
    import config
    config.ZONE_SHIFT = 0.0
    ZONE_STARTS[2] = math.inf  # 여성형을 쓰러뜨릴 때까지 숲이 이어진다
    import stage1
    ZONES[:] = [dict(z) for z in ORIGINAL]
    map_data.restore_upper()
    play_mode.stage = stage1


def enter_shiganshina():
    """숲에서 오른쪽으로 달려 시간시나에 들어오면 같은 월드에서 이어간다."""
    global mode
    mode = 'beast'
    play_mode.stage = __import__(__name__)
    init(ZONE_STARTS[2])
    spawn_preset_giants()


def spawn_preset_giants():
    if mode != 'beast':
        play_mode.spawn_preset_giants()
        return
    approaching_groups[:] = [(beast_origin + start, kinds) for start, kinds in BEAST_OPENING_GROUPS]


def spawn_approaching_groups(p, dt):
    global opening_delay
    if opening_queue:
        opening_delay = max(0, opening_delay - dt)
        if opening_delay == 0:
            spawn_opening_giant()
        return
    while approaching_groups and approaching_groups[0][0] < p.x:
        approaching_groups.pop(0)          # 이미 지나간 무리는 건너뛴다
    if not approaching_groups:
        return
    edge = camera.x + camera.view_w()
    spawn_x = edge + BEAST_OPENING_LEAD
    start, kinds = approaching_groups[0]
    if start > spawn_x:
        return
    left = camera.x - BEAST_GROUP_LEAD
    right = spawn_x + GIANT_LEAP_GAP + GIANT_SPAWN_LANE_PAD
    nearby = sum(g.alive() and not g.boss and left <= g.x <= right
                 for g in play_mode.giants())
    if nearby + len(kinds) > BEAST_APPROACH_LIMIT:
        return
    approaching_groups.pop(0)
    opening_queue.extend(kinds)
    opening_lanes.clear()
    spawn_opening_giant()


def steady_beast_giant(giant):
    giant.turn_t = giant.run_cd = math.inf    # 기행종도 지나가는 동안 제자리에서 방향을 바꾸지 않는다
    giant.run_pace = BEAST_GIANT_PACE


def spawn_opening_giant():
    global opening_delay
    kind, preferred_lane = opening_queue.pop(0)
    edge = camera.x + camera.view_w()
    x, lane = map_data.approach_spawn(edge + BEAST_OPENING_LEAD, preferred_lane,
                                     other_lanes=range(1, FLOORS), skip=opening_lanes)
    opening_lanes.add(lane)
    giant = play_mode.spawn(kind, x, lane=lane)
    steady_beast_giant(giant)
    giant.rally_to(edge - BEAST_GROUP_ARRIVAL, pace=BEAST_GIANT_PACE, only_left=True)
    opening_delay = BEAST_GROUP_INTERVAL


def init(origin=0.0):
    global started, done_t, entrance_t, barrage_t, beast_origin
    global guard_delay, last_guard_lane
    global transform_t, transform_bolt
    beast_origin = origin
    global route_phase
    import spear_guide
    route_phase = None
    spear_guide.stop()
    horde.clear()
    horde_reserve.clear()
    entrance_giants.clear()
    opening_queue.clear()
    guard_delay, last_guard_lane = 0.0, None
    transform_t = transform_bolt = None
    started, done_t, entrance_t, barrage_t = False, None, None, BARRAGE_FIRST
    shown.clear()
    play_mode.fortress.hidden = True            # 적 요새는 없다
    if not beast_origin:
        play_mode.wall.away = True              # 별도 판에서는 벽을 지키지 않는다
    global sub, sub_i, wall_i, quiet_t, meadow_t, bird_i
    sub, sub_i, wall_i = None, 0, 0
    quiet_t = None
    meadow_t, bird_i = 0.0, 0
    play_mode.player.titan_locked = mode == 'ending'
    global pause_ambient_on_shot, spawn_paused
    pause_ambient_on_shot = spawn_paused = mode == 'beast'
    if mode == 'ending':
        stop_ending_audio()
        sound.stop_bgm(0)
        clear_giants()
        map_data.restore_upper()
        map_data.hide_upper()                   # 모래밭·바닷가에는 발판이 없다
        p = play_mode.player
        p.speed_cap = ENDING_SPEED
        p.riding = True                         # 말을 타고 간다: 조작 없이 앞으로만 달린다
        camera.cinema, camera.bar_h = True, CINEMA_BAR   # 영화처럼 위아래 검은 띠, 자막은 아래 띠 안에
        camera.set_view(1.0, at=0.60)
        camera.bars = 1.0
        camera.y = camera.follow_y = -CINEMA_BAR      # 땅을 띠 위로 올린다 (주인공이 띠에 가리지 않게)
        p.ride_to = SEA_AT + 150.0              # 바닷가에 닿으면 천천히 멈춘다
        camera.reset(p.x)
        play_mode.background.after_mid = draw_wall
        play_mode.background.ending = True
    else:
        map_data.restore_upper()
        if mode == 'beast':
            camera.set_view(FIELD_CAMERA_ZOOM, now=True)
        play_mode.player.speed_cap = None
        play_mode.player.riding = False


def clear_giants():
    for g in list(play_mode.giants()):
        game_world.remove_object(g)


def update(dt):
    global started, done_t
    p = play_mode.player
    if p.dead or (play_mode.end_t is not None and done_t is None):
        return
    if not started:
        started = True
        play_mode.hud.show_banner(*BANNER[mode])
    if mode == 'ending':
        update_ending(dt, p)
    elif mode == 'beast':
        beast = next((g for g in play_mode.giants() if g.kind == 'thrower'), None)
        if ('beast_show' not in shown and p.x >= beast_origin + BEAST_SHOW_X
                and not p.held and not camera.shots):
            shown.add('beast_show')
            beast = play_mode.spawn('thrower', beast_origin + BEAST_AT, lane=0)
            beast.planted = True
            approaching_groups.clear()
            opening_queue.clear()
            horde_reserve[:] = [kind for kind, count in HORDE_KINDS for _ in range(count)]
            random.shuffle(horde_reserve)
            beast_entrance(beast)
        if not camera.shots:
            for giant in entrance_giants:
                giant.cinematic_march = False
            entrance_giants.clear()
            if 'beast_show' not in shown:
                spawn_approaching_groups(p, dt)
        if beast is not None and entrance_t is not None:
            update_beast_entrance(dt, beast)
        if beast is not None and beast.alive() and not camera.shots and entrance_t is None:
            update_barrage(dt, p)
            if p.x >= beast_origin + HORDE_GO_X:
                update_horde(p, dt)
        if done_t is None and beast is not None and not beast.alive():
            done_t = 0.0
            play_mode.hud.show_banner('짐승 거인 격파', '')
            start_spear_route(beast.x)
        if done_t is not None and done_t >= ARMOR_ENTRY_DELAY and update_spear_route(p):
            return
    else:
        update_high_floors()
        if transform_t is not None:
            update_colossal_transform(dt)
            return
        import armor_stage
        armor_stage.update_spear(dt)
        # 높은 층(계단)에 오르면 카메라를 빼서 초대형 그림이 덜 커 보이고 주변 계단도 보이게 한다
        if COLOSSAL_FIXED_VIEW:
            camera.target_zoom = colossal_zoom
        else:
            camera.target_zoom = TALL_ZOOM if map_data.tall() and p.y > LANE_Y[FLOORS - 1] else 1.0
        boss = next((g for g in play_mode.giants() if g.kind == 'colossal'), None)
        if boss is not None and 'colossal' not in shown:
            shown.add('colossal')
            colossal_entrance(boss)
        if done_t is None and boss is not None and not boss.alive():
            done_t = 0.0
            play_mode.hud.show_banner('초대형 거인 격파', '시간시나 탈환')
            sound.stop_bgm(1600)
            record = (play_mode.kills, play_mode.upgrades_taken, play_mode.play_time)
            finish_to('s4_end', prepare_next('ending', record=record))
    if done_t is not None:
        done_t += dt


def start_spear_route(from_x):
    """짐승 거인을 쓰러뜨린 뒤: 걸어가는 동안 배경이 시가지로 바뀌고 → 뇌창을 얻고 → 사용법을 보며 걷다가
    → 안내가 끝날 즈음 갑옷 거인이 나타난다. 그만큼 길을 이어 깐다."""
    global route_from, route_phase
    import spear_guide
    import stage1
    route_from, route_phase = from_x, 'walk'
    spear_guide.stop()
    right = from_x + SPEAR_ROUTE_LEN
    if right > map_data.world_right():
        map_data.extend_city(beast_origin, right)
    stage1.extend_playable(right)
    play_mode.background.enter_armor_town(from_x + SPEAR_ROUTE_TOWN, now=True)   # 걸어갈수록 시가지 배경으로


def update_spear_route(p):
    """갑옷 거인전으로 넘어가면 True."""
    global route_phase
    import spear_guide
    import spear_card_mode
    if route_phase == 'walk' and p.x >= route_from + SPEAR_ROUTE_TOWN + SPEAR_ROUTE_GET:
        if p.has_spear:
            route_phase = 'guide'
            spear_guide.start()
        elif not play_mode.demo.ON and not p.held and not p.dead:
            route_phase = 'card'
            spear_card_mode.offer(lambda: (spear_guide.start(), set_route_phase('guide')))
        elif play_mode.demo.ON:
            import upgrade
            upgrade.apply(upgrade.SPEAR_CARD)
    elif route_phase == 'guide':
        spear_guide.update(game_framework.frame_time)
        if spear_guide.done():
            route_phase = 'armor'
            import armor_stage
            armor_stage.enter_from_beast(p.x + ARMOR_ROUTE_AHEAD, beast_origin)
            return True
    return False


def set_route_phase(phase):
    global route_phase
    route_phase = phase


def update_horde(p, dt):
    """남은 호위가 줄어들면 화면 밖에서 다음 호위가 달려온다."""
    global guard_delay, last_guard_lane
    guard_delay = max(0.0, guard_delay - dt)
    active = sum(g.alive() for g in horde)
    if active >= BEAST_ACTIVE_GUARDS or not horde_reserve or guard_delay > 0:
        return
    start = camera.x + camera.view_w() + BEAST_GROUP_LEAD
    direction, limit = -1, map_data.world_right() - (MAP_W - FORTRESS_X)
    if start > limit:
        start, direction, limit = camera.x - BEAST_GROUP_LEAD, 1, camera.x - 64
    preferred = (2 + len(horde)) % FLOORS
    x, lane = map_data.approach_spawn(start, preferred, other_lanes=range(1, FLOORS),
                                     skip=(last_guard_lane,), limit=limit)
    giant = play_mode.spawn(horde_reserve.pop(0), x, lane=lane)
    steady_beast_giant(giant)
    giant.dir, giant.guard = direction, p.x
    horde.append(giant)
    guard_delay, last_guard_lane = BEAST_GUARD_INTERVAL, lane


def cut_rock_x():
    """등장 연출에서 날아가는 바위의 x (카메라가 따라간다). 바위가 아직 손에 있으면 짐승 손 자리"""
    global rock_x
    from projectile import Rock
    for r in game_world.objects(LAYER_PROJECTILE):
        if isinstance(r, Rock) and r.glide and r.lead:
            rock_x = r.x
            return rock_x
    if rock_x is not None:                       # 바위가 부서진 뒤: 떨어진 자리에 머문다
        return rock_x
    beast = next((g for g in play_mode.giants() if g.kind == 'thrower'), None)
    return camera.center_x() if beast is None else beast.x


rock_x = None             # 등장 연출에서 날아간 바위의 마지막 x


barrage_t = BARRAGE_FIRST   # 다음 바위 무더기까지 남은 시간


def update_barrage(dt, p):
    """한 발은 달리는 대상의 앞을 노리고 나머지는 여러 높이의 발판에 흩뿌린다."""
    global barrage_t
    from projectile import Rock, rock_target, rock_landing_lane
    if p.x >= beast_origin + BEAST_AT - BEAST_THROW_R or p.dead:
        return
    barrage_t -= dt
    if barrage_t > 0:
        return
    barrage_t = BEAST_THROW_GAP
    count = BEAST_ROCKS_PER_THROW if 'barrage' in shown else BEAST_FIRST_ROCKS
    shown.add('barrage')
    sound.sfx('beast_rock_throw', volume=45)
    sx = camera.x + camera.view_w() + 150
    target = rock_target(p)
    for i in range(count):
        flight = BARRAGE_FLIGHT * random.uniform(0.85, 1.15)
        if i == 0:                              # 첫 바위는 같은 속도로 달렸을 때 도착할 자리를 노린다
            near, far = BARRAGE_SPREAD
            offset = max(near, min(far, target.vx * flight))
        else:
            offset = random.uniform(*BARRAGE_SPREAD)
        tx = max(WALL_X, min(map_data.world_right(), (target.x if i == 0 else p.x) + offset))
        lane = rock_landing_lane(tx, target.floor() if i == 0 else None)
        r = Rock(sx + random.uniform(0, 300), SCREEN_H + random.uniform(60, 260), tx, LANE_Y[lane],
                 size=BEAST_ROCK_SIZE, flight=flight, lane=lane, hit_allies=True)
        game_world.add_object(r, LAYER_PROJECTILE)


entrance_t = None         # 짐승 등장 연출이 시작되고 지난 시간 (None 이면 연출 중이 아니다)


def beast_entrance(beast):
    """검은 띠 안에서 짐승을 보여 주고, 던진 바위를 따라 주인공에게 돌아온다."""
    global entrance_t
    global rock_x
    entrance_t, rock_x = 0.0, None
    for kind, dx in BEAST_ENTRANCE_GIANTS:
        giant = play_mode.spawn(kind, beast.x + dx, lane=0)
        steady_beast_giant(giant)
        giant.idle = True
        giant.guard = giant.x - BEAST_ENTRANCE_ADVANCE
        entrance_giants.append(giant)
        horde.append(giant)
        horde_reserve.remove(kind)
    p = play_mode.player                        # 연출 동안 멈춰 있으니 지금 자리 앞에 떨어진다
    beast.throw_target = (p.x + BEAST_ROCK_AHEAD, LANE_Y[0])
    beast.throw_glide = (BEAST_ROCK_T, BEAST_ROCK_TOP)
    zoom = max(camera.ZOOM_MIN, camera.target_zoom * BOSS_ENTRANCE_ZOOM_SCALE)
    y = camera.letterbox_floor_y(LANE_Y[0], zoom)
    beast_y = max(y, beast.y + beast.size * 1.1 - (SCREEN_H - camera.bar_h) / zoom)
    camera.play([dict(x=beast.x, zoom=zoom, y=beast_y, move=BEAST_PAN, hold=BEAST_HOLD),
                 dict(track=cut_rock_x, zoom=zoom, y=y, move=beast.throw_glide[0]),      # 날아가는 바위를 따라 주인공 쪽으로
                 dict(x=None, zoom=camera.target_zoom, move=BEAST_BACK)])          # 바위가 부서진 뒤 원래 자리로
    play_mode.hud.show_banner('짐승 거인', '붉은 낙하 표시를 피하며 거인과 싸워라')


def update_beast_entrance(dt, beast):
    """등장 연출: 카메라가 짐승에 닿으면 바위를 한 번 던진다"""
    global entrance_t
    from giant import THROW_TIME
    was = entrance_t
    entrance_t += dt
    if 'horde_march' not in shown and camera.x <= beast.x <= camera.x + camera.view_w():
        shown.add('horde_march')
        for giant in entrance_giants:
            giant.idle = False
            giant.cinematic_march = True
    if was < BEAST_THROW_AT <= entrance_t:
        beast.state, beast.state_t = 'throw', THROW_TIME
        beast.grabbed = False
    if entrance_t >= BEAST_THROW_AT + THROW_TIME:    # 바위가 손을 떠났으면 그 뒤로는 평소대로 (다가오면 던진다)
        beast.throw_target = None
        beast.throw_cd = BEAST_THROW_GAP
        entrance_t = None


def on_wheel(dy):
    """초대형 거인전: 휠을 올리면 당기고(평소 카메라까지), 내리면 뺀다(15층 높이까지)."""
    global colossal_zoom
    if mode != 'colossal' or transform_t is not None or camera.shots:
        return
    colossal_zoom *= (1 + COLOSSAL_ZOOM_STEP) ** dy
    colossal_zoom = max(COLOSSAL_ZOOM_FAR, min(COLOSSAL_ZOOM_NEAR, colossal_zoom))


def fixed_view_y():
    """초대형 판(변신 뒤)은 12층이 모두 보이는 높이에 화면을 고정한다. 아니면 None."""
    if COLOSSAL_FIXED_VIEW and mode == 'colossal' and transform_t is None:
        z = camera.zoom
        view_h = SCREEN_H / z
        ground = LANE_Y[0] - LANE_Y[0] / z               # 땅이 화면 바닥 바로 위에 온다
        top = LANE_BASE + LANE_GAP * 15 - view_h         # 15층 높이보다 위는 보이지 않게
        follow = play_mode.player.y - view_h * 0.45      # 당긴 화면에서는 주인공 높이를 따라간다
        return max(ground, min(follow, top))
    return None


def update_high_floors():
    """위층 발판은 화면 둘레에만 둔다. 같은 자리에는 늘 같은 발판이라 생기고 사라지는 게 보이지 않는다."""
    left = camera.x - HIGH_LANE_MARGIN
    map_data.raise_near(left, camera.x + camera.view_w() + HIGH_LANE_MARGIN)


def colossal_city(x, city_left, city_right):
    """초대형 앞 계단을 깔고, 초대형이 걸어올 길(우리 벽까지)에도 높은 층과 가스 보급을 둔다."""
    from gas_pickup import GasPickup, upper_floor

    map_data.raise_city(min(city_left, WALL_X + 10), city_right)
    map_data.raise_near(WALL_X, city_right)      # 보급 자리를 고를 때만 온 길에 깔고, 이후로는 화면 둘레만 남긴다
    stair_start = max(city_left, x - COLOSSAL_STAIRS[0])
    stair_end = x - COLOSSAL_STAIRS[1]
    game_world.add_object(GasPickup(stair_start + 230, play_mode.player, 0), LAYER_BUILDING)
    for floor in range(5, FLOORS_MAX, 5):
        spans = [span for span in map_data.lanes[floor] if span[0] < stair_end and span[1] > stair_start]
        if not spans:
            continue
        target = stair_start + 540 + floor * 42
        left, right = min(spans, key=lambda span: abs(min(span[1], max(span[0], target)) - target))
        supply_x = min(right - 55, max(left + 55, target))
        game_world.add_object(GasPickup(supply_x, play_mode.player, floor), LAYER_BUILDING)
    for i, supply_x in enumerate(range(round(WALL_X + 600), round(stair_start) - 300, round(COLOSSAL_GAS_GAP))):
        floor = upper_floor(supply_x, (0, 5, 10)[i % 3]) if i % 3 else 0
        game_world.add_object(GasPickup(supply_x, play_mode.player, floor), LAYER_BUILDING)


def preview_colossal():
    """타이틀에서 갑옷 거인을 이긴 직후를 준비해 같은 변신 연출을 재생한다."""
    import armor_stage
    import upgrade

    game_framework.change_mode(prepare('armor'))
    p, boss = play_mode.player, armor_stage.boss
    p.x = boss.x - 270
    if not p.has_spear:
        upgrade.apply(upgrade.SPEAR_CARD)
    armor_stage.spear_card_due = False          # 미리보기: 뇌창 획득 화면 없이 바로 변신 연출
    p.has_tornado = True
    play_mode.pending_upgrades = 0
    camera.reset(armor_stage.camera_focus(p))
    boss.damage(boss.hp)


def enter_colossal(armor_x, city_left):
    """갑옷 거인 뒤의 길을 열고, 같은 배경과 주인공을 둔 채 초대형 변신으로 이어진다."""
    global colossal_zoom
    colossal_zoom = COLOSSAL_VIEW_ZOOM
    global mode, spawn_paused, started, done_t, transform_t, transform_x, transform_bolt
    p = play_mode.player
    mode, spawn_paused, started, done_t = 'colossal', True, True, None
    transform_t, transform_bolt = 0.0, None
    transform_x = max(p.x + 2350, armor_x + 2750)
    right = max(p.move_bounds[1], transform_x + 1380)
    camera.right_edge = max(camera.right_edge, right + 310, transform_x + SCREEN_W / (2 * COLOSSAL_OVERVIEW) + 200)
    colossal_city(transform_x, city_left, camera.right_edge)
    play_mode.stage = __import__(__name__)
    p.move_bounds = (p.move_bounds[0], right)
    p.invuln = max(p.invuln, 1.8)
    p.spear_equipped = False
    if p.hook_giant is not None and not p.hook_giant.alive():
        p.state_machine.handle_event(('FALL', None))
        p.hook_giant = None
    shown.clear()
    shown.add('colossal')
    ground = LANE_Y[0]
    follow_y = max(0.0, p.y - SCREEN_H * 0.46)
    camera.set_view(FIELD_CAMERA_ZOOM)
    camera.play([
        # 땅은 평소처럼 아래 검은 띠 바로 위에 둔다 (더 내려가면 풀밭 띠가 두껍게 보인다)
        dict(x=transform_x - 280, zoom=COLOSSAL_WIDE_ZOOM, y=camera.letterbox_floor_y(ground, COLOSSAL_WIDE_ZOOM),
             move=COLOSSAL_APPROACH_TIME),
        dict(x=transform_x, zoom=2.0, y=camera.letterbox_floor_y(ground, 2.0),
             move=COLOSSAL_CLOSEUP_MOVE, hold=COLOSSAL_CLOSEUP_HOLD),
        dict(x=transform_x, zoom=COLOSSAL_WIDE_ZOOM, y=camera.letterbox_floor_y(ground, COLOSSAL_WIDE_ZOOM),
             move=0.60, hold=0.90),                                   # 넓게 빼고 손을 깨문다
        dict(x=transform_x, zoom=COLOSSAL_OVERVIEW, y=COLOSSAL_OVERVIEW_Y, move=1.30, hold=1.45),   # 번개 → 초대형 온몸
    ] + ([dict(x=None, zoom=COLOSSAL_VIEW_ZOOM, y=COLOSSAL_VIEW_Y, move=1.30)] if COLOSSAL_FIXED_VIEW else [
        dict(x=None, zoom=0.52, y=follow_y, move=1.30),
        dict(x=None, zoom=FIELD_CAMERA_ZOOM, y=follow_y, move=0.70),
    ]))


def update_colossal_transform(dt):
    global transform_t, transform_bolt
    start = transform_t
    transform_t += dt
    if start < COLOSSAL_BOLT_AT <= transform_t:
        transform_bolt = effect.RisingBolt(transform_x, LANE_Y[0], 1.6)
        sound.sfx('giant_attack')
        camera.shake(1.3, 26)
        play_mode.background.ignite_town(transform_x)
    if transform_bolt and not transform_bolt.update(dt):
        transform_bolt = None
    if start < COLOSSAL_REVEAL_AT <= transform_t:
        col = play_mode.spawn('colossal', transform_x, lane=0)
        play_mode.flash_t = 0.12
        for _ in range(78):
            side = random.choice((-1, 1))
            effect.add(effect.Puff(
                col.x + random.uniform(-570, 570), col.y + random.uniform(0, col.size * 0.84),
                random.choice(((234, 228, 217), (203, 197, 191), (247, 240, 230))),
                random.uniform(420, 1150), random.uniform(1.8, 4.2),
                side * random.uniform(160, 600), random.uniform(120, 540), 0.91))
    if not camera.in_shot():
        transform_t = transform_bolt = None
        play_mode.hud.show_banner('초대형 거인', '불타는 시간시나')


def colossal_entrance(col):
    """단독 판에서도 온몸을 보여 준 뒤 주인공에게 돌아온다."""
    global colossal_zoom
    colossal_zoom = COLOSSAL_VIEW_ZOOM
    p = play_mode.player
    col.x = p.x + ENTRANCE_GAP
    col.speed = 0.0
    colossal_city(col.x, p.move_bounds[0], camera.right_edge)
    camera.play([dict(x=col.x, zoom=COLOSSAL_OVERVIEW, y=COLOSSAL_OVERVIEW_Y, move=1.4, hold=2.6),
                 dict(x=None, zoom=COLOSSAL_VIEW_ZOOM if COLOSSAL_FIXED_VIEW else 1.0,
                      y=COLOSSAL_VIEW_Y if COLOSSAL_FIXED_VIEW else 0.0, move=1.6)])
    camera.shake(1.2, 12)
    for i in range(30):
        effect.steam(col.x + random.uniform(-300, 300), random.uniform(0, col.size), 1, 60, (238, 232, 226), 160)


def say(who, text, dur=SUB_TIME):
    global sub
    sub = [who, text, 0.0, dur]


INTRO_LINES_AT = 1.5      # 결말: 성문 장면이 시작되고 이만큼 지나면 첫 대사


def intro_update(dt, tick=True):
    """결말: 성문이 열리는 장면부터 초원 대사를 차례로 띄운다 (play_mode 가 시작 장면 동안 부른다)"""
    global sub_i
    if mode != 'ending':
        return
    if tick:
        update_ending_audio(dt, play_mode.player)
    if tick and sub is not None:
        sub[2] += dt
    if play_mode.intro_t < INTRO_LINES_AT:
        return
    if (sub is None or sub[2] >= sub[3]) and sub_i < len(ENDING_LINES):
        say(*ENDING_LINES[sub_i])
        sub_i += 1


def update_ending_audio(dt, p):
    global meadow_t, bird_i
    wanted = set()
    if quiet_t is None:
        if abs(p.vx) >= RIDE_STAND_BELOW:
            wanted.add('ending_hooves_group')
        if camera.x < WALL_START - SCREEN_W:
            if p.x >= SAND_AT:
                wanted.add('ending_sand')
            elif p.x >= WALL_X + 120:
                wanted.add('ending_grass')
                meadow_t += dt
                if bird_i < len(MEADOW_BIRD_TIMES) and meadow_t >= MEADOW_BIRD_TIMES[bird_i]:
                    sound.sfx('ending_bird')
                    bird_i += 1
    elif quiet_t >= QUIET_TIME:
        wanted.add('sea_waves')
    for name in tuple(ending_loops):
        if name not in wanted:
            sound.stop_sfx_loop(ending_loops.pop(name))
    for name in sorted(wanted - ending_loops.keys()):
        if name == 'sea_waves':
            ending_loops[name] = sound.sfx_loop(name, fade_ms=WAVES_FADE)
        else:
            ending_loops[name] = sound.sfx_loop(name)


def stop_ending_audio():
    for channel in ending_loops.values():
        sound.stop_sfx_loop(channel)
    ending_loops.clear()


def camera_focus(p):
    if p.riding and (not p.riders or p.riders[-1].x < WALL_X + 55):
        # 마지막 말이 문 바깥으로 나올 때까지 성문도 화면 안에 둔다.
        return min(p.x, WALL_X - 150 + camera.view_w() * camera.follow_at)
    return p.x


def ending_return_ready():
    return quiet_t is not None and quiet_t >= QUIET_TIME + WAVES_TIME + ENDING_RECORD_FADE and done_t is None


def request_ending_return():
    global done_t
    if mode == 'ending' and ending_return_ready():
        done_t = 0.0
        sound.stop_sfx_loop(ending_loops.get('sea_waves'), fade_ms=round(END_FADE * 1000))


def update_ending(dt, p):
    """바다가 보이면 정적 뒤 파도를 들려주고, 돌아가기 입력을 기다린다."""
    global wall_i, quiet_t
    clear_giants()                              # 벽 밖에는 거인이 없다
    for a in list(game_world.objects(LAYER_ALLY)):   # 전투 중에만 쓰는 동료를 정리한다
        game_world.remove_object(a)
    update_ending_audio(dt, p)
    camera.target_zoom = 1.0                    # 결말도 평소 배율 그대로
    # 벽이 화면을 가리는 동안 먼 언덕을 걷어내고 뒤에 바다를 깐다.
    covered_at = wall_layer()[0] / WALL_P
    play_mode.background.mid_k = 1.0 - camera.smooth((camera.x - covered_at) / 760.0)
    if sub is not None:
        sub[2] += dt
    free = sub is None or sub[2] >= sub[3]
    if sub_i < len(ENDING_LINES):               # 초원
        intro_update(dt, False)
        return
    if wall_i < len(WALL_LINES):                # 벽 발견
        if free and camera.x >= WALL_START - SCREEN_W + WALL_SEEN:
            say(*WALL_LINES[wall_i])
            wall_i += 1
        return
    if quiet_t is None:                         # 바다가 보이기 시작하면 발굽 소리를 끊고 정적
        if free and camera.x >= WALL_END - SCREEN_W + SEA_SEEN:
            quiet_t = 0.0
            stop_ending_audio()
        return
    quiet_t += dt
    if play_mode.demo.ON:
        request_ending_return()
    if done_t is not None and done_t >= END_FADE:
        game_framework.change_mode(title())


def draw_glare():
    """수평선 위 햇무리와 물 위로 늘어진 빛길 (화면에 붙여 그린다: 해는 멀어서 걸어도 따라온다). 언덕이 걷힌 뒤에만"""
    k = 1.0 - play_mode.background.mid_k
    if k <= 0:
        return
    img = render.image('sun_glare_px.png', pixel=True)
    camera.screen_scale()
    flick = 0.85 + 0.15 * math.sin(play_mode.background.t * 3.1)   # 햇빛이 살짝 일렁인다
    render.tint(img, (255, 255, 255), 0.9 * k * flick)
    img.draw_to_origin(SCREEN_W * 0.62 - img.w / 2, SCREEN_H - SEA_HORIZON_Y - img.h + 120)
    render.untint(img)


def wall_layer():
    """벽의 왼쪽·오른쪽 끝 (시차 층 좌표). 화면 x = 층 x - 카메라 x × WALL_P"""
    l0 = SCREEN_W + (WALL_START - SCREEN_W) * WALL_P   # 카메라가 WALL_START - 화면폭 에 오면 오른쪽에서 들어온다
    l1 = SCREEN_W + (WALL_END - SCREEN_W) * WALL_P     # 카메라가 WALL_END - 화면폭 을 지나면 왼쪽으로 사라지기 시작
    return l0, l1


def draw_wall():
    """결말: 모래 언덕 앞에 길게 선 높은 벽. 언덕과 바다(먼 층)를 가린다. 벽 너머로는 햇빛이 바다에 반짝인다"""
    draw_glare()
    l0, l1 = wall_layer()
    x0, x1 = l0 - camera.x * WALL_P, l1 - camera.x * WALL_P
    if x1 < 0 or x0 > SCREEN_W:
        return
    img = render.image('ending_wall_px.png', pixel=True)
    camera.screen_scale()
    img.draw_to_origin(x0, 65, x1 - x0, SCREEN_H * 0.85)


def finish_to(script, after):
    import story_mode
    story_mode.prepare(script, after)
    play_mode.next_mode = story_mode
    play_mode.end_t = WIN_DELAY


def prepare_next(name, *, record=None):
    """이야기 장면이 끝나면 이어질 판 (이야기 장면이 시작될 때가 아니라 지금 정해 둔다)"""
    return Next(name, record)


class Next:
    """이야기 장면 다음에 그 판을 준비하고 play_mode 를 시작하는 껍데기 모드"""

    def __init__(self, name, record):
        self.name = name
        self.record = record

    def init(self):
        pass

    def finish(self):
        pass

    def pause(self):
        pass

    def resume(self):
        pass

    def handle_events(self):
        pass

    def update(self):
        game_framework.change_mode(prepare(self.name, record=self.record))

    def draw(self):
        pass


def title():
    import title_mode
    return title_mode


def toggle_spear():
    p = play_mode.player
    if mode in ('beast', 'colossal') and p.has_spear:   # 짐승 격파 뒤 뇌창을 받아 사용법을 따라 해 본다
        import armor_stage
        armor_stage.toggle_spear()
    else:
        p.try_titan()


def aim_point(p):
    from armor_stage import aim_point as spear_aim_point
    return spear_aim_point(p)


def fire_spear(x, y):
    from armor_stage import fire_spear as launch

    col = next((g for g in play_mode.giants() if g.kind == 'colossal' and g.alive()), None)
    if col is None:
        return

    def impact(tx, ty):
        if math.dist((tx, ty), col.nape()) <= ARMOR_SPEAR_RADIUS:
            dealt, _ = col.hit('neck', COLOSSAL_SPEAR_DAMAGE)
        else:
            return
        effect.damage_number(tx, ty + 40, dealt, False, 29)

    launch(x, y, impact)


def draw_world():
    if transform_t is None:
        if mode == 'colossal':
            from armor_stage import draw_spear_aim
            draw_spear_aim()
        return
    if transform_t < COLOSSAL_REVEAL_AT:
        image = render.image('boss/colossal_soldier.png', pixel=True)
        frame = 1  # 첫 장면부터 옆모습을 보여 준다
        if transform_t >= COLOSSAL_BITE_AT:
            bite_frames = image.w // SOLDIER_CELL_W - 2
            age = (transform_t - COLOSSAL_BITE_AT) / (COLOSSAL_BOLT_AT - COLOSSAL_BITE_AT)
            frame = 2 + min(bite_frames - 1, int(age * bite_frames))
        sx, sy = camera.to_screen(transform_x, LANE_Y[0])
        image.clip_draw(frame * SOLDIER_CELL_W, 0, SOLDIER_CELL_W, SOLDIER_CELL_H,
                        sx, sy + (SOLDIER_FEET - SOLDIER_CELL_H / 2) * SOLDIER_SCALE,
                        SOLDIER_CELL_W * SOLDIER_SCALE, SOLDIER_CELL_H * SOLDIER_SCALE)
    if transform_bolt:
        transform_bolt.draw()


def draw_subtitle(who, text, t, duration, type_rate=SUB_TYPE):
    """영화 자막을 아래 검은 띠 한가운데에 한 글자씩 띄운다."""
    if not 0 < t < duration:
        return
    y = camera.bar_h / 2
    alpha = min(1.0, t / 0.3, (duration - t) / 0.5)
    if who:
        render.text(who, SCREEN_W / 2, y + 34, 16, (255, 220, 170), 'center', alpha=alpha)
    render.text(text[:int(t * type_rate)], SCREEN_W / 2, y, 22, (245, 242, 236), 'center', alpha=alpha)


def draw_hud():
    if mode == 'beast':
        import spear_guide
        spear_guide.draw()
    if mode != 'ending':
        if mode == 'colossal':
            if transform_t is not None:
                start = COLOSSAL_DIALOGUE_START
                for end, line in COLOSSAL_DIALOGUE:
                    if transform_t < end:
                        draw_subtitle('', line, transform_t - start, end - start, COLOSSAL_SUB_TYPE)
                        break
                    start = end
            elif not camera.in_shot():
                render.text('마우스 휠 · 화면 확대 / 축소', SCREEN_W / 2, 26, 16, (245, 242, 236), 'center')
                if play_mode.player.has_spear:
                    from armor_stage import draw_spear_hud
                    draw_spear_hud()
        return
    if sub is not None:
        draw_subtitle(*sub)
    if quiet_t is None or quiet_t <= QUIET_TIME + WAVES_TIME:
        return

    fade = min(1.0, (quiet_t - QUIET_TIME - WAVES_TIME) / ENDING_RECORD_FADE)
    shade = camera.smooth(fade)
    render.rect(0, 0, SCREEN_W, SCREEN_H, (10, 15, 24), ENDING_RECORD_SHADE * shade)
    cx, cy = SCREEN_W / 2, SCREEN_H / 2
    color = (245, 242, 236)
    if ending_record is None:
        render.text('엔딩 미리보기', cx, cy, 22, color, 'center', alpha=shade)
    else:
        kills, upgrades, seconds = ending_record
        minutes, seconds = divmod(int(seconds), 60)
        render.text('작전 기록', cx, cy + 34, 24, color, 'center', alpha=shade)
        render.text(f'거인 처치 {kills}마리   ·   강화 {upgrades}회', cx, cy - 14, 19, color, 'center', alpha=shade)
        render.text(f'클리어 시간  {minutes:02d}:{seconds:02d}', cx, cy - 50, 19, color, 'center', alpha=shade)
    if ending_return_ready():
        render.text('Enter · 타이틀로', cx, 34, 14, color, 'center', alpha=0.72)
    if done_t is not None:
        render.rect(0, 0, SCREEN_W, SCREEN_H, (0, 0, 0), min(255, 255 * done_t / END_FADE))
