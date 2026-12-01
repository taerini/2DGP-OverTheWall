"""이야기 장면: 그림 한 장 + 인물 이름 + 대사를 차례로 넘겨 본다 (판과 판 사이).

story_mode.prepare('prologue', play_mode) 처럼 대본과 다음 모드를 정한 뒤 change_mode(story_mode).
- 그림: resource/story/<대본>_<번호>.png. 번호 대신 파일 이름을 쓰면 기존 그림을 재사용한다.
- 대사는 한 글자씩 나온다. 클릭·스페이스: 다 나왔으면 다음, 나오는 중이면 끝까지. ESC: 대본 전체를 건너뛴다.
대본은 원작의 흐름을 따르되 대사는 원작을 옮기지 않고 새로 쓴다.
"""
import os

from pico2d import *

import demo
import game_framework
import pause_mode
import render
from config import *

TYPE_SPEED = 30.0        # 초당 글자 수
FADE = 0.45              # 장면이 바뀔 때 어두워졌다 밝아지는 시간
FLASHBACK_FADE_OUT = 0.3  # 성문 장면이 어두워지는 시간
FLASHBACK_FADE_IN = 0.5   # 돌계단 회상 장면이 밝아지는 시간
PROLOGUE_END_FADE = 0.75  # 프롤로그 마지막 장면이 어두워지는 시간
PROLOGUE_END_HOLD = 0.2   # 게임이 시작되기 전 검은 화면을 유지하는 시간
IMG_W, IMG_H = 960, 540  # 그림을 그리는 크기 (16:9)
IMG_Y = SCREEN_H - 40 - IMG_H / 2
NAME_COL = (240, 210, 140)
TEXT_COL = (236, 232, 224)

