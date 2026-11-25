"""Experiment-only image scaling/cropping with boxes mapped to original pixels."""
import math

import cv2
import numpy as np


METHODS = {"A": "Original", "B": "Bicubic 2x", "C": "Real-ESRGAN 2x",
           "D": "ROI crop + context", "E": "ROI crop + context + Real-ESRGAN 2x"}


def crop_bounds(polygon, width, height, margin=16):
    """Fixed, label-independent context around the bounding rectangle of the ROI."""
    xs, ys = zip(*polygon)
    return [max(0, math.floor(min(xs)*(width-1))-margin),
            max(0, math.floor(min(ys)*(height-1))-margin),
            min(width, math.ceil(max(xs)*(width-1))+margin+1),
            min(height, math.ceil(max(ys)*(height-1))+margin+1)]


def prepare_view(image, method, bounds, super_resolve=None):
    if method not in METHODS:
        raise ValueError(f"Unknown resolution experiment: {method}")
    height, width = image.shape[:2]
    x0, y0, x1, y1 = bounds if method in {"D", "E"} else [0, 0, width, height]
    cropped = image[y0:y1, x0:x1]
    if cropped.size == 0:
        raise ValueError("Crop must contain pixels")
    if method == "B":
        prepared = cv2.resize(cropped, (2*(x1-x0), 2*(y1-y0)), interpolation=cv2.INTER_CUBIC)
    elif method in {"C", "E"}:
        if super_resolve is None:
            raise ValueError("SR model is required")
        prepared = super_resolve(cropped)
        if prepared.shape[:2] != (2*(y1-y0), 2*(x1-x0)):
            raise ValueError("Expected exactly 2x SR output")
    else:
        prepared = np.ascontiguousarray(cropped)
    geometry = {"x0": x0, "y0": y0, "x1": x1, "y1": y1,
                "scale_x": prepared.shape[1]/(x1-x0), "scale_y": prepared.shape[0]/(y1-y0),
                "prepared_width": prepared.shape[1], "prepared_height": prepared.shape[0]}
    return prepared, geometry


def restore_boxes(detections, geometry):
    return [{**box, "xyxy": [value/(geometry["scale_x"] if i % 2 == 0 else geometry["scale_y"])
                             + (geometry["x0"] if i % 2 == 0 else geometry["y0"])
                             for i, value in enumerate(box["xyxy"])]} for box in detections]


def load_super_resolver(weights):
    import torch
    from spandrel import ImageModelDescriptor, ModelLoader

    descriptor = ModelLoader(device="cpu").load_from_file(weights).eval()
    if not isinstance(descriptor, ImageModelDescriptor) or descriptor.scale != 2:
        raise ValueError("Expected a single-image 2x super-resolution model")

    @torch.inference_mode()
    def resolve(image):
        rgb = np.ascontiguousarray(image[:, :, ::-1])
        tensor = torch.from_numpy(rgb).permute(2, 0, 1).unsqueeze(0).float().div_(255)
        result = descriptor(tensor).clamp_(0, 1).squeeze(0).permute(1, 2, 0).cpu().numpy()
        return np.ascontiguousarray(np.rint(result*255).astype(np.uint8)[:, :, ::-1])
    return resolve
