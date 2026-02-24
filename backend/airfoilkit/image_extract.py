"""Extract airfoil outlines from plot images."""

from __future__ import annotations

import math
from typing import List, Sequence, Tuple

import cv2
import numpy as np

from .features import cosine_spacing

Point = Tuple[float, float]


def _decode_image(image_bytes: bytes) -> np.ndarray:
    data = np.frombuffer(image_bytes, dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Could not decode image data.")
    return image


def _remove_long_lines(mask: np.ndarray) -> np.ndarray:
    edges = cv2.Canny(mask, 60, 140, apertureSize=3)
    height, width = mask.shape[:2]
    min_len = int(max(width, height) * 0.6)
    lines = cv2.HoughLinesP(edges, 1.0, np.pi / 180.0, threshold=120, minLineLength=min_len, maxLineGap=8)
    if lines is None:
        return mask
    cleaned = mask.copy()
    for x1, y1, x2, y2 in lines[:, 0]:
        length = math.hypot(x2 - x1, y2 - y1)
        if length >= min_len:
            cv2.line(cleaned, (x1, y1), (x2, y2), 0, thickness=3)
    return cleaned


def extract_outline_from_plot(image_bytes: bytes) -> np.ndarray:
    image = _decode_image(image_bytes)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)

    mean_intensity = float(np.mean(blurred))
    thresh_flag = cv2.THRESH_BINARY_INV if mean_intensity > 127.0 else cv2.THRESH_BINARY
    _, binary = cv2.threshold(blurred, 0, 255, thresh_flag | cv2.THRESH_OTSU)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    cleaned = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)
    cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, kernel, iterations=2)
    cleaned = _remove_long_lines(cleaned)

    contours, _ = cv2.findContours(cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        raise ValueError("No suitable contour found.")

    best = None
    best_score = -1.0
    for contour in contours:
        if contour.shape[0] < 20:
            continue
        area = cv2.contourArea(contour)
        if area <= 0.0:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        if w == 0 or h == 0:
            continue
        aspect = w / h
        aspect_score = aspect if aspect >= 1.0 else 1.0 / aspect
        score = area * min(5.0, aspect_score)
        if score > best_score:
            best_score = score
            best = contour

    if best is None:
        raise ValueError("No suitable contour found.")

    contour_pts = best.reshape(-1, 2).astype(np.float64)
    return contour_pts


def normalize_contour_to_unit_chord(contour: np.ndarray) -> np.ndarray:
    pts = np.asarray(contour, dtype=float)
    if pts.ndim != 2 or pts.shape[0] < 3:
        raise ValueError("Contour must have at least 3 points.")

    mean = np.mean(pts, axis=0)
    centered = pts - mean
    cov = np.cov(centered.T)
    eigvals, eigvecs = np.linalg.eigh(cov)
    principal = eigvecs[:, int(np.argmax(eigvals))]
    angle = math.atan2(principal[1], principal[0])
    cos_a = math.cos(-angle)
    sin_a = math.sin(-angle)
    rotation = np.array([[cos_a, -sin_a], [sin_a, cos_a]])
    rotated = centered @ rotation.T

    min_x = float(np.min(rotated[:, 0]))
    max_x = float(np.max(rotated[:, 0]))
    le_mask = rotated[:, 0] <= min_x + 1e-3 * max(1.0, max_x - min_x)
    te_mask = rotated[:, 0] >= max_x - 1e-3 * max(1.0, max_x - min_x)
    if np.any(le_mask) and np.any(te_mask):
        le_point = np.mean(rotated[le_mask], axis=0)
        te_point = np.mean(rotated[te_mask], axis=0)
        chord_angle = math.atan2(te_point[1] - le_point[1], te_point[0] - le_point[0])
        cos_b = math.cos(-chord_angle)
        sin_b = math.sin(-chord_angle)
        align = np.array([[cos_b, -sin_b], [sin_b, cos_b]])
        rotated = rotated @ align.T

    min_x = float(np.min(rotated[:, 0]))
    max_x = float(np.max(rotated[:, 0]))
    chord = max_x - min_x
    if chord <= 0.0:
        raise ValueError("Invalid chord length after alignment.")

    rotated[:, 0] = (rotated[:, 0] - min_x) / chord
    rotated[:, 1] = rotated[:, 1] / chord

    max_x_norm = float(np.max(rotated[:, 0]))
    te_mask = rotated[:, 0] >= max_x_norm - 1e-3
    if np.any(te_mask):
        te_y = float(np.mean(rotated[te_mask, 1]))
    else:
        te_y = float(np.mean(rotated[:, 1]))
    rotated[:, 1] -= te_y

    return rotated


def _close_contour(points: Sequence[Point]) -> List[Point]:
    pts = list(points)
    if not pts:
        return pts
    first = pts[0]
    last = pts[-1]
    if math.hypot(first[0] - last[0], first[1] - last[1]) > 1e-9:
        pts.append(first)
    return pts


def _segment_intersections(p1: Point, p2: Point, x_value: float, tol: float = 1e-9) -> List[float]:
    x1, y1 = p1
    x2, y2 = p2
    if abs(x2 - x1) < tol:
        if abs(x_value - x1) < tol:
            return [y1, y2]
        return []
    if (x_value - x1) * (x_value - x2) > 0:
        return []
    t = (x_value - x1) / (x2 - x1)
    if t < -tol or t > 1.0 + tol:
        return []
    y = y1 + t * (y2 - y1)
    return [y]


def reconstruct_surfaces(contour_unit: np.ndarray, n: int = 200) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    pts = [(float(x), float(y)) for x, y in np.asarray(contour_unit, dtype=float)]
    pts = _close_contour(pts)
    if len(pts) < 4:
        raise ValueError("Contour too small to reconstruct surfaces.")

    x_grid = cosine_spacing(int(n))
    y_upper = np.full(len(x_grid), np.nan, dtype=float)
    y_lower = np.full(len(x_grid), np.nan, dtype=float)

    for i, x_value in enumerate(x_grid):
        intersections: List[float] = []
        for j in range(len(pts) - 1):
            intersections.extend(_segment_intersections(pts[j], pts[j + 1], float(x_value)))
        if len(intersections) >= 2:
            y_upper[i] = max(intersections)
            y_lower[i] = min(intersections)

    valid = ~np.isnan(y_upper) & ~np.isnan(y_lower)
    if int(np.sum(valid)) < int(0.8 * len(x_grid)):
        raise ValueError("Could not reconstruct surfaces (image too noisy / plot too thick / gridlines).")

    idx = np.arange(len(x_grid))
    y_upper[~valid] = np.interp(idx[~valid], idx[valid], y_upper[valid])
    y_lower[~valid] = np.interp(idx[~valid], idx[valid], y_lower[valid])

    camber_mean = float(np.mean(0.5 * (y_upper + y_lower)))
    if camber_mean < 0.0:
        y_upper, y_lower = -y_lower, -y_upper

    thickness = y_upper - y_lower
    max_idx = int(np.argmax(thickness))
    if x_grid[max_idx] > 0.55:
        y_upper = y_upper[::-1]
        y_lower = y_lower[::-1]

    return x_grid, y_upper, x_grid.copy(), y_lower


def selig_points_from_surfaces(
    x_upper: Sequence[float],
    y_upper: Sequence[float],
    x_lower: Sequence[float],
    y_lower: Sequence[float],
) -> List[Point]:
    upper = list(zip(x_upper, y_upper))
    lower = list(zip(x_lower, y_lower))
    upper = list(reversed(upper))
    if upper and lower:
        dx = upper[-1][0] - lower[0][0]
        dy = upper[-1][1] - lower[0][1]
        if math.hypot(dx, dy) < 1e-9:
            lower = lower[1:]
    return upper + lower
