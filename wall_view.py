"""실시간 성벽 감시 화면."""
import pico2d.pico2d as p2
from sdl2 import (SDL_CreateTexture, SDL_GetRenderTarget, SDL_PIXELFORMAT_RGBA8888, SDL_Rect,
                  SDL_RenderClear, SDL_RenderCopy, SDL_SetRenderDrawColor, SDL_SetRenderTarget,
                  SDL_TEXTUREACCESS_TARGET)

import camera
import render
from config import SCREEN_H, SCREEN_W, WALL_VIEW_LEFT, WALL_VIEW_MARGIN, WALL_VIEW_SIZE, WALL_VIEW_ZOOM

_texture = None


def draw(draw_world, attacking):
    """월드를 성벽 시점으로 한 번 그려 오른쪽 위에 표시한다."""
    global _texture
    renderer = p2.renderer
    if _texture is None:
        _texture = SDL_CreateTexture(renderer, SDL_PIXELFORMAT_RGBA8888, SDL_TEXTUREACCESS_TARGET, SCREEN_W, SCREEN_H)
    if not _texture:
        return
    previous = SDL_GetRenderTarget(renderer)
    if SDL_SetRenderTarget(renderer, _texture) != 0:
        return
    try:
        camera.screen_scale()
        SDL_SetRenderDrawColor(renderer, 0, 0, 0, 255)
        SDL_RenderClear(renderer)
        with camera.fixed_view(WALL_VIEW_LEFT, 0.0, WALL_VIEW_ZOOM):
            draw_world()
    finally:
        SDL_SetRenderTarget(renderer, previous)
        camera.screen_scale()

    w, h = WALL_VIEW_SIZE
    x, top = SCREEN_W - w - WALL_VIEW_MARGIN, SCREEN_H - WALL_VIEW_MARGIN
    y = top - h - 24
    border = (166, 67, 54) if attacking else (48, 60, 69)
    render.rect(x - 2, y - 2, x + w + 2, top + 2, border)
    SDL_RenderCopy(renderer, _texture, None, SDL_Rect(x, SCREEN_H - y - h, w, h))
    status = f'성벽 · 공격 중 {attacking}' if attacking else '성벽 감시'
    render.text(status, x + 10, top - 12, 15, (255, 241, 218))