# 대본: [(그림 번호 또는 파일 이름, 인물 ('' 이면 해설), 대사, 그림이 없을 때 띄울 장면 설명)]
SCRIPTS = {
    'prologue': [
        (0, '', '845년, 시간시나 구. 벽이 뚫리고 거인들이 쏟아져 들어왔다.', '벽 위로 솟은 초대형 거인의 얼굴'),
        (1, '에렌', '거인을… 이 세상에서 한 마리도 남기지 않겠어.', '무너진 마을, 불길 속 거인'),
        (3, '', '5년 뒤, 에렌은 조사병단에 들어갔다. 그리고 이제, 거인과 싸우기 위해 벽 밖으로 나선다.', '열리는 성문과 말 탄 조사병단'),
        ('prologue_flashback', '아르민', '에렌, 바다 기억나? 상인이 평생을 바쳐도 다 쓸어담지 못할 만큼 거대한 소금 호수 말이야.', '회상'),
        ('prologue_flashback', '에렌', '네가 보여준 책에 있던 거?', '회상'),
        ('prologue_flashback', '아르민', '응. 벽 밖에는 거인만 있는 게 아니야.', '회상'),
        ('prologue_aurora', '아르민', '흐르는 불, 얼음 대지.', '얼음 대지 위로 흐르는 오로라'),
        ('prologue_sand', '아르민', '모래 설원.', '노을에 물든 모래 언덕'),
        ('prologue_flashback', '아르민', '그걸 보기 위해 조사병단에 들어온 거잖아.', '회상'),
        ('prologue_flashback', '아르민', '그러니까 일단  바다를 보러가자!', '회상'),
        ('prologue_flashback', '에렌', '그래. 같이 가자.', '회상'),
        ('prologue_flashback', '아르민', '약속한 거다, 알았지?', '회상'),
    ],
    's1_end': [
        (1, '', '여성형을 쓰러뜨렸지만, 숲 안에는 에렌을 지키다 쓰러진 리바이 반이 남아 있었다.', '고요해진 거대수의 숲'),
        (1, '에렌', '내가… 처음부터 싸웠다면.', '고요해진 거대수의 숲'),
        (2, '', '여성형이 다시 일어섰을 때 에렌도 거인으로 맞섰지만, 끝내 리바이와 미카사의 도움으로 숲을 빠져나갔다.', '에렌을 안고 날아오르는 미카사'),
        ('s2_end_0', '', '며칠 뒤, 스토헤스 구에서 정체가 드러난 여성형은 스스로를 수정에 가두었다.', '수정 속에 잠든 소녀'),
        ('s2_end_1', '', '무너진 성벽의 틈 사이로, 거인의 얼굴이 드러났다.', '벽 속의 거인 얼굴'),
        ('s2_end_1', '', '얼마 뒤 월 로제에서 라이너와 베르톨트가 에렌 앞에 섰다. 두 사람은 갑옷 거인과 초대형 거인이었다.', '벽 속의 거인 얼굴'),
        ('s3_end_2', '', '몇 달 뒤, 성문을 막을 수 있게 된 에렌과 조사병단은 시간시나 구로 향했다. 5년 전 잃은 마을을 되찾기 위해.', '달빛 아래 버려진 시간시나와 성문'),
    ],
    's2_end': [
        (0, '', '쓰러진 여성형은 스스로를 단단한 수정 속에 가두었다. 아무것도 알아낼 수 없었다.', '수정 속에 잠든 소녀'),
        (1, '', '그리고 무너진 벽의 틈 사이로, 거인의 얼굴이 보였다.', '벽 속의 거인 얼굴'),
        (1, '', '그리고 동기 라이너와 베르톨트가 정체를 밝혔다. 갑옷 거인과 초대형 거인이었다.', '벽 속의 거인 얼굴'),
        (1, '에렌', '…이 배신자들이!', '벽 속의 거인 얼굴'),
    ],
    's3_end': [
        (0, '', '팔이 떨어진 갑옷 위로, 하늘에서 초대형 거인이 떨어져 내렸다.', '벽 위로 떨어지는 초대형 거인과 증기'),
        (0, '', '증기 속에서 그들은 에렌을 붙잡아 벽 밖으로 달아났다.', '벽 위로 떨어지는 초대형 거인과 증기'),
        (1, '', '해 지는 평야. 조사병단이 쫓아가 끝내 에렌을 되찾았다.', '노을 평야를 달리는 조사병단'),
        (1, '미카사', '다시는 놓치지 않아.', '노을 평야를 달리는 조사병단'),
        (2, '', '몇 달 뒤, 850년. 에렌은 몸을 굳히는 힘으로 성문을 막을 수 있게 되었다.', '달빛 아래 버려진 시간시나와 성문'),
        (2, '', '조사병단은 5년 전 잃어버린 시간시나 구로 향한다. 에렌의 집 지하실을 찾아.', '달빛 아래 버려진 시간시나와 성문'),
        (2, '리바이', '이번엔 돌아간다. 지하실까지 간다.', '달빛 아래 버려진 시간시나와 성문'),
    ],
    's4_mid': [
        (0, '', '목덜미를 베기 직전, 네 발로 달리는 거인이 뛰어들어 짐승 거인을 물고 달아났다.', '쓰러진 짐승 거인과 그를 물고 달아나는 차력 거인'),
        (0, '리바이', '쳇… 놓쳤군.', '쓰러진 짐승 거인과 그를 물고 달아나는 차력 거인'),
        (0, '', '숨 돌릴 틈도 없이, 성벽 위에서 갑옷 거인이 뛰어내렸다.', '쓰러진 짐승 거인과 그를 물고 달아나는 차력 거인'),
        (0, '에렌', '여기서 끝내자, 라이너!', '쓰러진 짐승 거인과 그를 물고 달아나는 차력 거인'),
    ],
    's4_mid2': [
        (0, '', '갑옷이 무릎을 꿇은 그때, 마을 쪽에서 하늘을 찢는 폭발이 일었다.', '폭발 속에서 일어서는 초대형 거인'),
        (0, '', '불기둥 속에서 벽보다 큰 거인이 일어선다. 베르톨트, 초대형 거인이었다.', '폭발 속에서 일어서는 초대형 거인'),
        (0, '아르민', '증기가 멈추는 순간이 있을 거야. 그때 목덜미까지 올라가!', '폭발 속에서 일어서는 초대형 거인'),
    ],
    's4_end': [
        (0, '', '초대형 거인이 쓰러지고, 시간시나에 아침이 왔다. 많은 것을 잃은 승리였다.', '아침 햇살 속 쓰러진 초대형 거인'),
        (1, '', '에렌의 집 지하실. 등불 아래 아버지의 일기와 사진, 그리고 작은 열쇠.', '등불 하나 켜진 지하실 책상'),
        (1, '에렌', '벽 밖에도… 사람이 살고 있었어.', '등불 하나 켜진 지하실 책상'),
        (1, '', '벽 너머의 진실을 안 조사병단은, 마침내 벽 밖으로 나선다.', '등불 하나 켜진 지하실 책상'),
    ],
    'ending': [
        (0, '', '끝없이 이어지는 물. 아르민이 책에서 보여 주던, 소금물로 된 호수였다.', '바닷가에 선 조사병단'),
        (0, '아르민', '봐, 에렌. 바다야. 정말로 있었어.', '바닷가에 선 조사병단'),
        (0, '에렌', '저 너머에는… 무엇이 있을까.', '바닷가에 선 조사병단'),
        (0, '', '- 끝 -', '바닷가에 선 조사병단'),
    ],
}

key = 'prologue'
next_mode = None
lines = []
images = {}
i = 0
t = 0.0           # 이번 대사가 나온 뒤 지난 시간
fade_t = 0.0      # 장면이 바뀌는 연출 남은 시간
fade_out_t = 0.0  # 화면을 어둡게 한 뒤 다음 장면까지 남은 시간


def prepare(script, after):
    """다음에 보여 줄 대본과, 다 본 뒤 넘어갈 모드"""
    global key, next_mode
    key, next_mode = script, after


def init():
    global lines, i, t, fade_t, fade_out_t
    lines = SCRIPTS[key]
    i, t, fade_t = 0, 0.0, FADE
    fade_out_t = 0.0
    images.clear()
    for n, _, _, _ in lines:
        name = f'{key}_{n}' if isinstance(n, int) else n
        path = f'resource/story/{name}.png'
        if n not in images and os.path.exists(path):
            images[n] = render.image(path[len('resource/'):], pixel=True)


