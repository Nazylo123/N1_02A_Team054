"""Unit tests for tools/prepare_bdd100k_yolo.py."""
from __future__ import annotations

import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from tools.prepare_bdd100k_yolo import (
    EXCLUDED_SEQUENCE_IDS,
    FULL9_CLASSES,
    is_leaked_image,
    prepare_dataset,
)


def _write_tiny_jpg_or_png(path: Path, width: int = 1280, height: int = 720) -> None:
    """Write a minimal valid PNG (readable by Pillow) with exact width x height."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    # Use Pillow if available for real JPEG; fall back to minimal PNG bytes.
    try:
        from PIL import Image
        im = Image.new("RGB", (width, height), color=(20, 40, 60))
        im.save(path, format="JPEG")
    except Exception:
        ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
        raw = b"".join(b"\x00" + b"\x00" * (width * 3) for _ in range(height))
        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
        path.write_bytes(png)


class TestPrepareBDD100KYolo(unittest.TestCase):
    def _build_synthetic_bdd(self, root: Path) -> None:
        train_img = root / "bdd100k" / "images" / "100k" / "train"
        val_img = root / "bdd100k" / "images" / "100k" / "val"
        lbl_dir = root / "bdd100k" / "labels"
        train_img.mkdir(parents=True)
        val_img.mkdir(parents=True)
        lbl_dir.mkdir(parents=True)

        train_records = []
        # Include 2 leaked images matching Team054 clip03 & clip05 sequence IDs!
        leaked_names = [
            "b1ca2e5d-84cf9134.jpg",
            "b1cebfb7-284f5117-0000010.jpg",
        ]
        for lname in leaked_names:
            _write_tiny_jpg_or_png(train_img / lname, 1280, 720)
            train_records.append({
                "name": lname,
                "attributes": {"timeofday": "night", "scene": "city street"},
                "labels": [
                    {"category": "car", "box2d": {"x1": 100, "y1": 200, "x2": 300, "y2": 400}},
                ],
            })

        # Add 12 legitimate train images across daytime/night/dawn-dusk & city/highway
        strata = [
            ("daytime", "city street"),
            ("daytime", "highway"),
            ("night", "city street"),
            ("dawn/dusk", "residential"),
        ]
        for i in range(12):
            fname = f"clean_train_{i:04d}.jpg"
            _write_tiny_jpg_or_png(train_img / fname, 1280, 720)
            tod, scene = strata[i % len(strata)]
            train_records.append({
                "name": fname,
                "attributes": {"timeofday": tod, "scene": scene},
                "labels": [
                    # Mix BDD 2018 & 2020 category names + out-of-bounds + tiny + ignored 'train' + poly2d
                    {"category": "car", "box2d": {"x1": -10, "y1": 100, "x2": 128, "y2": 244}},
                    {"category": "person", "box2d": {"x1": 400, "y1": 300, "x2": 440, "y2": 420}},
                    {"category": "motorcycle", "box2d": {"x1": 500, "y1": 350, "x2": 580, "y2": 450}},
                    {"category": "bike", "box2d": {"x1": 600, "y1": 350, "x2": 660, "y2": 430}},
                    {"category": "traffic sign", "box2d": {"x1": 700, "y1": 100, "x2": 750, "y2": 150}},
                    {"category": "traffic light", "box2d": {"x1": 800, "y1": 80, "x2": 825, "y2": 130}},
                    {"category": "rider", "box2d": {"x1": 510, "y1": 310, "x2": 560, "y2": 400}},
                    {"category": "truck", "box2d": {"x1": 900, "y1": 200, "x2": 1100, "y2": 500}},
                    {"category": "bus", "box2d": {"x1": 10, "y1": 10, "x2": 210, "y2": 210}},
                    {"category": "train", "box2d": {"x1": 20, "y1": 20, "x2": 300, "y2": 220}},  # dropped in full9
                    {"category": "car", "box2d": {"x1": 10, "y1": 10, "x2": 11, "y2": 11}},  # too tiny (<2px)
                    {"category": "drivable area", "poly2d": []},  # non-box label ignored
                ],
            })

        val_records = []
        # Include 1 leaked val image (kickoff)
        _write_tiny_jpg_or_png(val_img / "b213e4eb-09c01a17.jpg", 1280, 720)
        val_records.append({
            "name": "b213e4eb-09c01a17.jpg",
            "attributes": {"timeofday": "daytime", "scene": "city street"},
            "labels": [{"category": "car", "box2d": {"x1": 50, "y1": 50, "x2": 200, "y2": 200}}],
        })
        for i in range(4):
            fname = f"clean_val_{i:04d}.jpg"
            _write_tiny_jpg_or_png(val_img / fname, 1280, 720)
            tod, scene = strata[i % len(strata)]
            val_records.append({
                "name": fname,
                "attributes": {"timeofday": tod, "scene": scene},
                "labels": [
                    {"category": "car", "box2d": {"x1": 128, "y1": 144, "x2": 256, "y2": 288}},
                    {"category": "traffic sign", "box2d": {"x1": 640, "y1": 72, "x2": 704, "y2": 144}},
                ],
            })

        (lbl_dir / "bdd100k_labels_images_train.json").write_text(json.dumps(train_records), encoding="utf-8")
        (lbl_dir / "bdd100k_labels_images_val.json").write_text(json.dumps(val_records), encoding="utf-8")

    def test_leakage_detector_blocks_all_six_sequences(self):
        for seq_id in EXCLUDED_SEQUENCE_IDS:
            self.assertTrue(is_leaked_image(f"{seq_id}.jpg"))
            self.assertTrue(is_leaked_image(f"{seq_id}-0000042.jpg"))
        self.assertFalse(is_leaked_image("a0001111-22223333.jpg"))

    def test_full9_conversion_stratified_and_leakage_free(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bdd_root = tmp_path / "raw"
            out_dir = tmp_path / "yolo_full9"
            self._build_synthetic_bdd(bdd_root)

            manifest = prepare_dataset(
                bdd_root=bdd_root,
                out_dir=out_dir,
                mode="full9",
                train_size=8,
                val_size=4,
                seed=42,
                copy_images=True,
            )

            self.assertEqual(manifest["mode"], "full9")
            self.assertEqual(manifest["classes"], list(FULL9_CLASSES))
            self.assertEqual(manifest["train"]["excluded_leaked_count"], 2)
            self.assertEqual(manifest["val"]["excluded_leaked_count"], 1)
            self.assertEqual(manifest["train"]["selected_images"], 8)
            self.assertEqual(manifest["val"]["selected_images"], 4)
            # Stratified across 4 equal strata -> 2 each in train
            self.assertEqual(manifest["train"]["timeofday_distribution"], {"dawn/dusk": 2, "daytime": 4, "night": 2})

            # Verify no leaked files exist in output
            for p in (out_dir / "images").rglob("*.jpg"):
                self.assertFalse(is_leaked_image(p.name))

            # Verify exact 9 classes emitted per train image (excluding 'train', tiny box, poly2d)
            sample_lbl = next((out_dir / "labels" / "train").glob("*.txt"))
            lines = [ln.strip() for ln in sample_lbl.read_text(encoding="utf-8").splitlines() if ln.strip()]
            self.assertEqual(len(lines), 9)
            cls_ids = sorted(int(ln.split()[0]) for ln in lines)
            self.assertEqual(cls_ids, list(range(9)))
            # Check clamped car box: x1=-10 -> 0, x2=128 -> cx=64/1280=0.05, nw=128/1280=0.10
            car_line = [ln for ln in lines if ln.startswith("0 ")][0].split()
            self.assertAlmostEqual(float(car_line[1]), 0.05, places=5)
            self.assertAlmostEqual(float(car_line[3]), 0.10, places=5)

            # Verify data.yaml
            yaml_text = (out_dir / "data.yaml").read_text(encoding="utf-8")
            self.assertIn("0: car", yaml_text)
            self.assertIn("8: traffic_light", yaml_text)
            self.assertNotIn("train:", yaml_text.split("names:")[1])

    def test_car_only_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bdd_root = tmp_path / "raw"
            out_dir = tmp_path / "yolo_car"
            self._build_synthetic_bdd(bdd_root)

            manifest = prepare_dataset(
                bdd_root=bdd_root,
                out_dir=out_dir,
                mode="car",
                train_size=4,
                val_size=2,
                seed=42,
                copy_images=True,
            )
            self.assertEqual(manifest["classes"], ["car"])
            self.assertEqual(manifest["train"]["total_boxes"], 4)
            self.assertEqual(manifest["val"]["total_boxes"], 2)


if __name__ == "__main__":
    unittest.main()
