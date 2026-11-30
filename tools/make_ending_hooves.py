"""기존 발굽 소리를 기수별 속도·위상·좌우 위치가 다른 반복 음원으로 섞는다.

실행: python tools/make_ending_hooves.py (numpy 필요).
"""
import math
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from config import RIDE_COMPANIONS


def main():
    folder = ROOT / 'resource/sfx'
    with wave.open(str(folder / 'ending_hooves.wav'), 'rb') as src:
        rate = src.getframerate()
        raw = np.frombuffer(src.readframes(src.getnframes()), dtype='<i2')
        sample = raw.reshape(-1, src.getnchannels()).mean(axis=1)
        sample -= sample.mean()

    join = round(rate * 0.045)
    cycle = sample[:-join].copy()
    blend = np.linspace(0.0, 1.0, join, endpoint=False)
    cycle[:join] = sample[-join:] * (1.0 - blend) + sample[:join] * blend
    seconds, overlap = 8.0, 0.20
    length, seam = round(seconds * rate), round(overlap * rate)
    times = np.arange(length + seam, dtype=float)
    stereo = np.zeros((len(times), 2))

    count = len(RIDE_COMPANIONS)
    for i, (_, dx, _) in enumerate(RIDE_COMPANIONS):
        pace = 0.88 + (i * 7 % count) / max(1, count - 1) * 0.225
        phase = ((i * 0.618034) % 1.0) * len(cycle)
        position = times * pace + phase + rate * 0.022 * np.sin(times / rate * (1.6 + i * 0.14) + i)
        voice = np.interp(position, np.arange(len(cycle)), cycle, period=len(cycle))
        # 기수의 좌우 위치를 소리에도 반영한다.
        pan = math.pi / 4 + dx / 560 * math.pi / 8
        stereo += voice[:, None] * np.array((math.cos(pan), math.sin(pan)))

    blend = np.linspace(0.0, 1.0, seam, endpoint=False)[:, None]
    stereo[:seam] = stereo[length:] * (1.0 - blend) + stereo[:seam] * blend
    stereo = stereo[:length]
    rms = np.sqrt(np.mean(stereo ** 2))
    level = 1.33 * np.sqrt(np.mean(sample ** 2))
    stereo *= min(level / rms, 27000 / np.abs(stereo).max())
    with wave.open(str(folder / 'ending_hooves_group.wav'), 'wb') as dest:
        dest.setparams((2, 2, rate, 0, 'NONE', 'not compressed'))
        dest.writeframes(np.rint(stereo).astype('<i2').tobytes())


if __name__ == '__main__':
    main()
