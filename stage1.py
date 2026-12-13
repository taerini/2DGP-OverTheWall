"""1판: 벽 외 조사 (docs/게임 구상.md 8장).

벽 밖 들판(와이어 익히기) → 거대수의 숲(여성형 거인과 전투).
- 거인화는 막혀 있다: E 를 누르면 "참아라. 우리를 믿어라."
- 처음 몇 가지 조작은 화면 아래 안내로 알려 준다.
- 신호탄: 첫 들판의 먼 배경에서 연기가 오른다. 초록 = 0~1마리, 빨강 = 3마리 이상, 검정 = 기행종.
  금발 거인이 나오기 조금 전에도 검은 신호탄을 한 번 쏜다.
- 숲 안에서 여성형을 쓰러뜨린 뒤 오른쪽으로 달려 시간시나 구까지 이어진다.
- 여성형이 포효하면 에렌 뒤쪽에서 소수의 거인이 차례로 달려온다.
play_mode 가 init / update / draw_world 를 부른다.
"""
import camera
import map_data
import play_mode
import render
import sound
from config import *

allow_levi = False       # 1판 소환 카드에는 미카사만 나온다
HINTS = [                # (조건 이름, 안내) 차례로 하나씩 보여 준다
    ('start', 'A/D로 이동 · 좌클릭하면 와이어 이동'),
    ('wired', '우클릭 또는 Q로 베기 · 목덜미 높이에서 베면 큰 피해'),
]

female = None
female_defeated = False
after_female_requested = False
mikasa_unlocked = False
spawn_paused = False
roar_next = None
roar_timer = 0.0
forecast_t = 0.0
last_forecast = None
grin_flared = False
hint_i = 0
hint_flags = set()
started = False


def prepare_after_female(at='female'):
    """테스트 시작점을 한 번만 예약한다. at='beast'면 시간시나 입구(짐승 거인전 시작)에서"""
    import boss_stage
    global after_female_requested
    boss_stage.reset()
    after_female_requested = at
    return play_mode


def init():
    global female, mikasa_unlocked, spawn_paused, roar_next, roar_timer, hint_i, started
    global forecast_t, last_forecast, grin_flared
    global female_defeated, after_female_requested
    female = None
    grin_flared = False
    female_defeated = False
    mikasa_unlocked = False
    spawn_paused = False
    roar_next, roar_timer = None, 0.0
    forecast_t, last_forecast = 0.0, None
    hint_i, started = 0, False
    hint_flags.clear()
    play_mode.player.titan_locked = True        # 1판은 거인화를 쓰지 않는다 (리바이 반의 명령)
    play_mode.fortress.hidden = True            # 벽 외 조사: 적 요새는 없다
    play_mode.wall.away = False                 # 지나친 거인이 돌아가 성벽을 공격한다
    camera.set_view(FIELD_CAMERA_ZOOM, now=True)
    if after_female_requested:
        started = mikasa_unlocked = spawn_paused = female_defeated = True
        open_city(SHIGANSHINA_START)
        hint_i = len(HINTS)
        p = play_mode.player
        beast = after_female_requested == 'beast'
        p.x = SHIGANSHINA_START - BEAST_TEST_LEAD if beast else FOREST_FEMALE_X + FOREST_FEMALE_LEAD
        p.auto_x = None
        p.has_tornado = True
        play_mode.farthest_x = p.x
        play_mode.visited.add(zone_of(p.x))
        play_mode.skip_intro()
        play_mode.wall.gate_open = 1.0
        camera.reset(p.x)
        p.mouse = camera.to_screen(p.x + 60, LANE_Y[2])
        if beast:
            play_mode.hud.show_banner('테스트 · 짐승 거인전', '오른쪽으로 이동해 시간시나 구로')
        else:
            play_mode.hud.show_banner('테스트 · 여성형 거인 격파 직후', '오른쪽으로 이동해 시간시나 구로')
        after_female_requested = False
        sound.play_bgm('title')


