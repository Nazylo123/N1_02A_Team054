"""Run controlled accuracy sweep (V2 / BoT-SORT / YOLO26l) on clip05 & clip03 and compare vs V1."""
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from src.eval_benchmark import evaluate
from src.to_cvat import convert

WEIGHTS = {
    'yolo26m.pt': 'https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26m.pt',
    'yolo26l.pt': 'https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26l.pt',
}

EXPERIMENTS = [
    ('V2_m960_bytetrack', 'yolo26m.pt', 960, 'configs/bytetrack-v2-m960.yaml'),
    ('V2_m960_botsort', 'yolo26m.pt', 960, 'configs/botsort-v2-m960.yaml'),
    ('V2_l960_bytetrack', 'yolo26l.pt', 960, 'configs/bytetrack-v2-m960.yaml'),
    ('V2_l960_botsort', 'yolo26l.pt', 960, 'configs/botsort-v2-m960.yaml'),
]

CLIPS = ['clip05', 'clip03']


def ensure_weights():
    wdir = REPO / 'weights'
    wdir.mkdir(exist_ok=True)
    for name, url in WEIGHTS.items():
        dst = wdir / name
        if not dst.is_file():
            print(f'Downloading {name}...')
            urllib.request.urlretrieve(url, dst)
            print(f'  Saved {dst} ({dst.stat().st_size / 1e6:.1f} MB)')


def main():
    ensure_weights()
    sweep_root = REPO / 'runs' / 'v2-sweep'
    sweep_root.mkdir(parents=True, exist_ok=True)

    results = []

    # Baseline V1 reference rows
    for clip in CLIPS:
        v1_xml = REPO / 'annotations' / 'prelabel' / f'{clip}_prelabel_m640.xml'
        for ref_tag in ('ai_reviewed', 'manual_reviewed'):
            ref_zip = REPO / 'annotations' / 'reviewed' / f'{clip}_{ref_tag}.zip'
            r = evaluate(ref_zip, v1_xml)
            results.append({'exp': 'V1_m640_baseline', 'clip': clip, 'ref': ref_tag, 'min_len': 1, **r})

    # Run new experiments
    for exp_name, wname, imgsz, tracker_cfg in EXPERIMENTS:
        for clip in CLIPS:
            out_dir = sweep_root / f'{clip}_{exp_name}'
            manifest = REPO / 'runs' / 'bench' / clip / 'frames.csv'
            images = REPO / 'runs' / 'bench' / clip / 'images'
            if not (out_dir / 'tracking.csv').is_file():
                cmd = [
                    sys.executable, '-m', 'src.track',
                    '--manifest', str(manifest),
                    '--images', str(images),
                    '--weights', str(REPO / 'weights' / wname),
                    '--tracker', str(REPO / tracker_cfg),
                    '--imgsz', str(imgsz),
                    '--device', '0',
                    '--filter-ego-hood',
                    '--out', str(out_dir),
                ]
                print(f'\n>>> Running {exp_name} on {clip}...')
                proc = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True)
                if proc.returncode != 0:
                    print('FAILED:', proc.stderr)
                    continue
                print(proc.stdout.strip())

            # Convert with min_track_len=1 and min_track_len=2
            for min_len in (1, 2):
                xml_path = out_dir / f'{clip}_{exp_name}_min{min_len}.xml'
                convert(
                    out_dir / 'tracking.csv',
                    out_dir / 'frames.csv',
                    xml_path,
                    classes=['car'],
                    also_zip=False,
                    filter_ego_hood=True,
                    min_track_len=min_len,
                )
                for ref_tag in ('ai_reviewed', 'manual_reviewed'):
                    ref_zip = REPO / 'annotations' / 'reviewed' / f'{clip}_{ref_tag}.zip'
                    r = evaluate(ref_zip, xml_path)
                    results.append({'exp': exp_name, 'clip': clip, 'ref': ref_tag, 'min_len': min_len, **r})

    out_json = REPO / 'reports' / 'v2_accuracy_sweep.json'
    out_json.write_text(json.dumps(results, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')

    print('\n=== SUMMARY (vs ai_reviewed) ===')
    print(f"{'Experiment':22s} | {'Clip':6s} | {'MinL':4s} | {'P':6s} | {'R':6s} | {'F1':6s} | {'IoU':6s} | {'IDSW':4s} | {'BRK':3s} | {'MISS':4s}")
    print('-' * 92)
    for r in results:
        if r['ref'] != 'ai_reviewed':
            continue
        print(
            f"{r['exp']:22s} | {r['clip']:6s} | {r['min_len']:4d} | "
            f"{r['precision']*100:5.1f}% | {r['recall']*100:5.1f}% | {r['f1']*100:5.1f}% | "
            f"{r['mean_iou']*100:5.1f}% | {r['id_switches']:4d} | {r['track_breaks']:3d} | {r['missed_ref_tracks']:4d}"
        )


if __name__ == '__main__':
    main()
