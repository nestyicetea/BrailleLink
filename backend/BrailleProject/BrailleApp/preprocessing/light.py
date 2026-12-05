import cv2
import numpy as np
from pathlib import Path
import argparse

EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}

PAPER_LEVEL = 140          # every image's paper ends up at this gray (0-255)
DETAIL_LEVELS = 60         # gray levels spanned by the strongest dot detail (99th percentile)
ILLUM_FRAC = 0.125         # lighting window as a fraction of image width
SCALE_MIN, SCALE_MAX = 60.0, 500.0   # limits on the contrast boost

SAT_DIFF = 25              # how much more saturated than the local paper a pixel must be (lower = removes more)
RED_DIFF = 18              # how much redder than the local paper a pixel must be (catches pale red pen cores)
VAL_MIN = 40               # ignore very dark pixels for the color tests (Braille dot cores)

# line (ridge) detector for thin dark strokes: pencil, dark pen, faint pen tails
RIDGE_SIGMA = 1.5          # smoothing before measuring curvature; about half the stroke width
RIDGE_LOW = 1.5            # weak line response (lower = catches fainter strokes, may catch more dot edges)
RIDGE_HIGH = 4.0           # strong line response; a weak line is kept only if it touches one of these
RIDGE_ISO = 0.5            # lines have curvature across the stroke much larger than along it. Dots do not
LINE_MIN_LEN = 25          # minimum length (pixels) of a line component
LINE_MAX_THICK = 8         # maximum thickness (pixels). Braille dots are round and filtered by RIDGE_ISO

MIN_AREA = 12              # ignore tiny specks smaller than this many pixels
CLOSE_K = 3                # closing kernel that joins small gaps along a stroke
INK_GROW = 4               # dilation iterations to cover the soft edge of the ink
INPAINT_RADIUS = 5         # how far the paper texture is borrowed to fill the removed ink


def estimate_illumination(L):
    """Smooth lighting map. Median ignores dots, text and thin ink lines, keeps only broad lighting."""
    h, w = L.shape
    sw = 256
    sh = max(8, int(round(h * sw / w)))
    small = cv2.resize(L, (sw, sh), interpolation=cv2.INTER_AREA)

    k = max(3, min(int(sw * ILLUM_FRAC), min(sw, sh)) | 1)
    bg = cv2.medianBlur(small, k).astype(np.float32)
    bg = cv2.GaussianBlur(bg, (0, 0), k / 4)
    bg = cv2.resize(bg, (w, h), interpolation=cv2.INTER_LINEAR)
    return np.maximum(bg, 1.0)


def ridge_mask(L):
    """Mask of thin dark lines. Uses the Hessian (second derivative) of the darkness map.
    A line curves strongly across its width and hardly along its length.
    A round dot curves strongly in every direction, so it is rejected."""
    bg = estimate_illumination(L)
    detail = bg - L.astype(np.float32)          # positive where darker than the paper
    g = cv2.GaussianBlur(detail, (0, 0), RIDGE_SIGMA)

    gxx = cv2.Sobel(g, cv2.CV_32F, 2, 0, ksize=3)
    gyy = cv2.Sobel(g, cv2.CV_32F, 0, 2, ksize=3)
    gxy = cv2.Sobel(g, cv2.CV_32F, 1, 1, ksize=3)

    tmp = np.sqrt((gxx - gyy) ** 2 + 4.0 * gxy ** 2)
    e1 = (gxx + gyy + tmp) / 2.0    # larger eigenvalue (along a dark line)
    e2 = (gxx + gyy - tmp) / 2.0    # smaller eigenvalue (across a dark line, negative)

    across = -e2                    # large and positive for a dark line
    along = np.abs(e1)

    line = (across > RIDGE_LOW) & (along < RIDGE_ISO * across)
    strong = line & (across > RIDGE_HIGH)

    # hysteresis: keep weak line pixels only if they connect to a strong one
    n, labels = cv2.connectedComponents(line.astype(np.uint8), connectivity=8)
    keep = np.zeros(n, dtype=bool)
    keep[np.unique(labels[strong])] = True
    keep[0] = False
    return keep[labels].astype(np.uint8) * 255


