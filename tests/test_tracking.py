import csv
import tempfile
import unittest
from pathlib import Path

from src.track import is_ego_hood_box, load_manifest


class ManifestTests(unittest.TestCase):
    def load(self, rows):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'frames.csv'
            with path.open('w', newline='') as stream:
                writer = csv.writer(stream)
                writer.writerow(['sequence_id', 'frame_index', 'source_frame', 'filename', 'width', 'height', 'fps'])
                writer.writerows(rows)
            return load_manifest(path)

    def test_preserves_frame_order_and_original_number(self):
        frames = self.load([['clip', 0, 11, '11.jpg', 1280, 720, 5], ['clip', 1, 12, '12.jpg', 1280, 720, 5]])
        self.assertEqual([(x.index, x.source, x.name) for x in frames], [(0, 11, '11.jpg'), (1, 12, '12.jpg')])

    def test_rejects_gap_or_path_traversal(self):
        for second in (['clip', 2, 12, '12.jpg', 1280, 720, 5], ['clip', 1, 12, '../12.jpg', 1280, 720, 5]):
            with self.subTest(second=second), self.assertRaises(ValueError):
                self.load([['clip', 0, 11, '11.jpg', 1280, 720, 5], second])

    def test_ego_hood_filter_matches_bottom_wide_artifact_only(self):
        # Wide dashboard/hood artifacts observed in clip05 & clip03
        self.assertTrue(is_ego_hood_box(8, 618, 1274, 717, 1280, 720))
        self.assertTrue(is_ego_hood_box(2, 464, 1277, 713, 1280, 720))
        # Normal cars near bottom edge or large close cars should NOT be filtered
        self.assertFalse(is_ego_hood_box(400, 350, 960, 715, 1280, 720))
        self.assertFalse(is_ego_hood_box(10, 420, 480, 718, 1280, 720))
        self.assertFalse(is_ego_hood_box(100, 200, 1200, 500, 1280, 720))
