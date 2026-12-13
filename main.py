import os
import sys

# 어디서 실행해도 resource/ 를 찾을 수 있도록 작업 폴더를 맞춘다
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from pico2d import open_canvas, close_canvas, hide_lattice

import game_framework
import render
import title_mode
from config import SCREEN_W, SCREEN_H

open_canvas(SCREEN_W, SCREEN_H, sync=True)
hide_lattice()
render.setup()
if 'test' in sys.argv[1:]:          # python main.py test → 테스트 창 (test_mode.py)
    import test_mode
    game_framework.run(test_mode)
elif 'armor' in sys.argv[1:]:       # python main.py armor → 갑옷 거인 연습 (쓰러지면 바로 다시 시작)
    import armor_stage
    import boss_stage
    if 'demo' in sys.argv[1:]:
        import demo
        demo.ON = True             # python main.py armor demo → 갑옷 거인전 자동 시연 (일반 속도)
    else:
        armor_stage.practice = True
    game_framework.run(boss_stage.prepare('armor'))
elif 'beast' in sys.argv[1:]:       # python main.py beast → 짐승 거인전부터 (시간시나 입구)
    import stage1
    game_framework.run(stage1.prepare_after_female('beast'))
elif 'after-female' in sys.argv[1:]:
    import stage1
    game_framework.run(stage1.prepare_after_female())
elif 'demo' in sys.argv[1:]:        # python main.py demo → 자동 시연 (지난 이야기부터 엔딩까지 컴퓨터가 플레이)
    import demo
    import play_mode
    import story_mode
    demo.ON = True
    game_framework.steps = demo.SPEED
    story_mode.prepare('prologue', play_mode)
    game_framework.run(story_mode)
else:
    game_framework.run(title_mode)
close_canvas()
