import math
import random

from pico2d import *
from sdl2 import SDL_SCANCODE_TAB

import camera
import effect
import game_framework
import game_world
import map_data
import pause_mode
import render
import result_mode
import ripple
import demo
import stage1
stage = stage1        # boss_stage.prepare가 다음 판의 규칙을 고른다
import titan as titan_mod
import sound
import upgrade
import upgrade_mode
import wall_view
import spear_guide
from background import Background
from config import *

player = None
wall = None
fortress = None
background = None
hud = None
cannons = 0
cart_list = []
kills = 0
upgrades_taken = 0
next_upgrade = 3
upgrade_gap = 4
pending_upgrades = 0
play_time = 0.0
battle_bgm = None
end_t = None
spawn_t = {}
hitstop = 0.0       # 목덜미를 벨 때 잠깐 멈추는 시간
flash_t = 0.0       # 처치할 때 화면 번쩍임
visited = set()
farthest_x = 0.0    # 주인공이 가 본 가장 먼 곳 (새로 나오는 거인 크기를 정한다)
bosses_spawned = set()


def giants():
    return game_world.objects(LAYER_GIANT)


def allies():
    """쓰러지지 않은 동료들"""
    return [a for a in game_world.objects(LAYER_ALLY) if a.alive()]


def carts():
    """부서지지 않은 수레 대포들"""
    return [c for c in cart_list if c.alive()]


def player_dead():
    return False


# ------------------------------------------------ 게임 사건
def on_giant_killed(g):
    global kills, next_upgrade, upgrade_gap, pending_upgrades, first_boss_down
    kills += 1
    if g.kind == ZONES[0].get('boss'):
        first_boss_down = True          # 이제부터 거인이 원래대로 나온다
    if kills >= next_upgrade:
        pending_upgrades += 1
        next_upgrade += upgrade_gap
        upgrade_gap += 1


def neck_juice(g, dmg, killed, face, big=True):
    """목덜미를 벴을 때의 타격감: 일섬, 큰 궤적, 핏빛 불꽃, 큰 숫자, 멈칫, 흔들림, 번쩍임"""
    global hitstop, flash_t
    sound.sfx('slash_crit')
    nx, ny = g.nape()
    s = 1.0 if big else 0.55
    effect.add(effect.Streak(nx, ny, -0.6 * face, (280 + g.size * 0.25) * s, 22 * s))
    effect.add(effect.BigArc(nx, ny, (160 + g.size * 0.12) * s, face, -0.25))
    effect.add(effect.Spray(nx, ny, (0.0 if face > 0 else math.pi) - 0.35 * face, int(28 * s)))
    effect.damage_number(nx + 10 * face, ny + 60, dmg, g.crit, int(35 * s))
    if not big:
        return
    if killed:
        hitstop = max(hitstop, 0.16)
        flash_t = 0.12
        camera.shake(0.32, 11 + g.k)
    else:
        hitstop = max(hitstop, 0.075)
        camera.shake(0.16, 7)


def body_juice(g, y, face, killed, big=True):
    """몸통을 벴을 때의 타격감: 짧게 멈칫, 작은 흔들림, 베인 자리에서 튀는 불꽃, 묵직한 소리"""
    global hitstop, flash_t
    sound.sfx('slash_crit')
    effect.add(effect.Spray(g.x - face * g.size * 0.08, y, (0.0 if face > 0 else math.pi) + 0.3 * face, 12))
    if big:
        hitstop = max(hitstop, 0.16 if killed else HITSTOP_BODY)
        camera.shake(0.1, 4)


DEATH_FADE = (0.5, 1.9)     # 쓰러진 뒤 (이만큼 지나서, 이 시간 동안) 화면이 점점 어두워진다
DEATH_END = 2.8             # 쓰러진 뒤 결과 화면으로 넘어가기까지 (어두워진 뒤 잠깐 머문다)


def on_player_down():
    """주인공이 쓰러졌다: 생명은 하나뿐이라 그대로 패배. 뒤로 넘어가는 동안 화면이 점점 어두워진다"""
    global end_t, hitstop, next_mode
    if end_t is None:
        end_t = DEATH_END
        hitstop = max(hitstop, 0.15)       # 마지막 한 방에 잠깐 멈칫
        camera.shake(0.6)
        result_mode.set_result(False, kills, upgrades_taken, play_time, 'dead', zone_of(player.x))
        import armor_stage
        if armor_stage.practice and getattr(stage, 'mode', None) == 'armor':
            import boss_stage                  # 갑옷 거인 연습: 결과 화면 없이 처음부터 다시
            next_mode = boss_stage.prepare('armor')
        sound.stop_bgm(2500 if result_mode.ending else 1200)


