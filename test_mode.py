"""테스트 창: 동작을 빠르게 확인하는 작은 무대.
실행: python main.py test

- 길 3층 (층마다 나무 2그루), 주인공 하나, 거인 하나 (처음엔 3m 금발 거인)
- 거인은 무대 안을 걸어 다니며 주인공을 따라오고, TEST_ATTACK_GAP 초마다 한 번 휘두른다. 쓰러지면 잠시 뒤 다시 나온다
- 주인공은 맞아도 체력이 줄지 않고, 회오리 베기(W)도 처음부터 쓸 수 있다
- T: 거인 공격 방식 바꾸기 (TEST_ATTACK_GAP 초마다 / 실제 게임처럼 다가가면 공격)
- G: 거인 바꾸기 (2m 거인 / 3m 금발 거인: 휘두른 손에 맞으면 붙잡힌다, 스페이스바 연타로 탈출)
조작은 본 게임과 같다. A/D 이동, 좌클릭 와이어, 우클릭 또는 Q 베기, W 회오리.
테스트 전용은 R 거인 다시, T 공격 방식, G 거인 바꾸기, ESC 나가기.
"""
from pico2d import *

import camera
import game_framework
import game_world
import map_data
import play_mode
import ally
import render
import sound
import title_mode
from config import *
from giant import Giant

TEST_X0 = 1200               # 무대 왼쪽 끝 (성벽이 보이지 않을 만큼 오른쪽)
TEST_W = 1400                # 무대 폭: 주인공은 이 안에서만 움직인다
TEST_LANE1 = (TEST_X0 + 250, TEST_X0 + 1050)            # 2층 길
TEST_LANE2 = (TEST_X0 + 150, TEST_X0 + 1080)            # 3층 길 (금발 거인이 얼굴 높이에서 잡는 층)
TEST_LANE3 = (TEST_X0 + 300, TEST_X0 + 1000)            # 4층 길
TEST_LANE4 = (TEST_X0 + 200, TEST_X0 + 900)             # 5층 길 (여성형 거인 목덜미 높이)
TEST_TREES = {0: (TEST_X0 + 300, TEST_X0 + 800),       # 층마다 나무 2그루
              1: (TEST_X0 + 400, TEST_X0 + 900),
              2: (TEST_X0 + 250, TEST_X0 + 750),
              3: (TEST_X0 + 350, TEST_X0 + 850),
              4: (TEST_X0 + 250, TEST_X0 + 700)}
TEST_GIANT_X = TEST_X0 + 1150
TEST_GIANT_SIZE = 2
TEST_ATTACK_GAP = 5.0        # 거인이 휘두르는 간격 (초)
TEST_RESPAWN = 2.5           # 거인이 쓰러진 뒤 다시 나오기까지 (초)

giant = None
attack_t = TEST_ATTACK_GAP
real = True                  # True 면 거인이 실제 게임처럼 스스로 공격한다 (T 로 바꾼다)
# G 로 돌려 가며 바꾸는 거인: (종류, 크기 m, 이름)
TEST_KINDS = [('grin', 5, '금발 거인 5m'), ('smart', 6, '여성형 거인 6m'), ('normal', 2, '기본 거인 2m'),
              ('erratic', 3, '기행종 3m')]
pick = 0
respawn_t = 0.0


def build_map():
    """map_data 를 작은 3층 무대로 바꾼다 (나갈 때 map_data.build() 로 되돌린다)"""
    map_data.lanes[:] = [[(0, MAP_W)], [TEST_LANE1], [TEST_LANE2], [TEST_LANE3], [TEST_LANE4]] + [[] for _ in range(FLOORS - 5)]
    map_data.anchors[:] = [[(x, LANE_Y[i], 0) for x in TEST_TREES.get(i, ())] for i in range(FLOORS)]


def spawn_giant():
    global giant, attack_t
    kind, k, _ = TEST_KINDS[pick]
    giant = Giant(kind, TEST_GIANT_X, 0, k)
    if not real:
        giant.start_swat = lambda warn: None  # 목 뒤 반격은 끈다: 휘두르기는 정해진 간격에만
    game_world.add_object(giant, LAYER_GIANT)
    attack_t = TEST_ATTACK_GAP


def init():
    global respawn_t
    play_mode.init()                          # 본 게임 무대를 그대로 만든 뒤
    for g in list(play_mode.giants()):        # 미리 서 있는 거인은 치운다
        game_world.remove_object(g)
    play_mode.skip_intro()
    play_mode.wall.gate_open = 1.0
    build_map()
    p = play_mode.player
    p.x, p.y, p.lane = TEST_X0 + 150.0, float(LANE_Y[0]), 0
    p.hidden, p.auto_x = False, None
    p.has_tornado = True
    p.has_titan = True                        # 거인화(E)도 처음부터 쓸 수 있다
    p.mouse = camera.to_screen(p.x + 60, LANE_Y[1])
    camera.reset(p.x)
    respawn_t = 0.0
    spawn_giant()


def toggle_mate(cls):
    """동료를 무대에 넣거나 뺀다 (주인공처럼 달리고 와이어를 걸고 베는 AI 동료)"""
    for a in game_world.objects(LAYER_ALLY):
        if type(a) is cls:
            game_world.remove_object(a)
            return
    game_world.add_object(cls(len(game_world.objects(LAYER_ALLY))), LAYER_ALLY)


