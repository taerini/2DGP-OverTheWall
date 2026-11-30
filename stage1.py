"""1판: 제57회 벽 외 조사 (docs/게임 구상.md 8장).

벽 밖 들판(와이어 익히기) → 거대수의 숲(여성형 거인과 전투).
- 거인화는 막혀 있다: E 를 누르면 "참아라. 우리를 믿어라."
- 처음 몇 가지 조작은 화면 아래 안내로 알려 준다.
- 신호탄: 먼 배경에서 연기가 오른다. 초록 = 0~1마리, 빨강 = 3마리 이상, 검정 = 기행종.
- 숲 안에서 여성형을 쓰러뜨린 뒤 오른쪽으로 달려 시간시나 구까지 이어진다.
- 여성형이 포효하면 에렌 뒤쪽에서 소수의 거인이 차례로 달려온다.
play_mode 가 init / update / draw_world 를 부른다.
"""
import camera
import demo
import map_data
import play_mode
import sound
from config import *

allow_levi = False       # 1판 소환 카드에는 미카사만 나온다
HINTS = [                # (조건 이름, 안내) 차례로 하나씩 보여 준다
    ('start', 'A/D로 이동 · 나무에 좌클릭하면 와이어를 건다'),
    ('wired', '우클릭 또는 Q로 베기 · 목덜미 높이에서 베면 큰 피해'),
    ('killed', '와이어 가스는 길에 놓인 보급통을 주워 채운다'),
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
roar_flare = None
hint_i = 0
hint_flags = set()
started = False


def prepare_after_female():
    """테스트 시작점을 한 번만 예약한다."""
    import boss_stage
    global after_female_requested
    boss_stage.reset()
    after_female_requested = True
    return play_mode


def init():
    global female, mikasa_unlocked, spawn_paused, roar_next, roar_timer, hint_i, started
    global forecast_t, last_forecast, roar_flare
    global female_defeated, after_female_requested
    female = None
    female_defeated = False
    mikasa_unlocked = False
    spawn_paused = False
    roar_next, roar_timer = None, 0.0
    forecast_t, last_forecast, roar_flare = 0.0, None, None
    hint_i, started = 0, False
    hint_flags.clear()
    play_mode.player.titan_locked = True        # 1판은 거인화를 쓰지 않는다 (리바이 반의 명령)
    play_mode.fortress.hidden = True            # 벽 외 조사: 적 요새는 없다
    play_mode.wall.away = False                 # 지나친 거인이 돌아가 성벽을 공격한다
    camera.set_view(FIELD_CAMERA_ZOOM, now=True)
    if after_female_requested:
        after_female_requested = False
        started = mikasa_unlocked = spawn_paused = female_defeated = True
        hint_i = len(HINTS)
        p = play_mode.player
        p.x = FOREST_FEMALE_X + FOREST_FEMALE_LEAD
        p.auto_x = None
        p.has_tornado = True
        play_mode.farthest_x = p.x
        play_mode.visited.add(zone_of(p.x))
        play_mode.skip_intro()
        play_mode.wall.gate_open = 1.0
        camera.reset(p.x)
        p.mouse = camera.to_screen(p.x + 60, LANE_Y[2])
        play_mode.hud.show_banner('테스트 · 여성형 거인 격파 직후', '오른쪽으로 이동해 시간시나 구로')
        sound.play_bgm('title')


# ------------------------------------------------ 갱신
def update(dt):
    global started, mikasa_unlocked, female_defeated
    p = play_mode.player
    if not started:                             # 성문을 나와 조작이 시작될 때
        started = True
        hint_flags.add('start')
        play_mode.hud.show_banner('제57회 벽 외 조사', '850년 · 벽 밖 들판')
    update_hints(p)
    if p.dead or play_mode.end_t is not None:
        return
    update_flares(dt)
    if not mikasa_unlocked and p.x >= MIKASA_CARD_X:
        mikasa_unlocked = True
        if not demo.ON:
            play_mode.pending_upgrades = max(1, play_mode.pending_upgrades)
    if female is not None and not female.alive() and not female_defeated:
        female_defeated = True
        play_mode.hud.show_banner('여성형 거인 격파', '오른쪽으로 계속 이동해 시간시나 구에 들어가자')
    if female_defeated:
        if p.x >= SHIGANSHINA_START:
            import boss_stage
            boss_stage.enter_shiganshina()
    elif female is None:
        if p.x >= FOREST_FEMALE_X:
            spawn_female(p)
    else:
        update_roar_reinforcements(dt, p)


def ambient_spawn_allowed(x):
    before, after = FOREST_FEMALE_CLEAR
    return x < SHIGANSHINA_START and not FOREST_FEMALE_X - before <= x <= FOREST_FEMALE_X + after


def on_giant_roar(giant):
    """뒤에 남은 거인을 부르고 오른쪽의 새 증원을 예약한다."""
    global roar_next, roar_timer, roar_flare
    if giant is not female:
        return False
    if roar_next is None:
        roar_next, roar_timer = 0, 0.0
        p = play_mode.player
        called = []
        for other in play_mode.giants():
            if other is giant or other.boss or not other.alive() or other.x >= p.x:
                continue
            if other.state != 'hold':
                other.state = 'walk'
                other.guard_t = 0.0
            other.rally_to(max(other.x, p.x - 120), until_arrival=True)
            called.append(other.kind)
        roar_flare = flare_color([*called, *(kind for kind, _ in FOREST_ROAR_REINFORCEMENTS)])
        message = '놓친 거인들과 새 거인들이 양쪽에서 달려온다!' if called else '오른쪽에서 새 거인들이 달려온다!'
        play_mode.hud.show_message(message, 2.5)
    return True


def update_roar_reinforcements(dt, p):
    global roar_next, roar_timer
    if roar_next is None or roar_next >= len(FOREST_ROAR_REINFORCEMENTS):
        return
    roar_timer -= dt
    if roar_timer > 0:
        return
    x = max(camera.x + camera.view_w(), p.x) + FOREST_ROAR_SPAWN_PAD
    if x >= MAP_W:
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


def update_flares(dt):
    """화면 오른쪽에 배치된 거인과 예약된 포효 증원으로 신호를 고른다."""
    global forecast_t, last_forecast, roar_flare
    if roar_flare and play_mode.background.launch_flare(roar_flare):
        roar_flare = None
    if female is not None or female_defeated:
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


def spawn_female(p):
    """화면 오른쪽 밖에서 출발해 주인공 앞까지 달려온다."""
    global female, spawn_paused
    stop_x = p.x + FOREST_FEMALE_LEAD
    reveal_zoom = camera.zoom
    follow_right = p.x + camera.view_w() * (1 - camera.follow_at)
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
    camera.play([dict(x=None, zoom=reveal_zoom, move=pan, hold=max(0.0, run_time + 0.25 - pan))])


# ------------------------------------------------ 그리기
def draw_world():
    pass
