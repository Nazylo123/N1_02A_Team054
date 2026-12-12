"""Prepare a stratified, leakage-free BDD100K Detection subset in Ultralytics YOLO format.

Supports two class modes:
  - full9: 9 Guideline v0.3 classes (drops ultra-rare 'train'):
      0: car, 1: truck, 2: bus, 3: pedestrian, 4: motor,
      5: bicycle, 6: rider, 7: traffic_sign, 8: traffic_light
  - car:   Single-class specialist ('car' only)

Anti-leakage guarantee:
  Excludes every image whose filename/stem references any of the 6 Team 054
  MOT sequences (kickoff + clip01..clip05), and asserts zero train/val overlap.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

# Locked Team 054 evaluation/dev sequence IDs (must NEVER appear in train or val).
EXCLUDED_SEQUENCE_IDS: frozenset[str] = frozenset({
    "b213e4eb-09c01a17",  # kickoff (60 frames)
    "b1c66a42-6f7d68ca",  # clip01 (100 frames)
    "b1c9c847-3bda4659",  # clip02 (100 frames)
    "b1ca2e5d-84cf9134",  # clip03 (100 frames, benchmark)
    "b1cd1e94-549d0bfe",  # clip04 (100 frames)
    "b1cebfb7-284f5117",  # clip05 (100 frames, benchmark)
})

FULL9_CLASSES: tuple[str, ...] = (
    "car",
    "truck",
    "bus",
    "pedestrian",
    "motor",
    "bicycle",
    "rider",
    "traffic_sign",
    "traffic_light",
)

CAR_CLASSES: tuple[str, ...] = ("car",)

# Maps both BDD100K 2018 (person/bike/motor) and 2020 det_20 (pedestrian/bicycle/motorcycle) names.
BDD_CATEGORY_ALIASES: dict[str, str] = {
    "car": "car",
    "truck": "truck",
    "bus": "bus",
    "person": "pedestrian",
    "pedestrian": "pedestrian",
    "motor": "motor",
    "motorcycle": "motor",
    "bike": "bicycle",
    "bicycle": "bicycle",
    "rider": "rider",
    "traffic sign": "traffic_sign",
    "traffic_sign": "traffic_sign",
    "traffic light": "traffic_light",
    "traffic_light": "traffic_light",
}


def get_class_list(mode: str) -> tuple[str, ...]:
    if mode == "full9":
        return FULL9_CLASSES
    if mode == "car":
        return CAR_CLASSES
    raise ValueError(f"Unsupported mode {mode!r}; expected 'full9' or 'car'")


def is_leaked_image(filename: str, excluded_ids: frozenset[str] = EXCLUDED_SEQUENCE_IDS) -> bool:
    stem = Path(filename).stem.lower()
    return any(seq_id.lower() in stem for seq_id in excluded_ids)


def discover_bdd100k_paths(bdd_root: Path) -> dict[str, Path]:
    """Auto-discover train/val image dirs and JSON label files under bdd_root."""
    if not bdd_root.exists():
        raise FileNotFoundError(f"BDD100K root not found: {bdd_root}")

    train_json = None
    val_json = None
    for p in sorted(bdd_root.rglob("*.json")):
        name = p.name.lower()
        if "train" in name and ("label" in name or "det" in name):
            if train_json is None or p.stat().st_size > train_json.stat().st_size:
                train_json = p
        elif "val" in name and ("label" in name or "det" in name):
            if val_json is None or p.stat().st_size > val_json.stat().st_size:
                val_json = p

    def find_image_dir(split: str) -> Path | None:
        candidates = []
        for p in sorted(bdd_root.rglob(split)):
            if not p.is_dir():
                continue
            # Count up to 200 direct .jpg files so real 100k splits beat small folders.
            jpg_sample = sum(1 for _ in zip(range(200), p.glob("*.jpg")))
            if jpg_sample > 0:
                score = (0 if "100k" in str(p).lower() else 1, -jpg_sample, len(p.parts))
                candidates.append((score, p))
        if not candidates:
            return None
        candidates.sort(key=lambda x: x[0])
        return candidates[0][1]

    train_imgs = find_image_dir("train")
    val_imgs = find_image_dir("val")

    missing = [
        k for k, v in (
            ("train_json", train_json),
            ("val_json", val_json),
            ("train_images", train_imgs),
            ("val_images", val_imgs),
        )
        if v is None
    ]
    if missing:
        raise FileNotFoundError(
            f"Could not auto-discover {missing} under {bdd_root}. "
            "Pass --train-json / --val-json / --train-images / --val-images explicitly."
        )
    return {
        "train_json": train_json,
        "val_json": val_json,
        "train_images": train_imgs,
        "val_images": val_imgs,
    }


def extract_boxes(
    record: dict,
    class_to_id: dict[str, int],
    width: int,
    height: int,
    min_box_px: float = 2.0,
) -> list[tuple[int, float, float, float, float]]:
    """Extract normalized YOLO boxes (cls_id, cx, cy, w, h) from one BDD100K JSON record."""
    if width <= 0 or height <= 0:
        return []
    out: list[tuple[int, float, float, float, float]] = []
    for lbl in record.get("labels") or []:
        box2d = lbl.get("box2d")
        if not isinstance(box2d, dict):
            continue
        raw_cat = str(lbl.get("category") or "").strip().lower()
        canonical = BDD_CATEGORY_ALIASES.get(raw_cat)
        if canonical is None or canonical not in class_to_id:
            continue
        x1 = max(0.0, min(float(width), float(box2d["x1"])))
        y1 = max(0.0, min(float(height), float(box2d["y1"])))
        x2 = max(0.0, min(float(width), float(box2d["x2"])))
        y2 = max(0.0, min(float(height), float(box2d["y2"])))
        bw = x2 - x1
        bh = y2 - y1
        if bw < min_box_px or bh < min_box_px:
            continue
        cx = (x1 + x2) / (2.0 * width)
        cy = (y1 + y2) / (2.0 * height)
        nw = bw / width
        nh = bh / height
        out.append((class_to_id[canonical], cx, cy, nw, nh))
    return out


def stratified_sample(
    records: list[dict],
    target_size: int,
    seed: int = 42,
) -> list[dict]:
    """Sample records balanced across (timeofday, scene) strata deterministically."""
    if target_size <= 0 or target_size >= len(records):
        return list(records)

    rng = random.Random(seed)
    strata: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for rec in records:
        attrs = rec.get("attributes") or {}
        tod = str(attrs.get("timeofday") or "undefined").strip().lower()
        scene = str(attrs.get("scene") or "undefined").strip().lower()
        strata[(tod, scene)].append(rec)

    for key in sorted(strata):
        strata[key].sort(key=lambda r: str(r.get("name") or ""))
        rng.shuffle(strata[key])

    total = len(records)
    quotas: dict[tuple[str, str], int] = {}
    remainders: list[tuple[float, tuple[str, str]]] = []
    assigned = 0
    for key in sorted(strata):
        exact = target_size * len(strata[key]) / total
        q = min(len(strata[key]), int(exact))
        quotas[key] = q
        assigned += q
        remainders.append((exact - q, key))

    # Distribute remaining slots to strata with largest fractional remainder.
    remainders.sort(key=lambda item: (-item[0], item[1]))
    rem_needed = target_size - assigned
    idx = 0
    while rem_needed > 0 and idx < len(remainders):
        _, key = remainders[idx]
        if quotas[key] < len(strata[key]):
            quotas[key] += 1
            rem_needed -= 1
        idx += 1

    # Fallback sweep in case any stratum hit capacity.
    if rem_needed > 0:
        for key in sorted(strata):
            spare = len(strata[key]) - quotas[key]
            if spare > 0:
                take = min(spare, rem_needed)
                quotas[key] += take
                rem_needed -= take
                if rem_needed == 0:
                    break

    selected: list[dict] = []
    for key in sorted(strata):
        selected.extend(strata[key][: quotas[key]])
    selected.sort(key=lambda r: str(r.get("name") or ""))
    return selected


def link_or_copy(src: Path, dst: Path, copy_images: bool) -> None:
    if dst.exists() or dst.is_symlink():
        dst.unlink()
    if copy_images:
        shutil.copy2(src, dst)
        return
    try:
        os.symlink(src.resolve(), dst)
    except OSError:
        shutil.copy2(src, dst)


def process_split(
    split_name: str,
    json_path: Path,
    images_dir: Path,
    out_dir: Path,
    class_list: tuple[str, ...],
    target_size: int,
    seed: int,
    copy_images: bool,
    min_box_px: float = 2.0,
) -> tuple[dict, set[str]]:
    raw_records = json.loads(json_path.read_text(encoding="utf-8"))
    class_to_id = {name: i for i, name in enumerate(class_list)}

    eligible: list[dict] = []
    excluded_leak: list[str] = []
    missing_files = 0
    for rec in raw_records:
        fname = str(rec.get("name") or "").strip()
        if not fname:
            continue
        if is_leaked_image(fname):
            excluded_leak.append(fname)
            continue
        if not (images_dir / fname).is_file():
            missing_files += 1
            continue
        eligible.append(rec)

    sampled = stratified_sample(eligible, target_size=target_size, seed=seed)

    img_out_dir = out_dir / "images" / split_name
    lbl_out_dir = out_dir / "labels" / split_name
    img_out_dir.mkdir(parents=True, exist_ok=True)
    lbl_out_dir.mkdir(parents=True, exist_ok=True)

    per_class_boxes = Counter()
    per_class_images = Counter()
    timeofday_counts = Counter()
    scene_counts = Counter()
    empty_label_images = 0
    stems: set[str] = set()

    for rec in sampled:
        fname = str(rec["name"]).strip()
        src_img = images_dir / fname
        stem = Path(fname).stem
        stems.add(stem)

        with Image.open(src_img) as im:
            w, h = im.size

        boxes = extract_boxes(rec, class_to_id=class_to_id, width=w, height=h, min_box_px=min_box_px)
        link_or_copy(src_img, img_out_dir / fname, copy_images=copy_images)

        lbl_lines = [f"{cls_id} {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}" for cls_id, cx, cy, nw, nh in boxes]
        (lbl_out_dir / f"{stem}.txt").write_text("\n".join(lbl_lines) + ("\n" if lbl_lines else ""), encoding="utf-8")

        if not boxes:
            empty_label_images += 1
        seen_cls = set()
        for cls_id, *_ in boxes:
            cname = class_list[cls_id]
            per_class_boxes[cname] += 1
            seen_cls.add(cname)
        for cname in seen_cls:
            per_class_images[cname] += 1

        attrs = rec.get("attributes") or {}
        timeofday_counts[str(attrs.get("timeofday") or "undefined").lower()] += 1
        scene_counts[str(attrs.get("scene") or "undefined").lower()] += 1

    stats = {
        "source_json": str(json_path),
        "source_images": str(images_dir),
        "total_json_records": len(raw_records),
        "excluded_leaked_images": sorted(excluded_leak),
        "excluded_leaked_count": len(excluded_leak),
        "missing_image_files": missing_files,
        "eligible_images": len(eligible),
        "selected_images": len(sampled),
        "empty_label_images": empty_label_images,
        "total_boxes": sum(per_class_boxes.values()),
        "per_class_boxes": {c: per_class_boxes[c] for c in class_list},
        "per_class_images": {c: per_class_images[c] for c in class_list},
        "timeofday_distribution": dict(sorted(timeofday_counts.items())),
        "scene_distribution": dict(sorted(scene_counts.items())),
    }
    return stats, stems


def write_data_yaml(out_dir: Path, class_list: tuple[str, ...]) -> Path:
    lines = [
        f"path: {out_dir.resolve().as_posix()}",
        "train: images/train",
        "val: images/val",
        "",
        "names:",
    ]
    for idx, name in enumerate(class_list):
        lines.append(f"  {idx}: {name}")
    yaml_path = out_dir / "data.yaml"
    yaml_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return yaml_path


def prepare_dataset(
    *,
    out_dir: Path,
    mode: str = "full9",
    train_size: int = 8000,
    val_size: int = 1500,
    seed: int = 42,
    copy_images: bool = False,
    bdd_root: Path | None = None,
    train_json: Path | None = None,
    val_json: Path | None = None,
    train_images: Path | None = None,
    val_images: Path | None = None,
    min_box_px: float = 2.0,
) -> dict:
    class_list = get_class_list(mode)
    if bdd_root is not None:
        discovered = discover_bdd100k_paths(bdd_root)
        train_json = train_json or discovered["train_json"]
        val_json = val_json or discovered["val_json"]
        train_images = train_images or discovered["train_images"]
        val_images = val_images or discovered["val_images"]

    for label, p in (
        ("train_json", train_json),
        ("val_json", val_json),
        ("train_images", train_images),
        ("val_images", val_images),
    ):
        if p is None or not p.exists():
            raise FileNotFoundError(f"Missing required path {label}: {p}")

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    train_stats, train_stems = process_split(
        "train", train_json, train_images, out_dir, class_list, train_size, seed, copy_images, min_box_px
    )
    val_stats, val_stems = process_split(
        "val", val_json, val_images, out_dir, class_list, val_size, seed + 1, copy_images, min_box_px
    )

    overlap = sorted(train_stems & val_stems)
    if overlap:
        raise RuntimeError(f"Train/Val stem overlap detected ({len(overlap)} images), e.g. {overlap[:5]}")

    data_yaml = write_data_yaml(out_dir, class_list)
    manifest = {
        "mode": mode,
        "classes": list(class_list),
        "seed": seed,
        "excluded_sequence_ids": sorted(EXCLUDED_SEQUENCE_IDS),
        "train_val_overlap_count": 0,
        "data_yaml": str(data_yaml.resolve()),
        "train": train_stats,
        "val": val_stats,
    }
    (out_dir / "subset_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bdd-root", type=Path, help="Root folder of downloaded BDD100K dataset")
    parser.add_argument("--train-json", type=Path, help="Explicit path to BDD100K train JSON")
    parser.add_argument("--val-json", type=Path, help="Explicit path to BDD100K val JSON")
    parser.add_argument("--train-images", type=Path, help="Explicit path to BDD100K train images dir")
    parser.add_argument("--val-images", type=Path, help="Explicit path to BDD100K val images dir")
    parser.add_argument("--out", type=Path, required=True, help="Output YOLO dataset directory")
    parser.add_argument("--mode", choices=("full9", "car"), default="full9", help="Class set mode (default: full9)")
    parser.add_argument("--train-size", type=int, default=8000, help="Number of train images (0 = all)")
    parser.add_argument("--val-size", type=int, default=1500, help="Number of val images (0 = all)")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic random seed")
    parser.add_argument("--copy-images", action="store_true", help="Copy images instead of creating symlinks")
    parser.add_argument("--min-box-px", type=float, default=2.0, help="Minimum bbox width/height in pixels")
    args = parser.parse_args()

    manifest = prepare_dataset(
        out_dir=args.out,
        mode=args.mode,
        train_size=args.train_size,
        val_size=args.val_size,
        seed=args.seed,
        copy_images=args.copy_images,
        bdd_root=args.bdd_root,
        train_json=args.train_json,
        val_json=args.val_json,
        train_images=args.train_images,
        val_images=args.val_images,
        min_box_px=args.min_box_px,
    )
    print(json.dumps({
        "mode": manifest["mode"],
        "data_yaml": manifest["data_yaml"],
        "train_selected": manifest["train"]["selected_images"],
        "train_boxes": manifest["train"]["total_boxes"],
        "train_leaks_blocked": manifest["train"]["excluded_leaked_count"],
        "val_selected": manifest["val"]["selected_images"],
        "val_boxes": manifest["val"]["total_boxes"],
        "val_leaks_blocked": manifest["val"]["excluded_leaked_count"],
    }, indent=2))


if __name__ == "__main__":
    main()