def death_dark():
    """쓰러진 뒤 화면을 덮는 어둠 (0~1)"""
    if not player.dead:
        return 0.0
    k = max(0.0, min(1.0, (player.death_t - DEATH_FADE[0]) / DEATH_FADE[1]))
    return k * k * (3 - 2 * k)


# ------------------------------------------------ 거인 생성
# 일반 거인 크기(1~5) 비율. 1m 거인은 없어서 첫 칸은 0. 맵을 나아갈수록(맵 길이를 아래 줄 수로 나눈 단계마다) 조금씩 커진다.
# 크기 4 는 드물게만, 크기 5 는 보스만 쓴다 (큰 거인이 흔하면 보스가 보스 같지 않다)
SIZE_WEIGHTS = [
    (0, 15, 0, 0, 0),
    (0, 30, 5, 0, 0),
    (0, 32, 13, 0, 0),
    (0, 34, 16, 2, 0),
    (0, 34, 18, 3, 0),
    (0, 34, 20, 4, 0),
    (0, 32, 15, 3, 0),
    (0, 34, 21, 5, 0),
    (0, 34, 22, 6, 0),
]
PRESET_GAP = 1300.0  # 처음부터 서 있는 거인 사이 거리
MAX_ALIVE = 22      # 처음에 한 번에 살아 있는 일반 거인 수 (길이 다 막히지 않게)
SPAWN_RAMP = 300.0  # 이 시간(초)에 걸쳐 거인이 점점 늘어 처음의 SPAWN_MAX 배가 된다
SPAWN_MAX = 2.0


def spawn_mult():
    """거인 수 배율: 처음 1배 → SPAWN_RAMP 초 뒤 SPAWN_MAX 배"""
    return 1 + (SPAWN_MAX - 1) * min(1.0, play_time / SPAWN_RAMP)


def size_stage(x):
    """x 까지 나아갔을 때 쓰는 SIZE_WEIGHTS 줄"""
    return max(0, min(len(SIZE_WEIGHTS) - 1, int(x / MAP_W * len(SIZE_WEIGHTS))))


def spawn(kind, x, k=None, lane=None, zone=None):
    """크기 k 거인을 x 에 낸다. k 가 없으면 zone(기본: x 가 있는 구간)의 비율로 고른다.
    층은 머리가 화면을 넘지 않는 층 중에서 무작위로 고른다."""
    from giant import Giant, KINDS, max_lane
    sizes = KINDS[kind]['size']
    if k is not None and k not in sizes:            # 그 종류가 낼 수 없는 크기면 가장 가까운 크기로
        k = min(sizes, key=lambda s: abs(s - k))
    if k is None:
        # 그 자리에 깔린 층 수보다 큰 거인은 내지 않는다 (층이 적은 초반엔 작은 거인 위주)
        floors = sum(1 for i in range(FLOORS) if any(x1 < x + 600 and x2 > x - 600 for x1, x2 in map_data.lanes[i]))
        weights = SIZE_WEIGHTS[size_stage(x if zone is None else farthest_x)]
        w = lambda s: weights[s - 1] if s <= len(weights) else 0
        allowed = [s for s in sizes if s <= floors and w(s) > 0] or [min(sizes)]
        k = random.choices(allowed, [w(s) or 1 for s in allowed])[0]
    top = min(max_lane(k), KINDS[kind].get('top', FLOORS))
    lanes = [i for i in range(top + 1) if map_data.segment_at(i, x)]
    if lane not in lanes:
        lane = random.choice(lanes)
    # 체력은 플레이 시간이 아니라 이야기 진행(구간)에 따라 오른다. 맵이 길어도 후반이 지나치게 단단하지 않게
    z = zone_of(x) if zone is None else zone
    g = Giant(kind, x, lane, k, 1 + 0.12 * z)
    game_world.add_object(g, LAYER_GIANT)
    return g


def progress():
    """주인공이 들어가 본 가장 먼 구간"""
    return max(visited) if visited else 0