def finish():
    game_world.clear()
    map_data.build()                          # 본 게임 맵으로 되돌린다


def pause():
    pass


def resume():
    pass


def handle_events():
    """본 게임과 같은 조작 + R 로 거인 다시 내기"""
    p = play_mode.player
    for event in get_events():
        if event.type == SDL_QUIT:
            game_framework.quit()
        elif event.type == SDL_KEYDOWN:
            if event.key == SDLK_ESCAPE:
                game_framework.change_mode(title_mode)
            elif event.key == SDLK_r:
                if giant is not None and giant in play_mode.giants():
                    game_world.remove_object(giant)
                spawn_giant()
            elif p.held:
                if event.key == SDLK_SPACE:
                    p.press_escape()
            elif event.key == SDLK_g:
                global pick
                pick = (pick + 1) % len(TEST_KINDS)
                if giant is not None and giant in play_mode.giants():
                    game_world.remove_object(giant)
                spawn_giant()
            elif event.key in (SDLK_1, SDLK_2):        # 1 리바이, 2 미카사: 넣었다 뺐다
                toggle_mate(ally.Levi if event.key == SDLK_1 else ally.Mikasa)
            elif event.key == SDLK_t:
                global real
                real = not real
                if giant is not None and giant in play_mode.giants():
                    game_world.remove_object(giant)
                spawn_giant()
            elif event.key == SDLK_q:
                p.slash()
            elif event.key == SDLK_w:
                p.tornado()
            elif event.key == SDLK_e:
                p.try_titan()
        elif event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            play_mode.handle_player_mouse(event)


def update_giant(dt):
    global attack_t, respawn_t, giant
    if giant is None or giant.state == 'dead':
        respawn_t += dt
        if respawn_t >= TEST_RESPAWN:
            respawn_t = 0.0
            if giant is not None and giant in play_mode.giants():
                game_world.remove_object(giant)
            spawn_giant()
        return
    p = play_mode.player
    giant.waiting = False
    if real:
        return                                # 실제 게임처럼: 다가가면 알아서 공격한다
    giant.grab_cd = giant.swat_cd = 99.0      # 스스로는 공격하지 않는다
    if giant.state == 'hold':
        return                                # 붙잡고 있는 동안은 그대로
    if giant.state == 'walk':
        giant.dir = 1 if p.x > giant.x else -1
    attack_t -= dt
    if attack_t <= 0:
        attack_t = TEST_ATTACK_GAP
        if giant.state == 'walk' and giant.kneel_t <= 0:
            giant.start_grab()


def keep_in_stage(g):
    """거인은 무대 안에서만 걷는다: 끝에 닿으면 돌아선다"""
    lo, hi = TEST_X0 + 120, TEST_X0 + TEST_W - 60
    if g.x < lo:
        g.x, g.dir = lo, 1
    elif g.x > hi:
        g.x, g.dir = hi, -1


def update():
    dt = game_framework.frame_time
    play_mode.ripple.update(dt)
    play_mode.titan_mod.update_overlay(dt)
    p = play_mode.player
    p.move_dir = play_mode.movement_direction()
    if not p.held and p.hit_t <= 0:
        p.hp = p.max_hp                       # 테스트: 맞아도 쓰러지지 않는다 (붙잡기 피해는 잠깐 보인다)
    play_mode.flash_t = max(0.0, play_mode.flash_t - dt)
    if play_mode.hitstop > 0:
        play_mode.hitstop -= dt
        camera.update(p.x, dt)
        return
    update_giant(dt)
    game_world.update(dt)
    if giant is not None and giant.state != 'dead':
        keep_in_stage(giant)
    play_mode.background.update(dt)
    play_mode.hud.update(dt)
    p.x = max(TEST_X0, min(TEST_X0 + TEST_W, p.x))
    camera.update(p.x, dt)


def draw():
    clear_canvas()
    play_mode.render_scene()
    render.text('A/D 이동 · 좌클릭 와이어 · 우클릭/Q 베기 · W 회오리 · R 거인 다시 · T 공격 방식 · G 거인 바꾸기 · 1 리바이 · 2 미카사 · ESC 나가기',
                SCREEN_W // 2, 70, 14, (255, 255, 255), 'center')
    render.text(f'거인: {TEST_KINDS[pick][2]}  (G 로 바꾸기)', SCREEN_W // 2, 26, 14, (255, 235, 170), 'center')
    if real:
        render.text('공격 방식: 실제 게임 (다가가면 공격)', SCREEN_W // 2, 48, 14, (255, 210, 190), 'center')
    elif giant is not None and giant.state != 'dead':
        render.text(f'거인 공격까지 {max(0.0, attack_t):.1f}초', SCREEN_W // 2, 48, 14, (255, 210, 190), 'center')
    update_canvas()



if __name__ == '__main__':
    # 이 파일을 바로 실행해도 (VS Code 실행 버튼 등) 테스트 창이 뜬다: python main.py test 와 같다
    import os
    import sys
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    open_canvas(SCREEN_W, SCREEN_H, sync=True)
    hide_lattice()
    render.setup()
    game_framework.run(sys.modules[__name__])
    close_canvas()
