import time

import pico2d
from sdl2 import SDL_KEYDOWN, SDL_MOUSEBUTTONDOWN, SDL_MOUSEMOTION, SDLK_F11

import display
from config import SCREEN_H, SCREEN_W

running = None
stack = None
frame_time = 0.0
steps = 1          # 한 번 그릴 때마다 갱신할 횟수 (자동 시연은 빨리 감기)


def change_mode(mode):
    # 쌓여 있는 모드를 모두 정리하고 새 모드로 바꾼다
    global stack
    while stack:
        stack.pop().finish()
    stack.append(mode)
    mode.init()


def push_mode(mode):
    global stack
    if stack:
        stack[-1].pause()
    stack.append(mode)
    mode.init()


def pop_mode():
    global stack
    if stack:
        stack.pop().finish()
    if stack:
        stack[-1].resume()


def quit():
    global running
    running = False


def get_events():
    events = []
    for event in pico2d.get_events():
        if event.type == SDL_KEYDOWN and event.key == SDLK_F11:
            display.toggle_fullscreen()
        elif event.type in (SDL_MOUSEBUTTONDOWN, SDL_MOUSEMOTION) and not (
            0 <= event.x < SCREEN_W and 0 <= event.y < SCREEN_H
        ):
            continue  # 전체 화면의 검은 여백에는 조작할 곳이 없다
        else:
            events.append(event)
    return events


def run(start_mode):
    global running, stack, frame_time
    running = True
    stack = [start_mode]
    start_mode.init()

    current_time = time.time()
    while running:
        stack[-1].handle_events()
        for _ in range(steps):
            stack[-1].update()
        display.begin_frame()
        stack[-1].draw()
        display.present_frame()
        now = time.time()
        # 창을 끌거나 멈췄을 때 한 번에 크게 튀지 않도록 상한을 둔다
        frame_time = min(now - current_time, 1 / 30)
        current_time = now

    while stack:
        stack.pop().finish()
