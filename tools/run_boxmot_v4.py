"""Run V4 SOTA BoxMOT trackers (DeepOcSort, BoostTrack, BotSort + OSNet ReID)
paired with fine-tuned YOLO26m (BDD100K car) on clip05 & clip03.
"""
import csv
import json
import sys
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
from ultralytics import YOLO
from boxmot import (
    BoostTrack, BoostTrackConfig,
    BotSort, BotSortConfig,
    DeepOcSort, DeepOcSortConfig,
    ReIDConfig,
)

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from src.track import FIELDS, is_ego_hood_box, load_manifest
from src.to_cvat import convert
from src.eval_benchmark import evaluate


def detect_sequence(model, frames, images_dir, imgsz=960, conf=0.15, min_area=220.0):
    """Run fine-tuned YOLO26m once per clip and cache filtered detections + images."""
    car_ids = [i for i, name in model.names.items() if name == 'car']
    cached = []
    t0 = perf_counter()
    for fr in frames:
        img = cv2.imread(str(images_dir / fr.name))
        res = model.predict(img, classes=car_ids, conf=conf, imgsz=imgsz, device=0, verbose=False)[0].boxes
        dets = []
        if res is not None and len(res) > 0:
            for x1, y1, x2, y2, score, cls in res.data.cpu().tolist():
                if is_ego_hood_box(x1, y1, x2, y2, fr.width, fr.height):
                    continue
                if (x2 - x1) * (y2 - y1) < min_area:
                    continue
                dets.append([x1, y1, x2, y2, score, 0.0])
        arr = np.array(dets, dtype=np.float32) if dets else np.empty((0, 6), dtype=np.float32)
        cached.append((fr, img, arr))
    return cached, round(perf_counter() - t0, 2)


def build_trackers(reid):
    return {
        'V4_DeepOcSort_OSNet': lambda: DeepOcSort(
            config=DeepOcSortConfig(
                max_age=60,
                min_hits=2,
                det_thresh=0.45,
                iou_threshold=0.25,
                use_embeddings=True,
                use_cmc=True,
                cmc_method='sof',
            ),
            reid=reid,
        ),
        'V4_BoostTrack_OSNet': lambda: BoostTrack(
            config=BoostTrackConfig(
                max_age=60,
                min_hits=2,
                det_thresh=0.45,
                min_box_area=200,
                aspect_ratio_thresh=5.0,
                use_embeddings=True,
                use_cmc=True,
                cmc_method='sof',
            ),
            reid=reid,
        ),
        'V4_BotSort_OSNet': lambda: BotSort(
            config=BotSortConfig(
                max_age=60,
                max_lost_frames=60,
                min_hits=2,
                track_high_thresh=0.45,
                track_low_thresh=0.15,
                new_track_thresh=0.55,
                det_thresh=0.15,
                match_thresh=0.85,
                use_embeddings=True,
                use_cmc=True,
                cmc_method='sof',
            ),
            reid=reid,
        ),
    }


def main():
    weights = REPO / 'weights' / 'yolo26m_bdd100k_car_best.pt'
    model = YOLO(str(weights), task='detect')
    reid = ReIDConfig(model='osnet-x0-25-msmt17', device='cuda:0', allow_download=True)
    trackers = build_trackers(reid)

    out_root = REPO / 'runs' / 'v4-boxmot'
    out_root.mkdir(parents=True, exist_ok=True)
    results = []

    for clip in ('clip05', 'clip03'):
        man_path = REPO / 'runs' / 'bench' / clip / 'frames.csv'
        img_dir = REPO / 'runs' / 'bench' / clip / 'images'
        frames = load_manifest(man_path)
        cached, det_sec = detect_sequence(model, frames, img_dir, imgsz=960, conf=0.15, min_area=220.0)
        print(f'\n=== {clip}: detected {sum(len(c[2]) for c in cached)} boxes in {det_sec}s ===')

        for tname, factory in trackers.items():
            tracker = factory()
            t0 = perf_counter()
            run_dir = out_root / f'{clip}_{tname}'
            run_dir.mkdir(parents=True, exist_ok=True)
            csv_path = run_dir / 'tracking.csv'

            rows = []
            for fr, img, dets in cached:
                tracks = tracker.update(dets, img)
                if tracks is None or len(tracks) == 0:
                    continue
                for tr in tracks:
                    x1, y1, x2, y2, tid, conf_v = float(tr[0]), float(tr[1]), float(tr[2]), float(tr[3]), int(tr[4]), float(tr[5])
                    rows.append((fr.sequence, fr.index, tid, 'car', x1, y1, x2, y2, conf_v))
            trk_sec = round(perf_counter() - t0, 2)

            with csv_path.open('w', encoding='utf-8', newline='') as f:
                w = csv.writer(f)
                w.writerow(FIELDS)
                w.writerows(rows)

            xml_path = run_dir / f'{clip}_{tname}.xml'
            ntr, _ = convert(csv_path, man_path, xml_path, classes=['car'], also_zip=True, filter_ego_hood=True, min_track_len=2, stitch_gap=0)
            for ref_tag in ('ai_reviewed', 'manual_reviewed'):
                ref_zip = REPO / 'annotations' / 'reviewed' / f'{clip}_{ref_tag}.zip'
                r = evaluate(ref_zip, xml_path)
                results.append({'tracker': tname, 'clip': clip, 'ref': ref_tag, 'tracks': ntr, 'det_s': det_sec, 'trk_s': trk_sec, **r})
            r_ai = results[-2]
            r_mn = results[-1]
            print(
                f"{tname:21s} ({trk_sec:4.1f}s, tr={ntr:2d}) | "
                f"vs AI: P={r_ai['precision']*100:5.1f}% R={r_ai['recall']*100:5.1f}% F1={r_ai['f1']*100:5.1f}% IoU={r_ai['mean_iou']*100:4.1f}% IDSW={r_ai['id_switches']:2d} BRK={r_ai['track_breaks']:2d} | "
                f"vs MAN: P={r_mn['precision']*100:5.1f}% R={r_mn['recall']*100:5.1f}% F1={r_mn['f1']*100:5.1f}% IDSW={r_mn['id_switches']:2d} BRK={r_mn['track_breaks']:2d}"
            )

    out_json = REPO / 'reports' / 'v4_boxmot_eval.json'
    out_json.write_text(json.dumps(results, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'\nSaved report -> {out_json}')


if __name__ == '__main__':
    main()
