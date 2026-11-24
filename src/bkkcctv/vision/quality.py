"""Measure original pixels within road ROIs; thresholds flag, never reject."""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image


def read_image(path):
    # Pillow handles Thai Windows paths and fully decodes before returning.
    with Image.open(path) as source:
        source.load()
        return np.asarray(source.convert("RGB"))[:, :, ::-1].copy()


def roi_contour(polygon, width, height):
    return np.asarray([(x * (width-1), y * (height-1)) for x, y in polygon], dtype=np.float32)


def measure(image, polygon):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    height, width = gray.shape
    contour = roi_contour(polygon, width, height)
    mask = np.zeros_like(gray)
    cv2.fillPoly(mask, [np.rint(contour).astype(np.int32)], 1)
    # Erode the selection, not the image, to exclude gradients across ROI borders.
    interior = cv2.erode(mask, np.ones((3, 3), dtype=np.uint8)).astype(bool)
    if not interior.any():
        raise ValueError("ROI is too small at this image resolution")
    pixels = gray[interior]
    laplacian = cv2.Laplacian(gray, cv2.CV_64F)
    metrics = {
        "width": width, "height": height,
        "brightness_mean": float(pixels.mean()), "contrast_std": float(pixels.std()),
        "blur_score": float(laplacian[interior].var()),
        "dark_ratio": float((pixels <= 10).mean()),
        "bright_ratio": float((pixels >= 245).mean()),
    }
    # Only an entirely uniform decoded frame is automatically blank.
    # Uniform road ROI alone is insufficient (it may be a real empty road).
    flat_frame = bool(np.all(image == image[0, 0]))
    return metrics, flat_frame


def quality_flags(metrics, thresholds):
    flags = []
    rules = [("blur_below", "blur_score", "blur", lambda a, b: a < b),
             ("dark_ratio_above", "dark_ratio", "dark", lambda a, b: a > b),
             ("bright_ratio_above", "bright_ratio", "bright", lambda a, b: a > b),
             ("contrast_below", "contrast_std", "low_contrast", lambda a, b: a < b)]
    for setting, metric, label, compare in rules:
        if setting in thresholds and compare(metrics[metric], thresholds[setting]):
            flags.append(label)
    return flags


def improve(image, method="none", gamma=0.8, clip_limit=2.0):
    """Preserve dimensions/geometry. Gamma uses output = input ** gamma."""
    if method == "none":
        return image
    if method == "gamma":
        lut = np.rint(255 * (np.arange(256) / 255.0) ** gamma).astype(np.uint8)
        return cv2.LUT(image, lut)
    if method == "clahe":
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        lab[:, :, 0] = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(8, 8)).apply(lab[:, :, 0])
        return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    raise ValueError(f"Unknown preprocessing method: {method}")
