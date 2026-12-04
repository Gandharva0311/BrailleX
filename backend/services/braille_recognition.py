"""Dedicated OpenCV Braille dot-matrix image recognition pipeline.

Note: Standard Tesseract OCR cannot reliably recognize embossed or printed Braille dots.
This module implements a dedicated computer-vision pipeline:
1. Optional crop & rotation
2. Grayscale conversion & median/Gaussian noise reduction
3. Adaptive thresholding & polarity normalization (dark dots on light background)
4. Contour circularity & area filtering to isolate Braille dots
5. Row/column pitch estimation & 2x3 six-dot cell clustering
6. Unicode Braille reconstruction, per-cell confidence scoring, and English decoding
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from PIL import Image

from backend.services.braille_decoder import decode_braille_to_english
from backend.services.braille_tables import dots_to_braille


def _detect_candidate_dots(binary_inv: np.ndarray) -> list[tuple[float, float, float]]:
    """Find circular dot candidates (cx, cy, radius) from an inverted binary image (dots=255)."""
    contours, _ = cv2.findContours(binary_inv, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    raw = []
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < 9.0:
            continue
        perim = cv2.arcLength(cnt, True)
        if perim <= 0:
            continue
        circularity = (4.0 * math.pi * area) / (perim * perim)
        if circularity < 0.40:
            continue
        x, y, w, h = cv2.boundingRect(cnt)
        aspect = w / float(h) if h > 0 else 0
        if aspect < 0.5 or aspect > 2.0:
            continue
        m = cv2.moments(cnt)
        if m["m00"] <= 0:
            continue
        cx = m["m10"] / m["m00"]
        cy = m["m01"] / m["m00"]
        radius = math.sqrt(area / math.pi)
        raw.append((cx, cy, radius, area))

    if not raw:
        return []

    areas = np.array([r[3] for r in raw], dtype=float)
    med_area = float(np.median(areas))
    # Keep dots within [0.35x, 2.6x] of median dot area to filter noise and large artifacts
    filtered = [
        (cx, cy, rad)
        for cx, cy, rad, area in raw
        if 0.35 * med_area <= area <= 2.6 * med_area
    ]
    return filtered


def _cluster_1d(values: list[float], tol: float) -> list[list[float]]:
    """Group sorted 1D coordinates where consecutive gaps <= tol."""
    if not values:
        return []
    sorted_vals = sorted(values)
    clusters: list[list[float]] = [[sorted_vals[0]]]
    for v in sorted_vals[1:]:
        if v - clusters[-1][-1] <= tol:
            clusters[-1].append(v)
        else:
            clusters.append([v])
    return clusters


def recognize_braille_image(
    image_path: Path,
    rotate_deg: int = 0,
    crop_box: Optional[tuple[int, int, int, int]] = None,
    denoise: bool = True,
    threshold_block: int = 31,
) -> dict:
    """Detect Braille dot cells from an uploaded image and convert to Unicode Braille & English."""
    pil_img = Image.open(image_path).convert("RGB")

    if crop_box and all(v >= 0 for v in crop_box):
        x, y, w, h = crop_box
        if w > 10 and h > 10:
            pil_img = pil_img.crop((x, y, min(pil_img.width, x + w), min(pil_img.height, y + h)))

    if rotate_deg in (90, 180, 270):
        pil_img = pil_img.rotate(-rotate_deg, expand=True)

    rgb = np.array(pil_img)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    if denoise:
        gray = cv2.GaussianBlur(gray, (5, 5), 0)

    blk = threshold_block if threshold_block % 2 == 1 and threshold_block >= 11 else 31
    # Dark dots on light background -> THRESH_BINARY_INV
    bin_dark = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, blk, 8
    )
    # Also try Otsu for clean scans/diagrams
    _, otsu_dark = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    # Light dots on dark background fallback
    _, otsu_light = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    candidates_list = []
    for mask in (
        cv2.morphologyEx(otsu_dark, cv2.MORPH_OPEN, kernel),
        cv2.morphologyEx(bin_dark, cv2.MORPH_OPEN, kernel),
        cv2.morphologyEx(otsu_light, cv2.MORPH_OPEN, kernel),
    ):
        dots = _detect_candidate_dots(mask)
        candidates_list.append(dots)

    # Choose the thresholding candidate yielding the cleanest non-empty dot set (prefer Otsu dark if close)
    dots = candidates_list[0]
    if len(candidates_list[1]) > len(dots) * 1.15:
        dots = candidates_list[1]
    if len(dots) < 2 and len(candidates_list[2]) > len(dots):
        dots = candidates_list[2]

    if not dots:
        return {
            "status": "no_dots_detected",
            "braille_output": "",
            "english_text": "",
            "confidence_score": 0.0,
            "dot_count": 0,
            "cells": [],
            "message": "No Braille dots were detected. Try adjusting crop, rotation, or lighting contrast.",
        }

    med_radius = float(np.median([d[2] for d in dots]))
    row_tol = max(3.0, med_radius * 1.1)

    # Cluster y-coordinates into horizontal dot-rows
    y_clusters = _cluster_1d([d[1] for d in dots], tol=row_tol)
    row_centers = [float(np.mean(c)) for c in y_clusters]

    # Estimate intra-cell vertical dot pitch from consecutive row gaps
    row_gaps = [row_centers[i + 1] - row_centers[i] for i in range(len(row_centers) - 1)]
    positive_gaps = [g for g in row_gaps if g > med_radius * 1.5]
    if positive_gaps:
        # Smallest cluster of positive gaps corresponds to intra-cell vertical dot pitch (dy)
        min_gap = min(positive_gaps)
        intra_y_candidates = [g for g in positive_gaps if g <= min_gap * 1.45]
        dy = float(np.median(intra_y_candidates))
    else:
        dy = med_radius * 4.5

    # Estimate intra-cell horizontal dot pitch (dx ≈ dy in standard Braille)
    x_clusters = _cluster_1d([d[0] for d in dots], tol=row_tol)
    col_centers = [float(np.mean(c)) for c in x_clusters]
    col_gaps = [col_centers[i + 1] - col_centers[i] for i in range(len(col_centers) - 1)]
    pos_col_gaps = [g for g in col_gaps if g > med_radius * 1.5]
    if pos_col_gaps:
        min_xgap = min(pos_col_gaps)
        intra_x_candidates = [g for g in pos_col_gaps if g <= min_xgap * 1.35]
        dx = float(np.median(intra_x_candidates))
        # Guard against single-column-only text where min_xgap is actually inter-cell pitch
        if dx > dy * 1.65:
            dx = dy
    else:
        dx = dy

    # Group dot-rows into Braille text lines (each text line spans ~2 * dy vertically)
    line_bands: list[list[float]] = [[row_centers[0]]]
    for yc in row_centers[1:]:
        if yc - line_bands[-1][0] <= dy * 2.45:
            line_bands[-1].append(yc)
        else:
            line_bands.append([yc])

    all_cells: list[dict] = []
    braille_lines: list[str] = []
    confidences: list[float] = []

    for band in line_bands:
        band_top = min(band)
        band_bottom = max(band)
        line_dots = [
            d for d in dots if (band_top - row_tol) <= d[1] <= (band_bottom + row_tol)
        ]
        if not line_dots:
            continue

        # Sort dots left-to-right and cluster into x-columns
        line_x_clusters = _cluster_1d([d[0] for d in line_dots], tol=max(3.0, dx * 0.35))
        line_col_xs = [float(np.mean(c)) for c in line_x_clusters]

        # Group line_col_xs into cells: columns within 1.38 * dx belong to the same 2-col cell
        # unless a column already paired with the previous one.
        cell_col_groups: list[list[float]] = []
        i = 0
        while i < len(line_col_xs):
            x0 = line_col_xs[i]
            if i + 1 < len(line_col_xs) and (line_col_xs[i + 1] - x0) <= dx * 1.42:
                cell_col_groups.append([x0, line_col_xs[i + 1]])
                i += 2
            else:
                cell_col_groups.append([x0])
                i += 1

        # Determine standard cell advance along x for space detection
        cell_centers_x = [float(np.mean(g)) for g in cell_col_groups]
        if len(cell_centers_x) >= 2:
            steps = [cell_centers_x[k + 1] - cell_centers_x[k] for k in range(len(cell_centers_x) - 1)]
            base_step = float(np.percentile(steps, 25))
        else:
            base_step = dx * 2.4

        line_chars: list[str] = []
        prev_right_x: Optional[float] = None

        for grp in cell_col_groups:
            x_left = grp[0]
            if prev_right_x is not None:
                gap_between_cells = x_left - prev_right_x
                # Insert space if gap is noticeably larger than standard inter-cell gap
                if gap_between_cells > max(dx * 2.4, base_step * 1.35):
                    line_chars.append(" ")
                    all_cells.append({
                        "braille": " ",
                        "dots": [],
                        "confidence": 0.95,
                        "uncertain": False,
                        "is_space": True,
                    })

            # Collect dots belonging to this cell
            cell_x_min = grp[0] - dx * 0.4
            cell_x_max = grp[-1] + dx * 0.4
            cell_dots = [d for d in line_dots if cell_x_min <= d[0] <= cell_x_max]

            detected_dots: set[int] = set()
            dot_errors: list[float] = []

            for cx, cy, _ in cell_dots:
                # Determine column (0 = left dots 1-3, 1 = right dots 4-6)
                if len(grp) == 2:
                    col = 0 if abs(cx - grp[0]) <= abs(cx - grp[1]) else 1
                    col_err = abs(cx - grp[col]) / max(dx, 1.0)
                else:
                    # Single active column in this cell: default left unless offset matches right
                    col = 0
                    col_err = abs(cx - grp[0]) / max(dx, 1.0)

                # Determine row (0, 1, or 2) relative to band_top and dy
                rel_row = round((cy - band_top) / max(dy, 1.0))
                rel_row = max(0, min(2, rel_row))
                expected_y = band_top + rel_row * dy
                row_err = abs(cy - expected_y) / max(dy, 1.0)

                dot_num = (col * 3) + rel_row + 1
                detected_dots.add(dot_num)
                dot_errors.append(min(1.0, math.hypot(col_err, row_err)))

            dot_list = sorted(detected_dots)
            cell_char = dots_to_braille(dot_list)
            avg_err = sum(dot_errors) / len(dot_errors) if dot_errors else 0.5
            cell_conf = round(max(0.15, min(0.99, 1.0 - avg_err * 0.85)), 3)
            uncertain = cell_conf < 0.72

            line_chars.append(cell_char)
            confidences.append(cell_conf)
            all_cells.append({
                "braille": cell_char,
                "dots": dot_list,
                "confidence": cell_conf,
                "uncertain": uncertain,
                "is_space": False,
            })
            prev_right_x = grp[-1]

        braille_lines.append("".join(line_chars))

    braille_text = "\n".join(braille_lines)
    decoded = decode_braille_to_english(braille_text)
    overall_conf = round((sum(confidences) / len(confidences)) * 100.0, 2) if confidences else 0.0

    return {
        "status": "completed",
        "braille_output": braille_text,
        "english_text": decoded.text,
        "confidence_score": overall_conf,
        "dot_count": len(dots),
        "cells": all_cells,
        "unsupported_cells": decoded.unsupported_cells,
        "message": f"Detected {len(dots)} Braille dots across {sum(1 for c in all_cells if not c['is_space'])} cells.",
    }
