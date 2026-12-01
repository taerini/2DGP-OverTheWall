"""게임 화면을 멈추고 처음부터 시작하거나 타이틀로 나갈 수 있는 메뉴."""
from pico2d import (SDL_BUTTON_LEFT, SDL_KEYDOWN, SDL_MOUSEBUTTONDOWN, SDL_MOUSEMOTION, SDL_QUIT,
                    SDLK_DOWN, SDLK_ESCAPE, SDLK_RETURN, SDLK_SPACE, SDLK_UP,
                    clear_canvas, get_events, update_canvas)

import camera
import game_framework
import render
import sound
from config import FONT_TITLE, SCREEN_H, SCREEN_W


OPTIONS = ('처음부터 시작하기', '타이틀로 나가기')
CX, CY = SCREEN_W / 2, SCREEN_H / 2
BUTTON_W, BUTTON_H, BUTTON_GAP = 324, 48, 14
draw_underlay = None
selected = 0


def open_menu(draw_scene):
    global draw_underlay
    draw_underlay = draw_scene
    game_framework.push_mode(__import__(__name__))


def init():
    global selected
    selected = 0
    sound.pause_audio()


def finish():
    global draw_underlay
    draw_underlay = None
    sound.resume_audio()


def update():
    pass


def button_rect(index):
    y = CY - 6 - index * (BUTTON_H + BUTTON_GAP)
    return CX - BUTTON_W / 2, y - BUTTON_H / 2, CX + BUTTON_W / 2, y + BUTTON_H / 2


def option_at(x, y):
    for index in range(len(OPTIONS)):
        left, bottom, right, top = button_rect(index)
        if left <= x <= right and bottom <= y <= top:
            return index
    return None


def choose(index):
    import title_mode

    sound.stop_effects()
    sound.stop_bgm(0)
    if index == 0:
        title_mode.start_game()
    else:
        game_framework.change_mode(title_mode)


def handle_events():
    global selected
    for event in get_events():
        if event.type == SDL_QUIT:
            game_framework.quit()
            return
        if event.type == SDL_KEYDOWN:
            if event.key == SDLK_ESCAPE:
                game_framework.pop_mode()
                return
            if event.key in (SDLK_UP, SDLK_DOWN):
                selected = (selected + (-1 if event.key == SDLK_UP else 1)) % len(OPTIONS)
            elif event.key in (SDLK_RETURN, SDLK_SPACE):
                choose(selected)
                return
        elif event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            index = option_at(event.x, SCREEN_H - 1 - event.y)
            if index is not None:
                selected = index
                if event.type == SDL_MOUSEBUTTONDOWN and event.button == SDL_BUTTON_LEFT:
                    choose(index)
                    return


def draw():
    clear_canvas()
    draw_underlay()
    camera.screen_scale()
    render.rect(0, 0, SCREEN_W, SCREEN_H, (4, 7, 11), 170)
    render.rect(CX - 193, CY - 148, CX + 193, CY + 121, (120, 111, 90))
    render.rect(CX - 191, CY - 146, CX + 191, CY + 119, (24, 27, 31))
    render.text('일시정지', CX, CY + 74, 36, (245, 236, 216), 'center', FONT_TITLE)
    for i, label in enumerate(OPTIONS):
        left, bottom, right, top = button_rect(i)
        active = i == selected
        render.rect(left, bottom, right, top, (219, 179, 101) if active else (77, 82, 89))
        render.rect(left + 2, bottom + 2, right - 2, top - 2, (68, 53, 34) if active else (34, 38, 43))
        render.text(label, CX, (top + bottom) / 2, 22, (251, 230, 185) if active else (225, 226, 225), 'center')
    render.text('Esc 계속하기', CX, CY - 115, 16, (171, 172, 169), 'center')
    update_canvas()
