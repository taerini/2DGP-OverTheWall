"""배경 음악과 효과음. 같은 곡을 이미 틀고 있으면 처음부터 다시 틀지 않는다 (모드가 바뀌어도 이어서 흐르게)."""
from pico2d import load_music, load_wav
from sdl2.sdlmixer import (Mix_FadeInChannel, Mix_FadeInMusic, Mix_FadeOutChannel, Mix_FadeOutMusic,
                           Mix_HaltChannel, Mix_HaltMusic, Mix_Pause, Mix_PauseMusic,
                           Mix_PlayingMusic, Mix_Resume, Mix_ResumeMusic)

import camera
from config import BATTLE_BGM_VOLUME, BGM_VOLUME, MUTE, SFX_VOLUME

_music = {}          # 불러온 곡 (한 번만 불러온다)
_now = None          # 지금 트는 곡 이름


def play_bgm(name, fade_ms=1500, loops=-1):
    """resource/bgm/<name>.mp3 를 튼다 (loops=-1 이면 계속 반복, 1 이면 한 번만). 처음엔 fade_ms 동안 서서히 커진다"""
    global _now
    if MUTE:
        return
    if _now == name and Mix_PlayingMusic():
        return
    m = _music.get(name)
    if m is None:
        m = load_music(f'resource/bgm/{name}.mp3')
        if m is None:           # 소리 장치가 없으면 조용히 넘어간다
            return
        _music[name] = m
    m.set_volume(BATTLE_BGM_VOLUME.get(name, BGM_VOLUME))
    Mix_FadeInMusic(m.music, loops, fade_ms)
    _now = name


def stop_bgm(fade_ms=1000):
    global _now
    if _now is not None:
        if fade_ms > 0:
            Mix_FadeOutMusic(fade_ms)
        else:
            Mix_HaltMusic()
        _now = None
    elif fade_ms == 0 and Mix_PlayingMusic():
        Mix_HaltMusic()


def pause_audio():
    Mix_PauseMusic()
    Mix_Pause(-1)


def resume_audio():
    Mix_ResumeMusic()
    Mix_Resume(-1)


def stop_effects():
    Mix_HaltChannel(-1)


# ------------------------------------------------ 효과음 (resource/sfx/<name>.wav, PixelLab 으로 만든 소리)
_wavs = {}


def _wav(name, volume):
    if MUTE:
        return
    if name not in _wavs:
        try:
            _wavs[name] = load_wav(f'resource/sfx/{name}.wav')
        except OSError:
            _wavs[name] = None
    w = _wavs[name]
    if w is None:
        return
    w.set_volume(SFX_VOLUME.get(name, SFX_VOLUME['default']) if volume is None else volume)
    return w


def sfx(name, volume=None):
    """효과음을 한 번 튼다. 소리 장치가 없으면 조용히 넘어간다"""
    w = _wav(name, volume)
    if w is not None:
        w.play()


def sfx_fade(name, fade_ms, volume=None):
    """효과음을 fade_ms 동안 서서히 커지게 튼다 (결말의 바다 소리)"""
    w = _wav(name, volume)
    if w is not None:
        Mix_FadeInChannel(-1, w.wav, 0, fade_ms)


def sfx_loop(name, fade_ms=140):
    """반복 중인 효과음을 끌 때 쓸 채널을 돌려준다."""
    w = _wav(name, None)
    if w is not None:
        channel = Mix_FadeInChannel(-1, w.wav, -1, fade_ms)
        if channel >= 0:
            return channel


def stop_sfx_loop(channel, fade_ms=0):
    if channel is None:
        return
    if fade_ms > 0:
        Mix_FadeOutChannel(channel, fade_ms)
    else:
        Mix_HaltChannel(channel)


def sfx_at(name, x, volume=None):
    """그 자리(월드 x)가 화면에 보일 때만 튼다 (멀리 있는 거인 소리는 안 들리게)"""
    if camera.visible(x, x, 200):
        sfx(name, volume)