def josa_i(word):
    """받침이 있으면 '이', 없으면 '가'"""
    c = ord(word[-1]) - 0xAC00
    return '이' if 0 <= c < 11172 and c % 28 else '가'


def spawn_boss(kind, x=None):
    g = spawn(kind, FORTRESS_X + 40 if x is None else x, lane=0, zone=progress())
    g.waiting = False
    where = '요새에서 나왔다' if x is None and not fortress.hidden else '나타났다'
    hud.show_message(f'{g.boss}{josa_i(g.boss)} {where}!', 3.0)


# 새로 나오는 거인 종류. 시간이 지날수록 다양해진다 (종류, 가중치, 나오기 시작하는 시간)
FORT_KINDS = [('normal', 40, 0), ('erratic', 6, 0), ('climber', 18, 60), ('swarm', 14, 120), ('armed', 30, 180)]


# 시작 장면 시간표 (초)
INTRO_PAN = 2.2            # 성벽을 가득 보여 주던 카메라가 오른쪽으로 옮겨 간다
INTRO_GATE = (2.3, 3.8)    # 성문 쇠창살이 올라간다
INTRO_WALK = 3.3           # 주인공이 성벽 속에서 달려 나오기 시작 (성문이 2/3쯤 열렸을 때)
INTRO_START_X = WALL_X - 100   # 주인공 처음 자리: 성문 뒤 성벽 속 (벽에 가려 안 보이고, 달려서 나온다)
INTRO_RUN = 2.4            # 성벽 밖으로 달려 나가는 시간 (멈추지 않고 달리던 그대로 조작을 넘겨받는다)
INTRO_END = INTRO_WALK + INTRO_RUN   # 조작 시작 (클릭하면 건너뛴다)
INTRO_CAM_FROM = -1200.0   # 처음 카메라 위치: 성벽이 화면을 가득 채운다
INTRO_WALK_TO = WALL_X + 2000  # 달려가는 목표: 시작 장면 안에는 닿지 않을 만큼 멀리 (그래서 줄곧 같은 속도로 달린다)
INTRO_SKIP_X = WALL_X + 150    # 건너뛰었을 때 주인공 자리
intro_t = 0.0

SPAWN_HIDE = (600.0, 2000.0)   # 새 거인은 화면 오른쪽 끝에서 이만큼 더 바깥에 만든다 (생기는 모습이 안 보이게)


def spawn_x():
    """새 거인이 나올 자리: 화면 오른쪽 바깥 조금 앞. 요새보다 멀리는 가지 않는다."""
    x = camera.x + camera.view_w() + random.uniform(*SPAWN_HIDE)
    return min(x, FORTRESS_X + 40)


def ambient_spawn_allowed(x):
    allowed = getattr(stage, 'ambient_spawn_allowed', None)
    return allowed is None or allowed(x)


first_boss_down = False   # 첫 보스를 쓰러뜨렸나
budget = {}               # 첫 보스 전까지 남은 일반 거인 수 {크기: 마리} (FIRST_BOSS_BUDGET)


def size_unlock(k, level):
    """첫 보스 전 익숙해진 정도(level 0~1)에 따라 크기 k 가 얼마나 나오나 0~1.
    2m 는 늘, 3m 는 꽤 익숙해진 뒤에 섞여 나오기 시작한다"""
    lo, hi = FIRST_BOSS_UNLOCK.get(k, (0.0, 0.0))
    if hi <= lo:
        return 1.0 if level >= lo else 0.0
    return max(0.0, min(1.0, (level - lo) / (hi - lo)))


def first_level():
    """첫 보스 전 익숙해진 정도: 쓰러뜨린 거인 수로 잰다 (FIRST_BOSS_RAMP 마리면 1)"""
    return kills / FIRST_BOSS_RAMP