# ------------------------------------------------ 갱신
def update(dt):
    global started, mikasa_unlocked, female_defeated
    p = play_mode.player
    if not started:                             # 성문을 나와 조작이 시작될 때
        started = True
        hint_flags.add('start')
        play_mode.hud.show_banner('벽 외 조사', '850년 · 벽 밖 들판')
    update_hints(p)
    if p.dead or play_mode.end_t is not None:
        return
    update_flares(dt, p.x)
    if not mikasa_unlocked and p.x >= MIKASA_CARD_X:
        mikasa_unlocked = True
        if not play_mode.demo.ON:
            play_mode.pending_upgrades = max(1, play_mode.pending_upgrades)
    if female is not None and not female.alive() and not female_defeated:
        female_defeated = True
        last_forest_x = max(p.x, female.x, play_mode.farthest_x, camera.center_x())
        open_city(max(SHIGANSHINA_START, last_forest_x + FOREST_EXIT_CLEARANCE))
        play_mode.hud.show_banner('여성형 거인 격파', '오른쪽으로 계속 이동해 시간시나 구에 들어가자')
    if female_defeated:
        if p.x >= ZONE_STARTS[2]:
            import boss_stage
            boss_stage.enter_shiganshina()
    elif female is None:
        if p.x >= FOREST_FEMALE_X:
            spawn_female(p)
    else:
        if max(p.x, female.x) + FOREST_EXTEND_MARGIN >= map_data.world_right():
            right = map_data.world_right() + FOREST_EXTEND_CHUNK
            map_data.extend_forest(right)
            extend_playable(right)
        update_roar_reinforcements(dt, p)


def extend_playable(right):
    p = play_mode.player
    left, current_right = p.move_bounds
    p.move_bounds = (left, max(current_right, right - (MAP_W - FORTRESS_X) - 8))
    camera.right_edge = max(camera.right_edge, right)


def open_city(start):
    """도시 입구와 짐승 거인전의 길이를 함께 옮긴다."""
    ZONE_STARTS[2] = start
    right = max(map_data.world_right(), MAP_W + start - SHIGANSHINA_START)
    if right > map_data.world_right():
        map_data.extend_city(start, right)
    extend_playable(right)
    end = start + BEAST_SHOW_X + BEAST_AFTER_SHOW - BEAST_CLEAR
    map_data.space_beast_anchors(start, end, rebuild_ground=True)


def ambient_spawn_allowed(x):
    before, after = FOREST_FEMALE_CLEAR
    return x < SHIGANSHINA_START and not FOREST_FEMALE_X - before <= x <= FOREST_FEMALE_X + after


def on_giant_roar(giant):
    """뒤에 남은 거인을 부르고 오른쪽의 새 증원을 예약한다."""
    global roar_next, roar_timer
    if giant is not female:
        return False
    if roar_next is None:
        roar_next, roar_timer = 0, 0.0
        p = play_mode.player
        for other in play_mode.giants():
            if other is giant or other.boss or not other.alive() or other.x >= p.x:
                continue
            if other.state != 'hold':
                other.state = 'walk'
                other.guard_t = 0.0
            other.rally_to(max(other.x, p.x - 120), until_arrival=True)
    return True


def update_roar_reinforcements(dt, p):
    global roar_next, roar_timer
    if roar_next is None or roar_next >= len(FOREST_ROAR_REINFORCEMENTS):
        return
    roar_timer -= dt
    if roar_timer > 0:
        return
    x = max(camera.x + camera.view_w(), p.x) + FOREST_ROAR_SPAWN_PAD
    if x >= map_data.world_right():
        return
    kind, preferred_lane = FOREST_ROAR_REINFORCEMENTS[roar_next]
    x, lane = map_data.approach_spawn(x, preferred_lane)
    distance = 80 if lane == TOP_FLOOR - 1 else 120 + roar_next * 40
    g = play_mode.spawn(kind, x, lane=lane)
    g.dir = -1
    g.rally_to(p.x + min(distance, x - p.x - 64))
    roar_next += 1
    roar_timer = FOREST_ROAR_SPAWN_GAP


