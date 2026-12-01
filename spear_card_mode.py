"""희귀 장비 획득: 뇌창. 고르는 카드가 아니라 금빛 카드 한 장이 빛을 내며 나타나고, 받으면 사용법을 알려 준다."""
import math

from pico2d import (SDL_BUTTON_LEFT, SDL_KEYDOWN, SDL_MOUSEBUTTONDOWN, SDL_QUIT, SDLK_ESCAPE, SDLK_RETURN,
                    SDLK_SPACE, clear_canvas, get_events, update_canvas)

import game_framework
import pause_mode
import play_mode
import render
import sound
import upgrade
from config import FONT_TITLE, SCREEN_H, SCREEN_W

CARD_W, CARD_H = 280, 360
GOLD = (244, 203, 100)
GOLD_DARK = (120, 88, 36)
READY_AT = 0.9          # 카드가 다 떠오른 뒤에 받을 수 있다 (실수로 바로 넘기지 않게)
t = 0.0
taken = False
on_taken = None         # 받은 뒤 부를 함수 (사용법 안내 시작)


def offer(after=None):
    """게임 위에 뇌창 획득 화면을 띄운다."""
    global on_taken
    on_taken = after
    game_framework.push_mode(__import__(__name__))


def init():
    global t, taken
    t, taken = 0.0, False
    sound.sfx('gate_open')              # 묵직하게 열리는 소리로 귀한 물건을 얻는 순간을 알린다


def finish():
    pass


def pause():
    pass


def resume():
    pass


def take():
    global taken
    if taken or t < READY_AT:
        return
    taken = True
    upgrade.apply(upgrade.SPEAR_CARD)
    game_framework.pop_mode()
    if on_taken:
        on_taken()


def handle_events():
    for event in get_events():
        if event.type == SDL_QUIT:
            game_framework.quit()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            pause_mode.open_menu(render_scene)
            return
        elif (event.type == SDL_KEYDOWN and event.key in (SDLK_SPACE, SDLK_RETURN)) or \
                (event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT):
            take()
            return


def update():
    global t
    t += game_framework.frame_time


def draw():
    clear_canvas()
    render_scene()
    update_canvas()


def render_scene():
    play_mode.render_scene()
    render.rect(0, 0, SCREEN_W, SCREEN_H, (0, 0, 0), 175)
    cx, cy = SCREEN_W / 2, SCREEN_H / 2 - 10
    rise = min(1.0, t / 0.6)
    ease = 1 - (1 - rise) ** 3
    cy -= (1 - ease) * 60
    # 뒤에서 도는 금빛 빛줄기
    for k in range(16):
        ang = t * 0.35 + k * math.pi / 8
        length = 330 + 30 * math.sin(t * 3 + k)
        for w in range(3):
            off = (w - 1) * 0.025
            render.line(cx, cy, cx + math.cos(ang + off) * length, cy + math.sin(ang + off) * length,
                        GOLD, 26 * ease)
    # 번쩍: 나타나는 순간 하얗게
    if t < 0.35:
        render.rect(0, 0, SCREEN_W, SCREEN_H, (255, 248, 220), 160 * (1 - t / 0.35))
    render.text('희귀 장비 획득', cx, SCREEN_H - 92, 34, GOLD, 'center', FONT_TITLE, alpha=ease)
    # 카드
    l, b, r, tp = cx - CARD_W / 2, cy - CARD_H / 2, cx + CARD_W / 2, cy + CARD_H / 2
    glow = 0.5 + 0.5 * math.sin(t * 4)
    render.rect(l - 10, b - 10, r + 10, tp + 10, GOLD, (30 + 30 * glow) * ease)
    render.rect(l, b, r, tp, (43, 33, 20), 245 * ease)
    for w, a in ((3, 255), (7, 90)):
        render.rect(l - w, tp, r + w, tp + 3, GOLD, a * ease)
        render.rect(l - w, b - 3, r + w, b, GOLD, a * ease)
        render.rect(l - w, b, l, tp, GOLD, a * ease)
        render.rect(r, b, r + w, tp, GOLD, a * ease)
    render.text('희귀 · 장비', l + 18, tp - 26, 13, GOLD, 'left', alpha=ease, shadow=False)
    art = render.image('thunder_spear.png', pixel=True)
    art.opacify(ease)
    art.composite_draw(0.55, '', cx, tp - 120 + 4 * math.sin(t * 2.5), 120, 120 * art.h / art.w)
    art.opacify(1.0)
    render.text('뇌창', cx, tp - 205, 30, (255, 236, 190), 'center', FONT_TITLE, alpha=ease)
    render.text('갑옷을 깨뜨리는 폭탄 창', cx, tp - 240, 15, (226, 214, 190), 'center', alpha=ease, shadow=False)
    render.text('탄약 5발', cx, tp - 264, 15, (226, 214, 190), 'center', alpha=ease, shadow=False)
    if t >= READY_AT:
        blink = 0.55 + 0.45 * math.sin(t * 5)
        render.text('클릭 또는 Space로 받기', cx, b + 22, 15, GOLD, 'center', alpha=blink, shadow=False)