def budget_pick(kind, level):
    """첫 보스 전: 남은 수 안에서 (종류, 크기)를 고르고 하나 뺀다. 다 나왔으면 None.
    익숙해진 정도(level)가 낮을수록 작은 거인 위주로, 높아질수록 큰 거인도 섞인다.
    그 종류가 낼 수 있는 크기가 남아 있지 않으면 보통 거인으로 바꾼다"""
    from giant import KINDS
    for kd in (kind, 'normal'):
        sizes = [s for s in KINDS[kd]['size'] if budget.get(s, 0) > 0]
        if not sizes:
            continue
        weights = [budget[s] * size_unlock(s, level) for s in sizes]
        if sum(weights) <= 0:
            if any(budget.get(s, 0) > 0 and size_unlock(s, level) > 0 for s in budget):
                continue            # 이 종류로는 아직 낼 크기가 없다 → 보통 거인으로
            weights = [budget[s] for s in sizes]   # 작은 거인을 다 냈으면 큰 것만 남는다
        k = random.choices(sizes, weights)[0]
        budget[k] -= 1
        return kd, k
    return None


def fort_spawn(limit=None):
    kinds = [(k, w) for k, w, t in FORT_KINDS if play_time >= t]
    kind = random.choices([k for k, _ in kinds], [w for _, w in kinds])[0]
    x = spawn_x()
    if not ambient_spawn_allowed(x):
        return
    # 크기는 요새가 아니라 주인공이 이야기를 얼마나 나아갔는지(들어가 본 가장 먼 구간)를 따른다
    z = progress()
    if kind == 'erratic' and farthest_x < ERRATIC_FROM * ZONE_W:
        kind = 'normal'                 # 기행종은 들판 중반부터
    n = 3 if kind == 'swarm' else 1
    if limit is not None:
        n = min(n, limit)
    lane = None                         # 여러 층에서 나온다 (무리는 같은 층에 함께)
    for i in range(n):
        if first_boss_down:
            g = spawn(kind, x + i * 50, lane=lane, zone=z)
        else:
            pick = budget_pick(kind, first_level())
            if pick is None:
                return                  # 첫 보스 전 몫을 다 냈다
            g = spawn(pick[0], x + i * 50, k=pick[1], lane=lane, zone=z)
        lane = g.lane


def update_spawns(dt):
    alive = sum(1 for g in giants() if g.alive() and not g.boss and not g.waiting)
    near_fort = player.x > FORTRESS_X - 1600
    # 거인은 주인공이 있는 구간의 다음 구간 시작점(화면 밖)에서 나와 걸어온다. 시간이 지날수록 자주
    spawn_t['fort'] -= dt
    if spawn_t['fort'] <= 0 and not getattr(stage, 'spawn_paused', False):
        # 구간마다 거인 수가 다르다. 뒤로 물러나도 가 본 가장 먼 구간을 따른다
        # (숲에 들어가면 첫 구간의 거인 수 제한이 풀리므로, 들판으로 돌아가면 제한 없이 쏟아지던 것을 막는다)
        zone = ZONES[max(zone_of(player.x), progress())]
        m = spawn_mult() * zone.get('crowd', 1.0)
        spawn_t['fort'] = max(2.4, 5.5 - play_time * 0.015) * (0.6 if near_fort else 1.0) / m
        cap = zone.get('ambient_cap')
        room = cap - alive if cap is not None else None
        if alive < MAX_ALIVE * m and (room is None or room > 0):
            fort_spawn(room)

    global farthest_x
    farthest_x = max(farthest_x, player.x)
    # 구간에 처음 들어가면 이름을 띄우고 보스를 내보낸다
    z = zone_of(player.x)
    if z not in visited:
        visited.add(z)
        hud.show_banner(ZONES[z]['name'])
    global first_boss_down
    if z >= 1 and not ZONES[0].get('boss'):
        first_boss_down = True          # 첫 구간에 보스가 없으면 다음 구간에 들어서는 순간부터 거인이 원래대로 나온다
    # 구간 보스: 들어가자마자 요새에서 나오거나, boss_at 만큼 들어가면 화면 오른쪽 바깥에서 나온다
    info = ZONES[z]
    boss = info.get('boss')
    mid = info.get('mid')                # 중견 거인: 구간을 mid_at 만큼 들어가면 화면 오른쪽 바깥에서 한 번 나온다
    if mid and mid not in bosses_spawned and player.x >= (z + info['mid_at']) * ZONE_W:
        bosses_spawned.add(mid)
        g = spawn(mid, min(camera.x + camera.view_w() + 260, FORTRESS_X), lane=0, zone=z)
        g.waiting = False
        if mid == 'grin':
            sound.sfx('titan_grin_entrance')
    if boss and boss not in bosses_spawned:
        at = info.get('boss_at')
        if at is None:
            bosses_spawned.add(boss)
            spawn_boss(boss)
        elif player.x >= (z + at) * ZONE_W:
            bosses_spawned.add(boss)
            spawn_boss(boss, min(camera.x + camera.view_w() + 260, FORTRESS_X))   # 화면 오른쪽 바로 바깥


