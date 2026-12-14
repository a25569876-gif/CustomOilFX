"""Screen one registered triplet. ROI labels: 1 peak, 2 surround, 3 negative."""
import argparse
import json

import numpy as np
from PIL import Image
from scipy.ndimage import label


def measure(before, candidate, after, regions):
    frames = np.asarray([before, candidate, after], dtype=float)
    if frames.ndim != 3 or frames.shape[1:] != regions.shape:
        raise ValueError("Use identically registered 2D images")
    if not np.isfinite(frames).all() or frames.min() < 0 or frames.max() > 255:
        raise ValueError("Expected finite 8-bit luminance")
    peak, surround, outside = (regions == i for i in (1, 2, 3))
    if min(peak.sum(), surround.sum(), outside.sum()) < 100:
        raise ValueError("Each ROI needs at least 100 pixels")

    first, sample, last = frames
    baseline = (first + last) / 2
    drift = np.abs(first - last)
    delta = sample - baseline
    local = float(np.median(delta[surround]))
    residual = delta - local
    noise = float(np.percentile(drift[peak | surround | outside], 99))
    threshold = max(5.0, 2 * noise)
    components, count = label(peak & (residual > threshold) & (delta > threshold))
    area = int(np.bincount(components.ravel())[1:].max()) if count else 0
    gain = float(np.percentile(residual[peak], 95))
    prominence = gain - float(np.median(residual[peak]))
    leak = float(np.percentile(np.abs(delta[outside]), 99))
    clipped = float(np.mean(sample[peak] >= 254))

    def contrast(frame):
        return float(np.percentile(frame[peak], 95) - np.median(frame[surround]))

    contrast_gain = contrast(sample) - contrast(baseline)
    if noise > 3:
        result = "BLOCKED"
    elif (gain > threshold and prominence > threshold and contrast_gain > threshold
          and abs(local) <= 3
          and area >= max(9, peak.sum() * 0.02) and leak <= 3 and clipped <= 0.01):
        result = "SIGNAL"
    else:
        result = "REJECT"
    return dict(result=result, off_drift_p99=noise, threshold=threshold,
                base_shift=local, peak_gain_p95=gain, prominence=prominence,
                contrast_gain=contrast_gain,
                connected_pixels=area, outside_p99=leak, clipped_fraction=clipped)


def luminance(path):
    with Image.open(path) as image:
        if image.mode not in ("RGB", "L") or image.format != "PNG":
            raise ValueError("Expected RGB or grayscale 8-bit PNG")
        return np.asarray(image.convert("RGB")) @ [0.2126, 0.7152, 0.0722]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames", nargs=3, help="O, candidate, O-prime PNGs")
    parser.add_argument("regions", help="Registered grayscale label PNG")
    args = parser.parse_args()
    with Image.open(args.regions) as image:
        if image.mode != "L" or image.format != "PNG":
            parser.error("Expected grayscale ROI PNG")
        report = measure(*(luminance(path) for path in args.frames), np.asarray(image))
    print(json.dumps(report, indent=2))
