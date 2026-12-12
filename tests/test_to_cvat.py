import csv
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from src.to_cvat import convert


class ToCvatTests(unittest.TestCase):
    def test_convert_emits_tracks_and_outside_on_gaps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / 'frames.csv'
            tracking = root / 'tracking.csv'
            out_xml = root / 'prelabel.xml'

            with manifest.open('w', encoding='utf-8', newline='') as f:
                w = csv.writer(f)
                w.writerow(['sequence_id', 'frame_index', 'source_frame', 'filename', 'width', 'height', 'fps'])
                for i in range(5):
                    w.writerow(['seqA', i, 11 + i, f'seqA-{11+i:07d}.jpg', 1280, 720, 5])

            with tracking.open('w', encoding='utf-8', newline='') as f:
                w = csv.writer(f)
                w.writerow(['sequence_id', 'frame_index', 'track_id', 'class', 'x1', 'y1', 'x2', 'y2', 'confidence'])
                # Track 7 appears on frames 0, 1, then gap at 2, reappears at 3, ends before 4
                w.writerow(['seqA', 0, 7, 'car', -5, 10, 100, 200, 0.9])
                w.writerow(['seqA', 1, 7, 'car', 10, 10, 110, 200, 0.9])
                w.writerow(['seqA', 3, 7, 'car', 30, 10, 130, 200, 0.85])

            n_tracks, n_frames = convert(tracking, manifest, out_xml, classes=['car'], also_zip=True)
            self.assertEqual(n_tracks, 1)
            self.assertEqual(n_frames, 5)
            self.assertTrue(out_xml.is_file())
            self.assertTrue(out_xml.with_suffix('.zip').is_file())

            tree = ET.fromstring(out_xml.read_bytes())
            tracks = tree.findall('track')
            self.assertEqual(len(tracks), 1)
            boxes = tracks[0].findall('box')
            # Expected frames: 0 (vis), 1 (vis), 2 (outside=1), 3 (vis), 4 (outside=1)
            self.assertEqual([(b.attrib['frame'], b.attrib['outside']) for b in boxes], [
                ('0', '0'),
                ('1', '0'),
                ('2', '1'),
                ('3', '0'),
                ('4', '1'),
            ])
            # Clamped xtl from -5 -> 0.00
            self.assertEqual(boxes[0].attrib['xtl'], '0.00')

    def test_convert_filter_ego_hood_removes_dashboard_track_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / 'frames.csv'
            tracking = root / 'tracking.csv'
            out_xml = root / 'filtered.xml'

            with manifest.open('w', encoding='utf-8', newline='') as f:
                w = csv.writer(f)
                w.writerow(['sequence_id', 'frame_index', 'source_frame', 'filename', 'width', 'height', 'fps'])
                for i in range(3):
                    w.writerow(['seqA', i, 11 + i, f'seqA-{11+i:07d}.jpg', 1280, 720, 5])

            with tracking.open('w', encoding='utf-8', newline='') as f:
                w = csv.writer(f)
                w.writerow(['sequence_id', 'frame_index', 'track_id', 'class', 'x1', 'y1', 'x2', 'y2', 'confidence'])
                # Real car track
                w.writerow(['seqA', 0, 1, 'car', 200, 300, 350, 420, 0.85])
                w.writerow(['seqA', 1, 1, 'car', 205, 302, 355, 422, 0.88])
                # Ego-hood false-positive track
                w.writerow(['seqA', 0, 5, 'car', 5, 615, 1275, 718, 0.42])
                w.writerow(['seqA', 1, 5, 'car', 2, 612, 1278, 719, 0.45])

            n_tracks, _ = convert(tracking, manifest, out_xml, classes=['car'], filter_ego_hood=True)
            self.assertEqual(n_tracks, 1)
            tree = ET.fromstring(out_xml.read_bytes())
            self.assertEqual(len(tree.findall('track')), 1)

    def test_convert_resolves_track_label_by_majority_vote_and_confidence_tiebreak(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / 'frames.csv'
            tracking = root / 'tracking.csv'
            out_xml = root / 'multiclass.xml'

            with manifest.open('w', encoding='utf-8', newline='') as f:
                w = csv.writer(f)
                w.writerow(['sequence_id', 'frame_index', 'source_frame', 'filename', 'width', 'height', 'fps'])
                for i in range(5):
                    w.writerow(['seqA', i, 11 + i, f'seqA-{11+i:07d}.jpg', 1280, 720, 5])

            with tracking.open('w', encoding='utf-8', newline='') as f:
                w = csv.writer(f)
                w.writerow(['sequence_id', 'frame_index', 'track_id', 'class', 'x1', 'y1', 'x2', 'y2', 'confidence'])
                # Track 10: first frame flickers as car, then 3 frames as bus -> must resolve to bus
                w.writerow(['seqA', 0, 10, 'car', 100, 100, 260, 220, 0.45])
                w.writerow(['seqA', 1, 10, 'bus', 105, 100, 270, 225, 0.80])
                w.writerow(['seqA', 2, 10, 'bus', 110, 100, 280, 230, 0.85])
                w.writerow(['seqA', 3, 10, 'bus', 115, 100, 290, 235, 0.82])
                # Track 20: 2 frames car (sum 0.90) vs 2 frames truck (sum 1.50) -> tie-break to truck
                w.writerow(['seqA', 0, 20, 'car', 400, 200, 520, 310, 0.40])
                w.writerow(['seqA', 1, 20, 'car', 405, 200, 525, 310, 0.50])
                w.writerow(['seqA', 2, 20, 'truck', 410, 200, 530, 310, 0.72])
                w.writerow(['seqA', 3, 20, 'truck', 415, 200, 535, 310, 0.78])

            n_tracks, _ = convert(tracking, manifest, out_xml, classes=None)
            self.assertEqual(n_tracks, 2)
            tree = ET.fromstring(out_xml.read_bytes())
            emitted_labels = [t.attrib['label'] for t in tree.findall('track')]
            self.assertEqual(emitted_labels, ['bus', 'truck'])
            meta_labels = {el.text for el in tree.findall('./meta/task/labels/label/name')}
            self.assertEqual(meta_labels, {'bus', 'truck'})


if __name__ == '__main__':
    unittest.main()
