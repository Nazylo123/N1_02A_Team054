import unittest
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from zipfile import ZipFile

from src.receive_bundle import read_bundle


class ReceiveBundleTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'job.zip'
        self.meta = {'version': 1, 'assignmentId': 'kickoff-01', 'memberId': 'hoa',
                     'frames': ['frame.jpg'],
                     'labels': [{'name': 'car', 'type': 'rectangle', 'attributes': []}]}
        self.xml = b'<annotations><meta><task><size>1</size></task></meta><track label="car"><box frame="0"/></track></annotations>'
        self.make_bundle()

    def make_bundle(self):
        with ZipFile(self.path, 'w') as bundle:
            bundle.writestr('assignment.json', json.dumps(self.meta))
            bundle.writestr('prelabel.xml', self.xml)
            bundle.writestr('images/frame.jpg', b'image fixture')

    def test_unknown_member_is_rejected_before_touching_cvat(self):
        with self.assertRaisesRegex(ValueError, 'mã thành viên'):
            read_bundle(self.path, 'someone-else')

    def test_valid_bundle_returns_label_schema_original_image_and_xml(self):
        self.assertEqual(read_bundle(self.path, 'hoa'),
                         (self.meta, self.xml, [('frame.jpg', b'image fixture')], 1))

    def test_out_of_range_track_is_rejected(self):
        self.xml = self.xml.replace(b'frame="0"', b'frame="1"')
        self.make_bundle()
        with self.assertRaisesRegex(ValueError, 'phạm vi frame'):
            read_bundle(self.path, 'hoa')
