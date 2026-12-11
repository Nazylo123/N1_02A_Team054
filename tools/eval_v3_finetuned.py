"""Evaluate fine-tuned V3 YOLO26m weights on clip05 & clip03 and compare vs V1/V2.5."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from src.eval_benchmark import evaluate
from src.to_cvat import convert


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--weights', type=Path, default=REPO / 'weights' / 'yolo26m_bdd100k_car_best.pt')
    parser.add_argument('--tracker', type=Path, default=REPO / 'configs' / 'botsort-v3-finetuned.yaml')
    parser.add_argument('--imgsz', type=int, default=960)
    parser.add_argument('--stitch-gap', type=int, default=3)
    args = parser.parse_args()

    if not args.weights.is_file():
        raise SystemExit(f'Missing weights: {args.weights}\nHay copy file best.pt tu Google Colab vao weights/ truoc.')

    out_root = REPO / 'runs' / 'v3-finetuned'
    out_root.mkdir(parents=True, exist_ok=True)
    results = []

    for clip in ('clip05', 'clip03'):
        run_dir = out_root / f'{clip}_V3_m960_botsort'
        if not (run_dir / 'tracking.csv').is_file():
            cmd = [
                sys.executable, '-m', 'src.track',
                '--manifest', str(REPO / 'runs' / 'bench' / clip / 'frames.csv'),
                '--images', str(REPO / 'runs' / 'bench' / clip / 'images'),
                '--weights', str(args.weights),
                '--tracker', str(args.tracker),
                '--imgsz', str(args.imgsz),
                '--device', '0',
                '--filter-ego-hood',
                '--out', str(run_dir),
            ]
            print(f'\n>>> Running V3 fine-tuned on {clip}...')
            proc = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True)
            if proc.returncode != 0:
                raise SystemExit(f'FAILED on {clip}:\n{proc.stderr}')
            print(proc.stdout.strip())

        xml_path = run_dir / f'{clip}_V3_finetuned.xml'
        n_tr, _ = convert(
            run_dir / 'tracking.csv',
            run_dir / 'frames.csv',
            xml_path,
            classes=['car'],
            also_zip=True,
            filter_ego_hood=True,
            min_track_len=2,
            stitch_gap=args.stitch_gap,
        )
        for ref_tag in ('ai_reviewed', 'manual_reviewed'):
            ref_zip = REPO / 'annotations' / 'reviewed' / f'{clip}_{ref_tag}.zip'
            r = evaluate(ref_zip, xml_path)
            results.append({'clip': clip, 'ref': ref_tag, 'emitted_tracks': n_tr, **r})
            print(
                f"V3 {clip} vs {ref_tag:15s} | tr={n_tr:2d} | "
                f"P={r['precision']*100:5.1f}% R={r['recall']*100:5.1f}% F1={r['f1']*100:5.1f}% "
                f"IoU={r['mean_iou']*100:5.1f}% | IDSW={r['id_switches']:2d} BRK={r['track_breaks']:2d} MISS={r['missed_ref_tracks']:2d}"
            )

    out_json = REPO / 'reports' / 'v3_finetuned_eval.json'
    out_json.write_text(json.dumps(results, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'\nSaved report -> {out_json}')


if __name__ == '__main__':
    main()