# ------------------------------------------------ 모드
def init():
    global player, wall, fortress, background, hud, cannons
    global kills, upgrades_taken, next_upgrade, upgrade_gap, pending_upgrades, play_time, end_t, hitstop, flash_t
    global win_mouse, battle_bgm
    win_mouse = None
    from player import Player
    ripple.clear()
    from wall import Wall
    from fortress import Fortress
    from ui import Hud
    game_world.clear()
    upgrade.reset()
    cannons = 0
    cart_list.clear()
    kills, upgrades_taken = 0, 0
    next_upgrade, upgrade_gap, pending_upgrades = 3, 4, 0
    play_time = 0.0
    battle_bgm = None
    end_t = None
    hitstop = flash_t = 0.0
    visited.clear()
    bosses_spawned.clear()
    global farthest_x
    farthest_x = 0.0
    spawn_t.clear()
    spawn_t['fort'] = 4.0       # 시작 장면이 끝난 뒤 이만큼 지나야 첫 거인이 나온다
    global intro_t, first_boss_down
    intro_t = 0.0
    first_boss_down = False
    budget.clear()
    budget.update(FIRST_BOSS_BUDGET)

    background = Background()
    hud = Hud()
    wall = Wall()
    fortress = Fortress()
    player = Player()
    player.x = INTRO_START_X            # 성벽 속에서 기다리다 문이 열리면 달려 나온다
    player.hidden = False
    player.auto_x = INTRO_START_X       # 문이 열릴 때까지 성벽 속에서 기다린다
    game_world.add_object(wall, LAYER_BUILDING)
    game_world.add_object(fortress, LAYER_BUILDING)
    game_world.add_object(player, LAYER_PLAYER)
    camera.x = INTRO_CAM_FROM
    camera.right_edge = MAP_W
    camera.set_view(1.0, now=True)      # 앞 모드(거인 격투)의 넓은 배율을 이어받지 않는다
    camera.shots.clear()
    camera.y = camera.follow_y = 0.0
    camera.cinema, camera.bar_h = False, camera.BAR_H   # 영화 띠는 판이 켠다 (결말)
    map_data.restore_upper()
    map_data.clear_stairs()
    map_data.build()
    if not getattr(stage, 'solo_boss', False):
        getattr(stage, 'spawn_preset_giants', spawn_preset_giants)()
    global next_mode
    next_mode = None
    stage.init()


def spawn_preset_giants():
    # 처음부터 길 곳곳에 그 구간의 거인이 서 있다 (이후로는 화면 오른쪽 바깥에서 나온다).
    # 주인공이나 화면이 가까워질 때까지 기다리므로, 시작하면 첫 구간의 작은 거인부터 만난다
    # 첫 보스가 나오는 자리 앞쪽 거인은 첫 보스 전 몫(FIRST_BOSS_BUDGET)에서 꺼내 쓴다
    boss_x = ZONES[0].get('boss_at', 1.0) * ZONE_W
    for x, k in ((3000, 2), (3600, 2), (4300, 2), (5000, 2)):
        budget[k] -= 1
        spawn('normal' if x < 3800 else ZONES[0]['kind'], x, k=k).waiting = True
    # 그 뒤로는 PRESET_GAP 마다 하나씩, 요새 앞까지. 뒤로 갈수록 조금 더 빽빽하다
    x = 5400.0
    wake_i = 0
    while x < FORTRESS_X - 1500:
        zone = ZONES[zone_of(x)]
        density = zone.get('preset_crowd', zone.get('crowd', 1.0))
        x += PRESET_GAP * random.uniform(0.75, 1.25) * (1 - 0.35 * x / MAP_W) / density
        if x >= FORTRESS_X - 1500:
            break                           # 간격이 넓은 구간에서 요새 앞을 넘어가지 않게
        if not ambient_spawn_allowed(x):
            continue
        zone = ZONES[zone_of(x)]
        kind = zone['kind']
        if x >= ERRATIC_FROM * ZONE_W and random.random() < ERRATIC_RATE:
            kind = 'erratic'                # 기행종: 들판 중반부터 가끔
        if x < boss_x:
            pick = budget_pick(kind, (x - 5400.0) / (boss_x - 5400.0))   # 길에 서 있는 거인: 멀리 있을수록 크다
            if pick is None:
                continue
            g = spawn(pick[0], x, k=pick[1])
        else:
            g = spawn(kind, x)
        g.waiting = True
        wake_distances = zone.get('preset_wake')
        if wake_distances:
            g.wake_dist = wake_distances[wake_i % len(wake_distances)]
            wake_i += 1