def finish():
    pass


def pause():
    pass


def resume():
    pass


def shown():
    """지금 대사에서 나온 글자 수"""
    return int(t * TYPE_SPEED)


def flashback_entry(index):
    return (key == 'prologue' and index > 0 and lines[index - 1][0] == 3
            and lines[index][0] == 'prologue_flashback')


def at_prologue_end():
    return key == 'prologue' and i == len(lines) - 1


def advance():
    global i, t, fade_t, fade_out_t
    if fade_out_t > 0 or (fade_t > 0 and flashback_entry(i)):
        return
    text = lines[i][2]
    if shown() < len(text):
        t = len(text) / TYPE_SPEED + 0.01      # 나오는 중이면 끝까지 보여 준다
        return
    if i + 1 >= len(lines):
        if at_prologue_end():
            fade_out_t = PROLOGUE_END_FADE + PROLOGUE_END_HOLD
        else:
            done()
        return
    if flashback_entry(i + 1):
        fade_out_t = FLASHBACK_FADE_OUT
        return
    if lines[i + 1][0] != lines[i][0]:
        fade_t = FADE                          # 그림이 바뀔 때만 어두워졌다 밝아진다
    i, t = i + 1, 0.0


def done():
    game_framework.change_mode(next_mode)


def handle_events():
    for event in get_events():
        if event.type == SDL_QUIT:
            game_framework.quit()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            pause_mode.open_menu(render_scene)
            return
        elif event.type == SDL_KEYDOWN and event.key == SDLK_TAB:
            done()
            return
        elif event.type == SDL_MOUSEBUTTONDOWN or (event.type == SDL_KEYDOWN and event.key in (SDLK_SPACE, SDLK_RETURN)):
            advance()


def update():
    global i, t, fade_t, fade_out_t
    dt = game_framework.frame_time
    if fade_out_t > 0:
        fade_out_t = max(0.0, fade_out_t - dt)
        if fade_out_t == 0:
            if at_prologue_end():
                done()
            else:
                i, t, fade_t = i + 1, 0.0, FLASHBACK_FADE_IN
        return
    if fade_t > 0 and flashback_entry(i):
        fade_t = max(0.0, fade_t - dt)
        return
    t += dt
    fade_t = max(0.0, fade_t - dt)
    if demo.ON:
        demo.story(__import__('story_mode'))


def wrap(text, width):
    """글자 수로 줄을 나눈다 (한글은 글자 폭이 고르다)"""
    out, line = [], ''
    for word in text.split(' '):
        if len(line) + len(word) + 1 > width and line:
            out.append(line)
            line = word
        else:
            line = (line + ' ' + word).strip()
    out.append(line)
    return out


def draw():
    clear_canvas()
    render_scene()
    update_canvas()


def render_scene():
    render.rect(0, 0, SCREEN_W, SCREEN_H, (8, 8, 11), 255)
    n, who, text, scene = lines[i]
    revealing_flashback = fade_t > 0 and flashback_entry(i)
    cx = SCREEN_W / 2
    img = images.get(n)
    if img:
        img.draw(cx, IMG_Y, IMG_W, IMG_H)
    else:                                       # 그림이 아직 없다: 장면 설명
        render.rect(cx - IMG_W / 2, IMG_Y - IMG_H / 2, cx + IMG_W / 2, IMG_Y + IMG_H / 2, (22, 24, 30), 255)
        render.text(scene, cx, IMG_Y, 22, (120, 124, 136), 'center', shadow=False)
    # 아래 대사 상자
    box_top = IMG_Y - IMG_H / 2 - 18
    render.rect(cx - IMG_W / 2, 26, cx + IMG_W / 2, box_top, (16, 16, 20), 235)
    y = box_top - 32
    if who and not revealing_flashback:
        render.text(who, cx - IMG_W / 2 + 28, y, 19, NAME_COL, shadow=False)
        y -= 32
    for row in wrap(text[:shown()], 44):
        render.text(row, cx - IMG_W / 2 + 28, y, 19, TEXT_COL, shadow=False)
        y -= 30
    if fade_out_t == 0 and shown() >= len(text):
        render.text('클릭 · 스페이스', cx + IMG_W / 2 - 24, 40, 13, (150, 146, 138), 'right', shadow=False)
    render.text('Tab 건너뛰기', SCREEN_W - 20, SCREEN_H - 24, 12, (110, 108, 104), 'right', shadow=False)
    if fade_out_t > 0:
        if at_prologue_end():
            opacity = min(1.0, (PROLOGUE_END_FADE + PROLOGUE_END_HOLD - fade_out_t) / PROLOGUE_END_FADE)
        else:
            opacity = 1 - fade_out_t / FLASHBACK_FADE_OUT
        render.rect(0, 0, SCREEN_W, SCREEN_H, (0, 0, 0), 255 * opacity)
    elif fade_t > 0:
        duration = FLASHBACK_FADE_IN if revealing_flashback else FADE
        render.rect(0, 0, SCREEN_W, SCREEN_H, (0, 0, 0), 255 * fade_t / duration)
