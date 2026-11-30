"""PixelLab 정면·옆면과 손을 무는 프레임을 변신용 스프라이트 시트로 합친다."""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BOSS = ROOT / 'resource' / 'boss'
SOURCE = BOSS / 'colossal_soldier_src'
CELL = (144, 160)
FEET = 155


def aligned(path):
    frame = Image.open(path).convert('RGBA')
    if frame.size != CELL:
        raise ValueError(f'{path.name} 그림 크기가 {CELL}과 다릅니다.')
    bounds = frame.getbbox()
    if bounds is None:
        raise ValueError(f'{path.name} 그림이 비어 있습니다.')
    cell = Image.new('RGBA', CELL)
    cell.alpha_composite(frame, (0, FEET - bounds[3]))
    return cell


def main():
    bite = sorted(SOURCE.glob('bite_*.png'))
    if not bite:
        raise FileNotFoundError('PixelLab에서 생성한 손 무는 프레임이 필요합니다.')
    frames = [SOURCE / 'front.png', SOURCE / 'side.png', *bite]
    sheet = Image.new('RGBA', (len(frames) * CELL[0], CELL[1]))
    for column, path in enumerate(frames):
        sheet.alpha_composite(aligned(path), (column * CELL[0], 0))
    sheet.save(BOSS / 'colossal_soldier.png')


if __name__ == '__main__':
    main()