def finish():
    if player.riding:
        stage.stop_ending_audio()
    for g in giants():
        g.stop_swing_sound()
    game_world.clear()


def pause():
    pass


def resume():
    pass


def in_intro():
    return intro_t < INTRO_END


def skip_intro():
    global intro_t
    intro_t = INTRO_END


def handle_events():
    for event in game_framework.get_events():
        if event.type == SDL_QUIT:
            game_framework.quit()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            pause_mode.open_menu(render_scene)
            return
        elif event.type == SDL_MOUSEWHEEL:
            if hasattr(stage, 'on_wheel'):
                stage.on_wheel(event.y)               # 초대형 거인전: 휠로 카메라를 당기고 뺀다
        elif event.type == SDL_KEYDOWN and event.key == SDLK_RETURN and spear_guide.waiting_enter():
            spear_guide.press_enter()                 # 뇌창 사용법: Enter 로 다음 장면
        elif event.type == SDL_MOUSEMOTION:
            set_mouse(event)
        elif in_intro():
            if event.type == SDL_MOUSEBUTTONDOWN or (event.type == SDL_KEYDOWN and event.key in (SDLK_SPACE, SDLK_RETURN)):
                if event.type == SDL_MOUSEBUTTONDOWN:
                    set_mouse(event)
                skip_intro()
        elif player.riding:
            if event.type == SDL_KEYDOWN and event.key == SDLK_RETURN:
                stage.request_ending_return()
        elif event.type == SDL_KEYDOWN:
            if CAMERA_TEST and camera_test_key(event.key):
                pass
            elif player.dead or camera.shots:
                pass                                   # 쓰러진 뒤나 카메라 연출 중에는 조작하지 않는다
            elif player.held:
                if event.key == SDLK_SPACE:            # 거인 손에 붙잡힘: 스페이스바 연타로 빠져나온다
                    player.press_escape()
            elif event.key == SDLK_q:
                player.slash()
            elif event.key == SDLK_w:
                player.tornado()
            elif event.key == SDLK_e:
                if hasattr(stage, 'toggle_spear'):
                    stage.toggle_spear()
                else:
                    player.try_titan()
        elif event.type == SDL_MOUSEBUTTONDOWN:
            handle_player_mouse(event)


def movement_direction():
    """눌린 A/D 키를 읽는다. 둘 다 누르거나 창에 초점이 없으면 중립이다."""
    if not SDL_GetKeyboardFocus():
        return 0
    keys = SDL_GetKeyboardState(None)
    return int(keys[SDL_SCANCODE_D]) - int(keys[SDL_SCANCODE_A])


def wall_view_held():
    return bool(SDL_GetKeyboardFocus() and SDL_GetKeyboardState(None)[SDL_SCANCODE_TAB])


def handle_player_mouse(event):
    set_mouse(event)
    if event.type != SDL_MOUSEBUTTONDOWN or player.dead or player.held or player.riding or camera.shots:
        return
    if event.button == SDL_BUTTON_LEFT and end_t is None:
        player.fire_wire(*player.mouse)
    elif event.button == SDL_BUTTON_RIGHT:
        if player.spear_equipped:
            if end_t is None:
                stage.fire_spear(*stage.aim_point(player))
        else:
            player.slash()


next_mode = None   # 판이 끝나면 넘어갈 모드
win_mouse = None   # 마우스의 창 픽셀 자리 (왼쪽 아래 0). 카메라 배율이 바뀌어도 매 프레임 논리 화면 좌표로 다시 바꾼다


def set_mouse(event):
    global win_mouse
    win_mouse = (event.x, SCREEN_H - 1 - event.y)
    player.mouse = camera.from_window(*win_mouse)


