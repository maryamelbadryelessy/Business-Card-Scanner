from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional, Union

import cv2
import numpy as np
import pytesseract
from pytesseract import Output

ImageInput = Union[str, Path, bytes, bytearray, np.ndarray]


def configure_tesseract(executable_path: Optional[str] = None) -> None:
    if executable_path:
        pytesseract.pytesseract.tesseract_cmd = executable_path


def load_image(source: ImageInput) -> np.ndarray:
    if isinstance(source, (str, Path)):
        image = cv2.imread(str(source), cv2.IMREAD_COLOR)
    elif isinstance(source, (bytes, bytearray)):
        buffer = np.frombuffer(source, dtype=np.uint8)
        image = cv2.imdecode(buffer, cv2.IMREAD_COLOR)
    elif isinstance(source, np.ndarray):
        image = source.copy()
        if image.ndim == 2:
            image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        elif image.ndim == 3 and image.shape[2] == 4:
            image = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
    else:
        raise TypeError("source must be a file path, bytes, or an OpenCV image array")

    if image is None or image.size == 0:
        raise ValueError("Could not read the image. Please upload a valid image file.")
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("Expected a color image with 3 channels.")
    return image


def _deskew(binary_image: np.ndarray) -> np.ndarray:
    foreground = cv2.bitwise_not(binary_image)
    points = cv2.findNonZero(foreground)
    if points is None or len(points) < 10:
        return binary_image

    angle = cv2.minAreaRect(points)[-1]
    if angle > 45:
        angle -= 90
    elif angle < -45:
        angle += 90

    if abs(angle) < 0.5 or abs(angle) > 15:
        return binary_image

    height, width = binary_image.shape[:2]
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1.0)
    return cv2.warpAffine(
        binary_image, matrix, (width, height),
        flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
    )


def preprocess_image(
    source: ImageInput,
    scale: float = 2.0,
    use_deskew: bool = True
) -> Dict[str, np.ndarray]:
    image = load_image(source)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    if scale and scale > 1:
        gray = cv2.resize(
            gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC
        )

    denoised = cv2.fastNlMeansDenoising(gray, None, h=10, templateWindowSize=7,
                                        searchWindowSize=21)

    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)

    _, otsu = cv2.threshold(
        enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )
    adaptive = cv2.adaptiveThreshold(
        enhanced, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY, 31, 11
    )

    if use_deskew:
        otsu = _deskew(otsu)
        adaptive = _deskew(adaptive)

    return {
        "original_bgr": image,
        "gray": gray,
        "enhanced": enhanced,
        "otsu": otsu,
        "adaptive": adaptive,
    }


def _ocr_candidate(image: np.ndarray, lang: str, config: str) -> Dict[str, Any]:
    data = pytesseract.image_to_data(
        image, lang=lang, config=config, output_type=Output.DICT
    )
    line_words, confidences = {}, []
    fields = zip(
        data.get("text", []),
        data.get("conf", []),
        data.get("block_num", []),
        data.get("par_num", []),
        data.get("line_num", []),
    )
    for word, confidence, block_num, par_num, line_num in fields:
        word = word.strip()
        try:
            score = float(confidence)
        except (TypeError, ValueError):
            continue
        if word and score >= 0:
            line_key = (block_num, par_num, line_num)
            line_words.setdefault(line_key, []).append(word)
            confidences.append(score)

    text = "\n".join(" ".join(words) for words in line_words.values()).strip()
    mean_confidence = float(np.mean(confidences)) if confidences else 0.0
    return {"text": text, "confidence": round(mean_confidence, 2)}


def extract_text(
    source: ImageInput,
    lang: str = "eng",
    psm: int = 6,
    scale: float = 2.0,
    use_deskew: bool = True
) -> Dict[str, Any]:
    variants = preprocess_image(source, scale=scale, use_deskew=use_deskew)
    config = f"--oem 3 --psm {int(psm)}"

    candidates = {}
    for name in ("gray", "enhanced", "otsu", "adaptive"):
        for angle in (0, 90, 180, 270):
            base_image = variants[name]
            rotated = base_image if angle == 0 else np.rot90(
                base_image, k=angle // 90
            ).copy()
            key = f"{name}_rot{angle}"
            candidate = _ocr_candidate(rotated, lang=lang, config=config)
            candidate["rotation_degrees"] = angle
            candidate["variant"] = name
            candidates[key] = candidate

    selected_key = max(
        candidates,
        key=lambda key: candidates[key]["confidence"]
        * min(len(candidates[key]["text"]), 60)
    )
    selected = candidates[selected_key]
    selected_name = selected["variant"]
    selected_angle = selected["rotation_degrees"]
    selected_image = variants[selected_name]
    if selected_angle:
        selected_image = np.rot90(
            selected_image, k=selected_angle // 90
        ).copy()

    return {
        "raw_text": selected["text"],
        "confidence": selected["confidence"],
        "selected_variant": selected_name,
        "rotation_degrees": selected_angle,
        "processed_image": selected_image,
        "candidates": candidates,
        "variants": variants,
    }


def extract_text_from_path(
    image_path: Union[str, Path], lang: str = "eng"
) -> Dict[str, Any]:
    return extract_text(image_path, lang=lang)
