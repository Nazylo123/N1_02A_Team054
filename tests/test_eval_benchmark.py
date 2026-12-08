import tempfile
import unittest
from pathlib import Path

from src.eval_benchmark import evaluate


REF_XML = """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <version>1.1</version>
  <meta><task><size>4</size></task></meta>
  <track id="0" label="car" source="file">
    <box frame="0" keyframe="1" outside="0" occluded="0" xtl="10" ytl="10" xbr="110" ybr="110" z_order="0"/>
    <box frame="1" keyframe="1" outside="0" occluded="0" xtl="15" ytl="10" xbr="115" ybr="110" z_order="0"/>
    <box frame="2" keyframe="1" outside="0" occluded="0" xtl="20" ytl="10" xbr="120" ybr="110" z_order="0"/>
    <box frame="3" keyframe="1" outside="0" occluded="0" xtl="25" ytl="10" xbr="125" ybr="110" z_order="0"/>
  </track>
  <track id="1" label="car" source="file">
    <box frame="0" keyframe="1" outside="0" occluded="0" xtl="300" ytl="100" xbr="400" ybr="200" z_order="0"/>
    <box frame="1" keyframe="1" outside="1" occluded="0" xtl="300" ytl="100" xbr="400" ybr="200" z_order="0"/>
  </track>
</annotations>
"""

PRED_XML = """<?xml version="1.0" encoding="utf-8"?>
<annotations>
  <version>1.1</version>
  <meta><task><size>4</size></task></meta>
  <track id="10" label="car" source="file">
    <box frame="0" keyframe="1" outside="0" occluded="0" xtl="10" ytl="10" xbr="110" ybr="110" z_order="0"/>
    <box frame="1" keyframe="1" outside="1" occluded="0" xtl="10" ytl="10" xbr="110" ybr="110" z_order="0"/>
  </track>
  <track id="11" label="car" source="file">
    <box frame="2" keyframe="1" outside="0" occluded="0" xtl="20" ytl="10" xbr="120" ybr="110" z_order="0"/>
    <box frame="3" keyframe="1" outside="0" occluded="0" xtl="25" ytl="10" xbr="125" ybr="110" z_order="0"/>
  </track>
</annotations>
"""


class EvalBenchmarkTests(unittest.TestCase):
    def test_detects_id_switch_track_break_and_missed_track(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ref = root / 'ref.xml'
            pred = root / 'pred.xml'
            ref.write_text(REF_XML, encoding='utf-8')
            pred.write_text(PRED_XML, encoding='utf-8')

            res = evaluate(ref, pred, label='car', iou_thresh=0.5)
            self.assertEqual(res['tp'], 3)
            self.assertEqual(res['fp'], 0)
            self.assertEqual(res['fn'], 2)
            self.assertEqual(res['id_switches'], 1)
            self.assertEqual(res['track_breaks'], 1)
            self.assertEqual(res['missed_ref_tracks'], 1)
            self.assertEqual(res['missed_ref_track_ids'], [1])


if __name__ == '__main__':
    unittest.main()