def keep_line_components(mask, min_len, max_thick):
    """Keep only components that are long and thin (strokes). Round dots and small blobs are dropped."""
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    out = np.zeros_like(mask)
    for c in contours:
        if len(c) < 5:
            continue
        (_, _), (w, h), _ = cv2.minAreaRect(c)
        long_side = max(w, h)
        short_side = max(min(w, h), 1.0)
        if long_side >= min_len and short_side <= max_thick:
            cv2.drawContours(out, [c], -1, 255, thickness=cv2.FILLED)
    return out


def ink_mask(img):
    """Mask of ink. Combines:
    1. saturation (colored ink)
    2. redness (pale red pen cores)
    3. ridge detector (dark pen or pencil lines, faint or broken)
    """
    b, g, r = cv2.split(img)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    s = hsv[:, :, 1]
    v = hsv[:, :, 2]
    L = lab[:, :, 0]

    not_dark = v > VAL_MIN

    # 1. saturation test
    s_blur = cv2.GaussianBlur(s, (3, 3), 0)
    s_bg = estimate_illumination(s)
    sat = ((s_blur.astype(np.float32) - s_bg) > SAT_DIFF) & not_dark

    # 2. redness test
    red_excess = np.clip(
        r.astype(np.float32) - 0.5 * (g.astype(np.float32) + b.astype(np.float32)),
        0, 255
    ).astype(np.uint8)
    red_blur = cv2.GaussianBlur(red_excess, (3, 3), 0)
    red_bg = estimate_illumination(red_excess)
    red = ((red_blur.astype(np.float32) - red_bg) > RED_DIFF) & not_dark

    # 3. ridge test for thin dark lines
    ridge = ridge_mask(L)
    ridge = keep_line_components(ridge, LINE_MIN_LEN, LINE_MAX_THICK)

    # combine
    mask = ((sat | red).astype(np.uint8) * 255)
    mask = cv2.bitwise_or(mask, ridge)

    # remove specks of noise
    small_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, small_k)

    # join small gaps along a stroke
    close_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (CLOSE_K, CLOSE_K))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close_k)

    # drop tiny components
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    keep = stats[:, cv2.CC_STAT_AREA] >= MIN_AREA
    keep[0] = False
    mask = keep[labels].astype(np.uint8) * 255

    # grow to cover soft edges of the ink
    grow_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.dilate(mask, grow_k, iterations=INK_GROW)
    return mask


def remove_ink(img, mask):
    """Fill the ink pixels with the surrounding paper. Everything outside the mask is untouched."""
    return cv2.inpaint(img, mask, INPAINT_RADIUS, cv2.INPAINT_TELEA)


def normalize(img):
    """Same lighting correction as light.py, applied after the ink is removed."""
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    L = lab[:, :, 0]

    bg = estimate_illumination(L)
    detail = np.log((L.astype(np.float32) + 1.0) / (bg + 1.0))   # 0 = paper, <0 shadow, >0 highlight

    spread = float(np.percentile(np.abs(detail), 99))
    scale = float(np.clip(DETAIL_LEVELS / max(spread, 1e-3), SCALE_MIN, SCALE_MAX))

    out = np.clip(PAPER_LEVEL + detail * scale, 0, 255).astype(np.uint8)
    return cv2.cvtColor(out, cv2.COLOR_GRAY2BGR)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, default=Path("geo_rec"))
    parser.add_argument("--output-dir", type=Path, default=Path("new_geo"))
    parser.add_argument("--save-masks", action="store_true",
                        help="also save the detected ink mask to output_dir/masks for tuning")
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    mask_dir = args.output_dir / "masks"
    if args.save_masks:
        mask_dir.mkdir(parents=True, exist_ok=True)

    files = [p for p in sorted(args.input_dir.iterdir()) if p.suffix.lower() in EXTS]
    if not files:
        raise FileNotFoundError(f"No images found in {args.input_dir}")

    for p in files:
        img = cv2.imread(str(p))
        if img is None:
            raise ValueError(f"Cannot read image: {p}")

        mask = ink_mask(img)
        clean = remove_ink(img, mask)
        result = normalize(clean)

        output_path = args.output_dir / p.name
        if not cv2.imwrite(str(output_path), result):
            raise OSError(f"Could not save image: {output_path}")

        if args.save_masks:
            cv2.imwrite(str(mask_dir / p.name), mask)

        print(f"Done: {p.name}")


if __name__ == "__main__":
    main()