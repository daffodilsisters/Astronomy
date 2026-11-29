"""
Daffodil Sisters processing pipeline (version 0: skeleton).

Takes a stacked FITS file from the Seestar and produces a web-ready JPEG.
Target workflow, built up step by step over time:
    background -> deconvolution -> stretch -> denoise -> star/starless split
    -> recombine -> color grade -> export (metadata stripped)

Usage:
    python pipeline/process.py path/to/Stacked.fit media/2026-12-14-orion.jpg
    python pipeline/process.py in.fit out.jpg --no-deconv --strength 0.3
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from astropy.io import fits
from PIL import Image
from scipy import ndimage
from skimage import restoration


# ---------- 1. Load ----------
def load_fits(path):
    """Return float32 image in 0..1, shape (H, W, 3)."""
    data = fits.getdata(path).astype(np.float32)
    if data.ndim == 2:                      # mono -> gray RGB
        data = np.stack([data] * 3, axis=-1)
    elif data.shape[0] == 3:                # Seestar stacks are (3, H, W)
        data = np.moveaxis(data, 0, -1)
    lo, hi = np.percentile(data, [0.01, 99.99])
    return np.clip((data - lo) / (hi - lo + 1e-9), 0, 1)


# ---------- 2. Background / gradient removal ----------
def remove_background(img, scale=8):
    """Model the sky glow (e.g. Burlington to the north) with a heavily smoothed
    copy and subtract it, keeping a small pedestal so the sky isn't pure black."""
    out = np.empty_like(img)
    for c in range(3):
        small = img[::scale, ::scale, c]
        bg = ndimage.median_filter(small, size=25)
        bg = ndimage.zoom(bg, (img.shape[0] / bg.shape[0], img.shape[1] / bg.shape[1]), order=1)
        out[..., c] = img[..., c] - bg[: img.shape[0], : img.shape[1]]
    out -= np.percentile(out, 1)
    return np.clip(out + 0.02, 0, 1)


# ---------- 3. Deconvolution (sharpening) ----------
def deconvolve(img, sigma=1.2, iterations=10):
    """Light Richardson-Lucy pass with a Gaussian star shape. Kept gentle on
    purpose: too many iterations makes dark rings around stars."""
    size = int(sigma * 6) | 1
    y, x = np.mgrid[-size // 2 + 1 : size // 2 + 1, -size // 2 + 1 : size // 2 + 1]
    psf = np.exp(-(x**2 + y**2) / (2 * sigma**2))
    psf /= psf.sum()
    return np.stack(
        [restoration.richardson_lucy(img[..., c], psf, num_iter=iterations) for c in range(3)],
        axis=-1,
    )


# ---------- 4. Stretch ----------
def stretch(img, target_bg=0.15):
    """Auto-stretch: brighten faint detail so the sky background lands near
    target_bg. Channels are stretched together to keep star colors honest."""
    med = np.median(img)
    m = med * (target_bg - 1) / (2 * target_bg * med - target_bg - med)   # midtone balance
    return ((m - 1) * img) / ((2 * m - 1) * img - m)


# ---------- 5. Denoise ----------
def denoise(img, strength=0.5):
    # noise estimate from neighbor-pixel differences (robust to stars and nebula)
    sigma = float(np.median(np.abs(np.diff(img, axis=1))) / 0.6745 / np.sqrt(2))
    return restoration.denoise_nl_means(
        img, h=0.8 * sigma * (0.5 + strength), sigma=sigma,
        patch_size=5, patch_distance=6, channel_axis=-1, fast_mode=True,
    )


# ---------- 6. Star / starless split ----------
def split_stars(img):
    """Uses StarNet2 if it's installed (free download, starnetastro.com).
    Returns (starless, stars) or (None, None) to skip this step."""
    exe = shutil.which("starnet2") or shutil.which("starnet++")
    if not exe:
        print("  StarNet not found, skipping star split for now.")
        return None, None
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "in.tif", Path(tmp) / "out.tif"
        Image.fromarray((img * 255).astype(np.uint8)).save(src)
        subprocess.run([exe, "-i", str(src), "-o", str(dst)], check=True)
        starless = np.asarray(Image.open(dst)).astype(np.float32) / 255
    stars = np.clip(img - starless, 0, 1)
    return starless, stars


# ---------- 7. Recombine + color grade ----------
def grade(img, saturation=1.3):
    gray = img.mean(axis=-1, keepdims=True)
    return np.clip(gray + (img - gray) * saturation, 0, 1)


def recombine(starless, stars, star_strength=0.8):
    # "screen" blend: stars sit on top without blowing out the nebula
    return 1 - (1 - starless) * (1 - stars * star_strength)


# ---------- 8. Export ----------
def export_jpeg(img, path, max_width=2400):
    """Saves a fresh image with no EXIF/GPS metadata at all."""
    pil = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    if pil.width > max_width:
        pil = pil.resize((max_width, round(pil.height * max_width / pil.width)), Image.LANCZOS)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    pil.save(path, "JPEG", quality=90, optimize=True)


def main():
    p = argparse.ArgumentParser(description="Process a Seestar stack for the Daffodil Sisters journal.")
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--no-deconv", action="store_true", help="skip sharpening")
    p.add_argument("--strength", type=float, default=0.5, help="denoise strength, 0 to 1")
    p.add_argument("--saturation", type=float, default=1.3)
    a = p.parse_args()

    print("1/6 loading");        img = load_fits(a.input)
    print("2/6 background");     img = remove_background(img)
    if not a.no_deconv:
        print("3/6 deconvolution"); img = deconvolve(img)
    print("4/6 stretch");        img = stretch(img)
    print("5/6 denoise");        img = denoise(img, a.strength)
    starless, stars = split_stars(img)
    if starless is not None:
        img = recombine(grade(starless, a.saturation), stars)
    else:
        img = grade(img, a.saturation)
    print("6/6 export");         export_jpeg(img, a.output)
    print(f"done -> {a.output}")


if __name__ == "__main__":
    sys.exit(main())