def update_hints(p):
    global hint_i
    if p.hook:
        hint_flags.add('wired')
    if play_mode.kills > 0:
        hint_flags.add('killed')
    if hint_i < len(HINTS) and HINTS[hint_i][0] in hint_flags and play_mode.hud.msg_t <= 0:
        play_mode.hud.show_message(HINTS[hint_i][1], 4.5)
        hint_i += 1


def flare_color(kinds):
    if 'erratic' in kinds:
        return 'black'
    if len(kinds) <= 1:
        return 'green'
    if len(kinds) >= 3:
        return 'red'


def update_flares(dt, player_x):
    """첫 들판에서 화면 오른쪽의 거인 배치를 알린다."""
    global forecast_t, last_forecast, grin_flared
    if not WALL_X < player_x < ZONE_W:
        play_mode.background.flares.clear()
        forecast_t, last_forecast = 0.0, None
        return
    if female is not None or female_defeated:
        return
    if grin_flare_due(player_x):                # 금발 거인이 나오기 전에 검은 신호탄으로 알린다
        if play_mode.background.launch_flare('black'):
            grin_flared = True
            forecast_t, last_forecast = GRIN_FLARE_QUIET, ('black', camera.x)
        return
    forecast_t -= dt
    if forecast_t > 0:
        return
    forecast_t = FLARE_FORECAST_GAP
    width = camera.view_w()
    edge = camera.x + width
    kinds = [g.kind for g in play_mode.giants()
             if g.alive() and not g.boss and edge <= g.x < edge + width]
    color = flare_color(kinds)
    new_view = last_forecast is None or camera.x >= last_forecast[1] + width * 0.8
    if color and (new_view or color != last_forecast[0]):
        if play_mode.background.launch_flare(color):
            last_forecast = (color, camera.x)


def grin_flare_due(player_x):
    mid_at = ZONES[0].get('mid_at')
    if grin_flared or ZONES[0].get('mid') != 'grin' or 'grin' in play_mode.bosses_spawned:
        return False
    return player_x >= mid_at * ZONE_W - GRIN_FLARE_LEAD


def spawn_female(p):
    """화면 오른쪽 밖에서 출발해 주인공 앞까지 달려온다."""
    global female, spawn_paused
    stop_x = p.x + FOREST_FEMALE_LEAD
    reveal_zoom = max(camera.ZOOM_MIN, camera.target_zoom * BOSS_ENTRANCE_ZOOM_SCALE)
    reveal_y = camera.letterbox_floor_y(LANE_Y[0], reveal_zoom)
    follow_right = p.x + SCREEN_W / reveal_zoom * (1 - camera.follow_at)
    right_edge = max(camera.x + camera.view_w(), follow_right)
    female = play_mode.spawn('smart', right_edge, lane=0)
    half_width = female.sh.cell * female.scale / 2
    female.x = right_edge + half_width + FOREST_FEMALE_ENTRY_PAD
    female.entrance_x = stop_x
    female.dir = -1
    spawn_paused = True
    play_mode.hud.show_banner('여성형 거인', '거대수의 숲에서 여성형을 쓰러뜨려라')
    sound.sfx('giant_attack')
    pan = 0.65
    run_time = (female.x - stop_x) / FOREST_FEMALE_ENTRY_SPEED
    camera.play([dict(x=None, zoom=reveal_zoom, y=reveal_y, move=pan, hold=max(0.0, run_time + 0.25 - pan))])


# ------------------------------------------------ 그리기
def draw_world():
    pass


def draw_hud():
    """화면 밖 여성형 거인의 방향을 화면 가장자리에 표시한다."""
    if female is None or not female.alive() or camera.in_shot() or play_mode.end_t is not None:
        return

    x, _ = camera.to_window(female.x, female.y)
    half_width = female.size * camera.zoom / 2
    inset, size, color = FOREST_FEMALE_MARKER
    if x + half_width <= 0:
        render.text('◀', inset, SCREEN_H / 2, size, color, 'center')
    elif x - half_width >= SCREEN_W:
        render.text('▶', SCREEN_W - inset, SCREEN_H / 2, size, color, 'center')
