from pico2d import *

import camera
import game_framework
import play_mode
import story_mode
import render
import sound
from background import Background
from config import *

background = None
t = 0.0


def init():
    global background, t
    import boss_stage
    boss_stage.reset()          # 처음 판(1판) 구간으로 되돌린다
    background = Background()
    camera.reset(SCREEN_W * 0.42 + 700)
    t = 0.0
    sound.play_bgm('title')     # 차분하지만 불안한 곡. 플레이에 들어가도 끊지 않고 이어서 흐른다


def finish():
    pass


def pause():
    pass


def resume():
    pass


def start_game():
    import boss_stage

    boss_stage.reset()
    story_mode.prepare('prologue', play_mode)
    game_framework.change_mode(story_mode)
    sound.play_bgm('title')


def handle_events():
    for event in game_framework.get_events():
        if event.type == SDL_QUIT:
            game_framework.quit()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            game_framework.quit()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_F2:
            import stage1
            game_framework.change_mode(stage1.prepare_after_female())
        elif event.type == SDL_KEYDOWN and event.key == SDLK_F3:
            import boss_stage
            game_framework.change_mode(boss_stage.prepare('ending'))
            return
        elif event.type == SDL_KEYDOWN and event.key == SDLK_F4:
            import boss_stage
            boss_stage.preview_colossal()
            return
        elif event.type == SDL_KEYDOWN and event.key == SDLK_F5:
            import boss_stage
            game_framework.change_mode(boss_stage.prepare('armor'))
            return
        elif t > 0.4 and (event.type == SDL_MOUSEBUTTONDOWN or
                          (event.type == SDL_KEYDOWN and event.key in (SDLK_SPACE, SDLK_RETURN))):
            start_game()
            return


def update():
    global t
    dt = game_framework.frame_time
    t += dt
    camera.x += 25 * dt
    background.update(dt)


TEXT = (244, 240, 230)
SUB = (196, 200, 200)
KEY_U = 3                       # 키캡 픽셀 크기 (20칸 → 60px)
# 마우스 그림 (7×9). L/R은 왼쪽/오른쪽 버튼 자리
MOUSE = ['.#####.', '#LL#RR#', '#LL#RR#', '#######', '#.....#', '#.....#', '#.....#', '#.....#', '.#####.']
CONTROLS = [('A/D', '좌우 이동'), ('L', '와이어'), ('R', '베기 (Q도 가능)'), ('W', '회오리')]
ARROW = ['#...', '##..', '###.', '####', '###.', '##..', '#...']   # 오른쪽을 가리키는 작은 화살표 (4×7)


def fade(start, dur=0.5):
    """t 가 start 부터 dur 동안 0 → 1"""
    return max(0.0, min(1.0, (t - start) / dur))


def draw_key(cx, y, kind, label, a):
    """키캡 하나와 아래 이름. cx 는 가운데, y 는 키캡 아래"""
    w = 20 * KEY_U
    x = cx - w / 2
    if kind == 'A/D':
        render.pixel_key(cx - 16 * KEY_U, y, 'A', True, u=KEY_U, w=15, alpha=a)
        render.pixel_key(cx + KEY_U, y, 'D', True, u=KEY_U, w=15, alpha=a)
    elif kind in ('L', 'R'):
        render.pixel_key(x, y, ' ', True, u=KEY_U, alpha=a)
        ink = {'#': (30, 28, 36), kind: (214, 84, 70)}
        render.pixel_map(MOUSE, x + 6 * KEY_U, y + 7 * KEY_U, KEY_U, ink, 255 * a)
    else:
        render.pixel_key(x, y, kind, True, u=KEY_U, alpha=a)
    render.text(label, cx, y - 20, 16, SUB, 'center', alpha=a, shadow=False)


def draw():
    clear_canvas()
    background.draw_back()
    background.draw_terrain()
    background.draw_front()
    # 글자 뒤만 살짝 어둡게: 가운데 띠가 가장 진하고 위아래로 옅어진다
    render.rect(0, 0, SCREEN_W, SCREEN_H, (0, 0, 0), 40)
    for k in range(12):
        render.rect(0, 150 + k * 8, SCREEN_W, 570 - k * 8, (8, 10, 14), 14)
    cx = SCREEN_W / 2
    # 제목
    a = fade(0.0, 0.8)
    render.pixel_number('OVER THE WALL', cx, 470, 9, TEXT, 255 * a)
    # 조작 안내
    a = fade(0.4)
    gap = 150
    for i, (kind, label) in enumerate(CONTROLS):
        draw_key(cx + (i - 1.5) * gap, 288, kind, label, a)
    # 시작 안내: 상자 없이 글자만, 양옆 픽셀 화살표가 글자 쪽으로 까딱인다
    if t > 0.8:
        a = fade(0.8)
        y = 132
        render.text('클릭하여 출격', cx, y, 20, TEXT, 'center', alpha=a)
        render.text('F2 · 여성형 격파 이후부터 테스트', cx, y - 42, 14, SUB, 'center', alpha=a)
        render.text('F3 · 엔딩 보기', cx, y - 68, 14, SUB, 'center', alpha=a)
        render.text('F4 · 초대형 거인 변신부터 보기', cx, y - 94, 14, SUB, 'center', alpha=a)
        render.text('F5 · 갑옷 거인전부터 시작', cx, y - 116, 14, SUB, 'center', alpha=a)
        render.text('F11 · 전체 화면', SCREEN_W - 24, 24, 14, SUB, 'right', alpha=a)
        nudge = 5 * abs((t % 1.0) * 2 - 1)    # 0 → 5 → 0: 글자 쪽으로 다가갔다 물러난다
        render.pixel_map(ARROW, cx - 104 - nudge, y - 10, 3, {'#': TEXT}, 255 * a)
        render.pixel_map([r[::-1] for r in ARROW], cx + 92 + nudge, y - 10, 3, {'#': TEXT}, 255 * a)
