import random

from PIL import Image, ImageDraw

from jump_nostalgia.dedupe import cluster_hashes, dhash, hamming, metadata_bursts
from jump_shared import fixtures as fx


def _scene(seed: int, shift: int = 0, noise: int = 0) -> Image.Image:
    rnd = random.Random(seed)
    img = Image.new("RGB", (320, 240), (30, 40, 60))
    d = ImageDraw.Draw(img)
    for _ in range(12):
        x, y = rnd.randint(0, 280), rnd.randint(0, 200)
        d.ellipse((x + shift, y, x + shift + rnd.randint(20, 80), y + rnd.randint(20, 80)),
                  fill=(rnd.randint(0, 255), rnd.randint(0, 255), rnd.randint(0, 255)))
    if noise:
        px = img.load()
        nr = random.Random(seed + 99)
        for _ in range(noise):
            px[nr.randint(0, 319), nr.randint(0, 239)] = (255, 255, 255)
    return img


def test_near_identical_images_cluster_and_different_ones_do_not():
    a = _scene(1)
    b = _scene(1, shift=2, noise=150)            # same scene, slightly moved + noisy
    c = _scene(1).resize((160, 120)).resize((320, 240))  # recompressed/resized copy
    d = _scene(7)                                 # different scene
    h = {"a": dhash(a), "b": dhash(b), "c": dhash(c), "d": dhash(d)}
    assert hamming(h["a"], h["b"]) <= 6 and hamming(h["a"], h["c"]) <= 6
    assert hamming(h["a"], h["d"]) > 6
    assert cluster_hashes(h) == [["a", "b", "c"]]


def test_metadata_bursts_group_same_moment_only():
    media = fx.completed_trip().media
    assert metadata_bursts(media) == [["med_12", "med_13"]]