def camera_test_key(key):
    """카메라 시험용 키 (config.CAMERA_TEST). - 뒤로 빼기, = 당기기, 0 되돌리기, C 짐승 거인 등장 같은 연출"""
    if key == SDLK_MINUS:
        camera.set_view(camera.target_zoom - 0.1)
    elif key == SDLK_EQUALS:
        camera.set_view(camera.target_zoom + 0.1)
    elif key == SDLK_0:
        camera.set_view(1.0)
    elif key == SDLK_c:
        cx = camera.center_x()
        camera.play([dict(x=cx, zoom=0.45, move=1.0, hold=0.3),          # 뒤로 빠진다
                     dict(x=cx + 2600, zoom=0.45, move=2.0, hold=1.5),   # 오른쪽으로 훑고 멈춘다
                     dict(x=None, zoom=camera.target_zoom, move=1.5)])   # 주인공에게 돌아온다
    else:
        return False
    hud.show_message(f'카메라 배율 {camera.target_zoom:.1f}', 1.0)
    return True


def update_intro(dt):
    """시작 장면: 카메라가 성벽에서 오른쪽으로 → 성문이 열리고 → 주인공이 걸어 나온다"""
    global intro_t
    intro_t += dt
    if intro_t < INTRO_PAN:
        k = intro_t / INTRO_PAN
        k = k * k * (3 - 2 * k)
        camera.x = INTRO_CAM_FROM + (camera.MIN_X - INTRO_CAM_FROM) * k
    else:
        update_play_camera(dt)                          # 성문을 나서는 일행을 보여 준 뒤 주인공을 따라간다
    g0, g1 = INTRO_GATE
    was = wall.gate_open
    wall.gate_open = max(0.0, min(1.0, (intro_t - g0) / (g1 - g0)))
    if was <= 0 < wall.gate_open:
        camera.shake(g1 - g0, 2.5)                     # 쇠창살이 올라가는 동안 땅이 웅웅 울린다
        sound.sfx('gate_open')
    if intro_t >= INTRO_WALK:
        player.auto_x = INTRO_WALK_TO
    background.update(dt)
    game_world.update(dt)
    if intro_t >= INTRO_END:                            # 끝 (또는 건너뜀): 문은 활짝, 주인공은 밖으로, 조작 시작
        wall.gate_open = 1.0
        player.hidden, player.auto_x = False, None
        player.x = max(player.x, INTRO_SKIP_X)
        if win_mouse is None:                         # 아직 커서 위치를 받지 못했으면 앞쪽을 조준한다
            player.mouse = camera.to_screen(player.x + 60, LANE_Y[2])


def update_play_camera(dt):
    focus = stage.camera_focus(player) if hasattr(stage, 'camera_focus') else player.x
    max_zoom = WALL_VIEW_ZOOM if cannons and focus <= WALL_X + WALL_CANNON_VIEW_REACH else None
    camera.update(focus, dt, max_zoom=max_zoom)


def update_battle_bgm():
    """살아 있는 보스에 따라 탐색곡, 전투곡, 초대형 전투곡을 고른다."""
    global battle_bgm
    if end_t is not None or player.dead or player.riding:
        return
    mid_range = MID_BOSS_BGM_RANGE + (MID_BOSS_BGM_EXIT_MARGIN if battle_bgm == 'boss' else 0.0)
    theme = 'title'
    for giant in giants():
        if not giant.alive():
            continue
        if giant.kind == 'colossal':
            theme = 'colossal'
            break
        if giant.boss or (giant.mid and abs(giant.x - player.x) <= mid_range):
            theme = 'boss'
    if theme != battle_bgm:
        battle_bgm = theme
        sound.play_bgm(theme, fade_ms=900 if theme == 'title' else 550)


