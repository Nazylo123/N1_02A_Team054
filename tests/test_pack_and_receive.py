import json
import tempfile
import unittest
from pathlib import Path

from src.pack_bundle import pack_bundle
from src.receive_bundle import read_bundle


SAMPLE_XML = """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <version>1.1</version>
  <meta><task><size>2</size><start_frame>0</start_frame><stop_frame>1</stop_frame></task></meta>
  <track id="0" label="car">
    <box frame="0" outside="0" occluded="0" keyframe="1" xtl="10.0" ytl="10.0" xbr="50.0" ybr="50.0"/>
    <box frame="1" outside="1" occluded="0" keyframe="1" xtl="10.0" ytl="10.0" xbr="50.0" ybr="50.0"/>
  </track>
</annotations>
""".encode('utf-8')


class PackAndReceiveBundleTest(unittest.TestCase):
    def _make_images(self, root: Path):
        img_dir = root / 'images'
        img_dir.mkdir()
        (img_dir / '000001.jpg').write_bytes(b'\xff\xd8\xff\xe0dummy1')
        (img_dir / '000002.jpg').write_bytes(b'\xff\xd8\xff\xe0dummy2')
        return img_dir

    def test_pack_and_read_ai_assisted_multiclass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            img_dir = self._make_images(root)
            labels = root / 'labels.json'
            labels.write_text(json.dumps([
                {'name': 'car', 'color': '#2196f3', 'type': 'rectangle', 'attributes': []},
                {'name': 'truck', 'color': '#ff7043', 'type': 'rectangle', 'attributes': []},
            ]), encoding='utf-8')
            xml = root / 'prelabel.xml'
            xml.write_bytes(SAMPLE_XML)
            out = root / 'clip05-source.zip'

            summary = pack_bundle(
                images_dir=img_dir,
                labels_path=labels,
                assignment_id='clip05-ai',
                out_path=out,
                xml_path=xml,
            )
            self.assertEqual(summary['mode'], 'ai_assisted')
            self.assertEqual(summary['frames'], 2)
            self.assertEqual(summary['tracks'], 1)

            meta, xml_bytes, images, count = read_bundle(out)
            self.assertEqual(meta['version'], 2)
            self.assertEqual(meta['assignmentId'], 'clip05-ai')
            self.assertEqual(len(images), 2)
            self.assertEqual(count, 1)
            self.assertIsNotNone(xml_bytes)

    def test_pack_and_read_manual_bundle_without_xml(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            img_dir = self._make_images(root)
            labels = root / 'labels.json'
            labels.write_text(json.dumps([{'name': 'car', 'type': 'rectangle', 'attributes': []}]), encoding='utf-8')
            out = root / 'clip03-manual.zip'

            summary = pack_bundle(
                images_dir=img_dir,
                labels_path=labels,
                assignment_id='clip03-manual',
                out_path=out,
                xml_path=None,
            )
            self.assertEqual(summary['mode'], 'manual')
            self.assertEqual(summary['tracks'], 0)

            meta, xml_bytes, images, count = read_bundle(out)
            self.assertEqual(meta['mode'], 'manual')
            self.assertIsNone(xml_bytes)
            self.assertEqual(count, 0)
            self.assertEqual(len(images), 2)

    def test_reject_unknown_label_in_xml(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            img_dir = self._make_images(root)
            labels = root / 'labels.json'
            labels.write_text(json.dumps([{'name': 'bus', 'type': 'rectangle', 'attributes': []}]), encoding='utf-8')
            xml = root / 'prelabel.xml'
            xml.write_bytes(SAMPLE_XML)
            with self.assertRaises(ValueError):
                pack_bundle(
                    images_dir=img_dir,
                    labels_path=labels,
                    assignment_id='bad-clip',
                    out_path=root / 'out.zip',
                    xml_path=xml,
                )


if __name__ == '__main__':
    unittest.main()
