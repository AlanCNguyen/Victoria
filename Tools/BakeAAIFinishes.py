"""Create seamless AAI surface masks outside Unreal (NumPy and Pillow)."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


SIZE = 1024
OUTPUT = Path(__file__).resolve().parents[1]/'Saved'


def bake(polymer):
    rng = np.random.default_rng(1954 if polymer else 1989)
    x = np.fft.rfftfreq(SIZE)[None, :]
    y = np.fft.fftfreq(SIZE)[:, None]

    def noise(width, height):
        spectrum = np.fft.rfft2(rng.standard_normal((SIZE, SIZE)))
        field = np.fft.irfft2(spectrum*np.exp(-19.74*((x*width)**2+(y*height)**2)))
        return (field-field.mean())/field.std()

    # Molded pebbles vs. fine lengthwise tooling. Low frequencies carry
    # through the camera's mip levels even after individual pits disappear.
    if polymer:
        relief = np.tanh(.85*noise(1.45,1.45))*.29 + .065*noise(.4,.4)
    else:
        relief = .105*noise(.55,.55) + .095*noise(9,.55) + .052*noise(40,1.4)
    rub = .13*noise(65,42) + .088*noise(13,7) + .046*noise(2,2)
    finish = .12*noise(24,29) + .075*noise(5,4) + .052*noise(.85,.85)
    scratches = Image.new('L',(SIZE,SIZE))
    draw = ImageDraw.Draw(scratches)
    for _ in range(90 if polymer else 170):
        cx,cy = rng.uniform(0,SIZE,2)
        angle = rng.normal(0,.36) if rng.random()<.7 else rng.uniform(0,np.pi)
        for _ in range(rng.integers(1,5)):
            a,b = rng.normal((cx,cy),(6,4))
            theta = angle+rng.normal(0,.055)
            length = min(128,4+rng.exponential(22))
            dx,dy = length*np.cos(theta),length*np.sin(theta)
            intensity = int(rng.uniform(65,255))
            for i in (-SIZE,0,SIZE):
                for j in (-SIZE,0,SIZE):
                    draw.line((a+i,b+j,a+i+dx,b+j+dy),intensity,1)
    score = np.array(scratches.filter(ImageFilter.GaussianBlur(.58)))/255
    masks = np.stack((.5+relief,.5+rub,score,.5+finish),axis=2)
    name = 'Polymer' if polymer else 'Metal'
    Image.fromarray(np.uint8(255*np.clip(masks,0,1))).save(OUTPUT/f'T_AAI_{name}Finish.png')


if __name__ == '__main__':
    bake(True)
    bake(False)
