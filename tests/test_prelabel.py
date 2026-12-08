import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.prelabel import build_tracks, frame_specs, prelabel


class PrelabelTests(unittest.TestCase):
    def test_track_gap_marks_outside_without_interpolating_missing_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'tracking.csv'
            with file.open('w', newline='') as stream:
                writer = csv.writer(stream)
                writer.writerows([('frame_index', 'track_id', 'class', 'x1', 'y1', 'x2', 'y2'),
                                  (0, 4, 'car', 1, 1, 8, 8), (2, 4, 'car', 2, 2, 9, 9)])
            tracks = build_tracks(file, [(10, 20, 20), (11, 20, 20), (12, 20, 20)], 99)
        self.assertEqual(len(tracks), 1)
        self.assertEqual(tracks[0]['label_id'], 99)
        self.assertEqual([(s['frame'], s['outside']) for s in tracks[0]['shapes']],
                         [(10, False), (11, True), (12, False)])

    def test_segment_preserves_task_relative_frame_ids(self):
        job = {'start_frame': 10, 'stop_frame': 11, 'frame_count': 2, 'type': 'annotation', 'dimension': '2d'}
        meta = {'start_frame': 10, 'stop_frame': 11, 'size': 2, 'frames': [{'width': 32, 'height': 24}]}
        self.assertEqual(frame_specs(job, meta), [(10, 32, 24), (11, 32, 24)])

    def test_nonempty_job_stops_before_processing(self):
        client = Mock()
        client.json.return_value = {'tracks': [{'id': 1}]}
        with self.assertRaisesRegex(ValueError, 'already has annotations'):
            prelabel(client, 31, safe_jobs={31}, weights=Path('unused.pt'))
        client.json.assert_called_once_with('/api/jobs/31/annotations/')

    def test_job_outside_allowlist_never_contacts_cvat(self):
        client = Mock()
        with self.assertRaisesRegex(ValueError, 'allowlist'):
            prelabel(client, 28, safe_jobs={31}, weights=Path('unused.pt'))
        client.json.assert_not_called()

    def test_adds_tracks_and_verifies_readback(self):
        client = Mock()
        empty = {'version': 0, 'tracks': [], 'shapes': [], 'tags': []}
        job = {'start_frame': 5, 'stop_frame': 5, 'frame_count': 1, 'type': 'annotation', 'dimension': '2d'}
        meta = {'start_frame': 5, 'stop_frame': 5, 'size': 1, 'frames': [{'width': 32, 'height': 24}]}
        expected_path = '/api/jobs/31/annotations/'

        def get(path):
            if path == expected_path:
                for call in reversed(client.request.call_args_list):
                    if 'payload' in call.kwargs:
                        return call.kwargs['payload']
                return empty
            return {'/api/jobs/31': job, '/api/jobs/31/data/meta': meta,
                    '/api/labels?job_id=31&page=1': {'results': [{'id': 99, 'name': 'car'}]}}[path]

        client.json.side_effect = get
        client.request.return_value = b'image fixture'

        def tracker(args):
            self.assertEqual(args.imgsz, 640)
            args.out.mkdir()
            (args.out / 'tracking.csv').write_text(
                'frame_index,track_id,class,x1,y1,x2,y2\n0,4,car,1,1,8,8\n', encoding='utf-8')

        result = prelabel(client, 31, safe_jobs={31}, weights=Path('unused.pt'), runner=tracker)
        self.assertEqual(result, {'job_id': 31, 'frames': 1, 'tracks': 1, 'written': True})
        frame_request, write = client.request.call_args_list
        self.assertEqual(frame_request.args[0], '/api/jobs/31/data?type=frame&number=5&quality=original')
        self.assertEqual(write.args[0], expected_path + '?action=create')
        self.assertEqual(write.kwargs['payload']['tracks'][0]['shapes'][0]['frame'], 5)