def update():
    global play_time, end_t, pending_upgrades, hitstop, flash_t
    dt = game_framework.frame_time
    ripple.update(dt)
    titan_mod.update_overlay(dt)
    if in_intro():
        update_intro(dt)
        if hasattr(stage, 'intro_update'):
            stage.intro_update(dt)               # 결말: 성문 장면부터 자막
        return
    if player.auto_x is not None:                       # 건너뛴 직후 한 번 정리
        update_intro(0.0)
    flash_t = max(0.0, flash_t - dt)
    if hitstop > 0:
        # 멈칫하는 동안 세상은 멈추고 화면만 흔들린다
        hitstop -= dt
        update_play_camera(dt)
        return
    if demo.ON:
        demo.play(__import__('play_mode'))     # 자동 시연: 컴퓨터가 대신 달린다
    else:
        player.move_dir = movement_direction()
    if end_t is None:
        play_time += dt
        update_spawns(dt)
    game_world.update(dt)
    stage.update(dt)
    update_battle_bgm()
    background.update(dt)
    hud.update(dt)
    camera.follow_y = max(0.0, player.y - camera.view_h() * 0.45) if map_data.tall() else 0.0
    fixed_y = stage.fixed_view_y() if hasattr(stage, 'fixed_view_y') else None
    if fixed_y is not None:
        camera.follow_y = fixed_y                         # 판이 화면 높이를 고정한다 (초대형 판)
    if camera.cinema:
        camera.follow_y = -camera.bar_h                   # 영화 띠: 땅을 아래 띠 위로 올린다
    update_play_camera(dt)
    if end_t is None:
        if fortress.hp <= 0 and not getattr(fortress, 'hidden', False):
            end_t = 2.5
            result_mode.set_result(True, kills, upgrades_taken, play_time)
        elif wall.hp <= 0:
            end_t = 2.0
            camera.shake(1.0)
            sound.stop_bgm(1200)
            result_mode.set_result(False, kills, upgrades_taken, play_time)
        elif (pending_upgrades > 0 and not camera.shots and not demo.ON and not player.riding
              and not getattr(stage, 'female_defeated', False)):
            pending_upgrades -= 1
            game_framework.push_mode(upgrade_mode)
    else:
        end_t -= dt
        if end_t <= 0:
            game_framework.change_mode(next_mode or result_mode)


def draw_world():
    background.draw_back()
    # 거인 몸은 길 뒤에, 약점 표시는 길 앞에 그린다
    for g in giants():
        g.draw_body()
    if player.titan:                   # 거인이 된 주인공도 거인처럼 길 뒤에 그린다
        player.titan.draw()
    background.draw_terrain()
    game_world.render()
    if not in_intro():
        stage.draw_world()            # 신호탄 등 구간별 연출
    if in_intro() or (player.riding and camera.x < WALL_X):
        wall.draw()                     # 시작 장면: 성벽·성문을 주인공 위에 덮어, 벽 앞면 밖으로 나온 만큼만 보이게
    background.draw_front()


def render_scene():
    # 화면을 그릴 카메라 위치와 배율로 클릭과 같은 와이어 판정을 한다.
    if win_mouse is not None:
        player.mouse = camera.from_window(*win_mouse)
    if in_intro() or end_t is not None:
        player.preview = None
    else:
        player.update_wire_preview()
    wave = ripple.active()             # 충격파가 퍼지는 중: 월드 그림을 받아 두었다가 일렁이게 그린다 (HUD 는 그대로)
    if wave:
        ripple.begin()
    draw_world()
    if wave:
        ripple.end()
    camera.screen_scale()              # 여기부터는 화면 정보: 배율을 되돌린다
    titan_mod.draw_overlay()           # 거인화 때 화면을 덮는 금빛
    camera.draw_bars()                 # 연출 중 위아래 검은 띠
    if flash_t > 0:
        render.rect(0, 0, SCREEN_W, SCREEN_H, (255, 245, 235), 75 * flash_t / 0.12)
    if not in_intro():
        if not player.riding:         # 결말(말 타고 저절로 간다)에는 생명·키 칸을 숨긴다
            counts = None if wall.away else wall.threat_counts(giants(), player.x)
            hud.draw(counts)
            if counts is not None and wall_view_held():
                wall_view.draw(draw_world, counts[1])
        if hasattr(stage, 'draw_hud'):
            stage.draw_hud()
    elif hasattr(stage, 'intro_update'):
        stage.draw_hud()              # 결말: 성문 장면부터 자막
    elif intro_t > 1.0:
        a = min(1.0, (intro_t - 1.0) / 0.5)
        render.text('클릭하면 건너뛰기', SCREEN_W - 24, 28, 14, (220, 220, 220), 'right', alpha=0.7 * a, shadow=False)
    dark = death_dark()
    if dark > 0:
        render.rect(0, 0, SCREEN_W, SCREEN_H, (0, 0, 0), 255 * dark)


def draw():
    clear_canvas()
    render_scene()
