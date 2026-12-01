import csv
import tempfile
import unittest
from pathlib import Path

from src.track import load_manifest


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
