"""Authorized local frame intake: gap/duplicate detection, fixed-scale strips, auto search logging."""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .store import ProjectStore, write_json_atomic

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}
MAX_EXPECTED_RANGE = 10000


def _md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _extract_frame_num(name: str) -> int | None:
    m = re.search(r"(?:^|[^0-9])(?:i|img|frame|p)?(\d+)(?:\.[^.]+)?$", name, re.IGNORECASE)
    return int(m.group(1)) if m else None


def _compress_int_ranges(nums: list[int]) -> str:
    """Format sorted integers as exact contiguous ranges (e.g. [201, 202, 204] -> '201-202,204')."""
    if not nums:
        return ""
    ranges: list[str] = []
    start = prev = nums[0]
    for n in nums[1:]:
        if n == prev + 1:
            prev = n
        else:
            ranges.append(f"{start}-{prev}" if start != prev else str(start))
            start = prev = n
    ranges.append(f"{start}-{prev}" if start != prev else str(start))
    return ",".join(ranges)


def intake_frames(
    store: ProjectStore,
    input_dir: Path,
    *,
    source_id: str,
    line: str,
    question: str,
    actor: str = "fetcher",
    expected_start: int | None = None,
    expected_end: int | None = None,
    make_strips: bool = False,
    strip_out_dir: Path | None = None,
    crop_expr: str = "iw*0.50:ih*0.86:iw*0.04:ih*0.10",
    strip_size: tuple[int, int] = (1000, 1300),
    per_strip: int = 2,
) -> dict[str, Any]:
    """Validate a local folder of authorized frames, detect gaps/duplicates, optionally stitch strips, and log coverage."""
    if per_strip < 1:
        raise ValueError("per_strip must be >= 1.")
    if expected_start is not None and expected_end is not None:
        if expected_end < expected_start:
            raise ValueError("expected_end must be >= expected_start.")
        if expected_end - expected_start + 1 > MAX_EXPECTED_RANGE:
            raise ValueError(f"Expected range exceeds maximum of {MAX_EXPECTED_RANGE} frames per batch.")

    input_dir = Path(input_dir).resolve()
    if not input_dir.is_dir():
        raise FileNotFoundError(f"Input directory not found: {input_dir}")

    files = sorted(p for p in input_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
    by_md5: dict[str, list[str]] = {}
    frame_map: dict[int, Path] = {}
    frame_num_collisions: dict[int, list[str]] = {}
    unnumbered: list[str] = []

    for p in files:
        digest = _md5(p)
        by_md5.setdefault(digest, []).append(p.name)
        num = _extract_frame_num(p.name)
        if num is None:
            unnumbered.append(p.name)
        else:
            if num in frame_map:
                frame_num_collisions.setdefault(num, [frame_map[num].name]).append(p.name)
            else:
                frame_map[num] = p

    duplicates = [names for names in by_md5.values() if len(names) > 1]
    present_nums = sorted(frame_map.keys())
    gaps: list[dict[str, Any]] = []

    # Determine range for gap detection: explicit expected bounds, or internal holes between min and max present frame
    check_start = expected_start if expected_start is not None else (present_nums[0] if present_nums else None)
    check_end = expected_end if expected_end is not None else (present_nums[-1] if present_nums else None)
    if check_start is not None and check_end is not None and check_end >= check_start:
        if check_end - check_start + 1 <= MAX_EXPECTED_RANGE:
            missing = [n for n in range(check_start, check_end + 1) if n not in frame_map]
            if missing:
                for seg in _compress_int_ranges(missing).split(","):
                    gaps.append({"range": seg, "reason": "missing_file"})

    strips_created: list[str] = []
    if make_strips and present_nums:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("ffmpeg not found in PATH; install ffmpeg or omit --make-strips.")
        out_dir = Path(strip_out_dir) if strip_out_dir else (input_dir / "strips")
        out_dir.mkdir(parents=True, exist_ok=True)
        w, h = strip_size
        ordered_paths = [frame_map[n] for n in present_nums]
        for i in range(0, len(ordered_paths), per_strip):
            batch = ordered_paths[i : i + per_strip]
            if len(batch) == 1:
                out_path = out_dir / f"strip_{present_nums[i]}.jpg"
                cmd = [
                    ffmpeg, "-loglevel", "error", "-y",
                    "-i", str(batch[0]),
                    "-vf", f"crop={crop_expr},scale={w}:{h},setsar=1",
                    str(out_path),
                ]
            else:
                out_path = out_dir / f"strip_{present_nums[i]}_{present_nums[i + len(batch) - 1]}.jpg"
                args: list[str] = [ffmpeg, "-loglevel", "error", "-y"]
                filt_parts = []
                tags = []
                for idx, fp in enumerate(batch):
                    args.extend(["-i", str(fp)])
                    filt_parts.append(f"[{idx}]crop={crop_expr},scale={w}:{h},setsar=1[v{idx}]")
                    tags.append(f"[v{idx}]")
                filt = ";".join(filt_parts) + f";{''.join(tags)}hstack=inputs={len(batch)}"
                cmd = [*args, "-filter_complex", filt, str(out_path)]
            subprocess.run(cmd, check=True)
            strips_created.append(str(out_path))

    covered_range = _compress_int_ranges(present_nums) if present_nums else f"{len(files)} unnumbered files"
    intended_range = (
        f"{expected_start}-{expected_end}"
        if expected_start is not None and expected_end is not None
        else covered_range
    )

    manifest = {
        "source_id": source_id,
        "line": line,
        "question": question,
        "input_dir": str(input_dir),
        "file_count": len(files),
        "present_frames": present_nums,
        "unnumbered_files": unnumbered,
        "frame_number_collisions": {str(k): v for k, v in frame_num_collisions.items()},
        "duplicates": duplicates,
        "gaps": gaps,
        "strips": strips_created,
    }
    manifest_path = input_dir / "manifest.json"
    write_json_atomic(manifest_path, manifest)

    search_row = store.append_search(
        {
            "actor": actor,
            "line": line,
            "question": question,
            "source_id": source_id,
            "intended_range": intended_range,
            "covered_range": covered_range,
            "gaps": gaps,
            "mode": "intake_staged",
            "outcome": "partial" if gaps or duplicates or frame_num_collisions else "staged",
            "matched_entries": [],
            "next_step": "Dispatch blind vision reader or inspect target frames from manifest.json",
        }
    )

    manifest["search_id"] = search_row["id"]
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def crop_entry(
    input_image: Path,
    output_image: Path,
    *,
    x: float,
    y: float,
    w: float,
    h: float,
    width_px: int = 2200,
    contrast: float = 1.4,
    brightness: float = -0.05,
) -> Path:
    """Create a high-contrast zoom crop of a single archival entry using ffmpeg (x, y, w, h are 0..1 frame fractions)."""
    if not (0.0 <= x < 1.0 and 0.0 <= y < 1.0 and 0.0 < w <= 1.0 and 0.0 < h <= 1.0):
        raise ValueError(
            f"Crop coordinates x={x}, y={y}, w={w}, h={h} must be normalized frame fractions in [0.0..1.0] (w,h > 0), not pixels."
        )
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found in PATH.")
    input_image = Path(input_image)
    output_image = Path(output_image)
    if not output_image.suffix:
        output_image = output_image.with_suffix(input_image.suffix or ".jpg")
    output_image.parent.mkdir(parents=True, exist_ok=True)
    vf = f"crop=iw*{w}:ih*{h}:iw*{x}:ih*{y},scale={width_px}:-1,eq=contrast={contrast}:brightness={brightness}"
    subprocess.run([ffmpeg, "-loglevel", "error", "-y", "-i", str(input_image), "-vf", vf, str(output_image)], check=True)
    return output_image
