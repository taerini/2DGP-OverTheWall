"""창과 전체 화면 사이를 전환하며 게임의 화면 좌표를 유지한다."""
from ctypes import byref, c_float, c_int

import pico2d.pico2d as p2
from sdl2 import (SDL_CreateTexture, SDL_GetMouseState, SDL_GetWindowFlags,
                  SDL_PIXELFORMAT_RGBA8888, SDL_Rect, SDL_RenderClear, SDL_RenderCopy,
                  SDL_RenderSetLogicalSize, SDL_RenderWindowToLogical, SDL_SetRenderDrawColor,
                  SDL_SetRenderTarget, SDL_SetWindowFullscreen, SDL_TEXTUREACCESS_TARGET,
                  SDL_WINDOW_FULLSCREEN, SDL_WINDOW_FULLSCREEN_DESKTOP)

from config import SCREEN_H, SCREEN_W

_frame = None


def fullscreen():
    return bool(SDL_GetWindowFlags(p2.window) & SDL_WINDOW_FULLSCREEN)


def toggle_fullscreen():
    global _frame
    if fullscreen():
        if SDL_SetWindowFullscreen(p2.window, 0) == 0:
            SDL_RenderSetLogicalSize(p2.renderer, 0, 0)
        return

    if not _frame:
        _frame = SDL_CreateTexture(p2.renderer, SDL_PIXELFORMAT_RGBA8888, SDL_TEXTUREACCESS_TARGET, SCREEN_W, SCREEN_H)
    if _frame and SDL_SetWindowFullscreen(p2.window, SDL_WINDOW_FULLSCREEN_DESKTOP) == 0:
        if SDL_RenderSetLogicalSize(p2.renderer, SCREEN_W, SCREEN_H) != 0:
            SDL_SetWindowFullscreen(p2.window, 0)


def begin_frame():
    # 전체 화면에서도 카메라와 효과는 원래 해상도의 텍스처에 그린다.
    if fullscreen():
        SDL_SetRenderTarget(p2.renderer, _frame)


def present_frame():
    if fullscreen():
        SDL_SetRenderTarget(p2.renderer, None)
        SDL_SetRenderDrawColor(p2.renderer, 0, 0, 0, 255)
        SDL_RenderClear(p2.renderer)
        SDL_RenderCopy(p2.renderer, _frame, None, SDL_Rect(0, 0, SCREEN_W, SCREEN_H))
    p2.update_canvas()


def mouse_position():
    """마우스를 직접 읽는 경우에도 이벤트와 같은 게임 화면 좌표를 돌려준다."""
    x, y = c_int(), c_int()
    SDL_GetMouseState(byref(x), byref(y))
    if not fullscreen():
        return x.value, y.value
    lx, ly = c_float(), c_float()
    SDL_RenderWindowToLogical(p2.renderer, x.value, y.value, byref(lx), byref(ly))
    return lx.value, ly.value
