"""Compare two CVAT for video 1.1 XML/ZIP files to compute N1-02A benchmark metrics.

Computes:
- Detection/box agreement: TP, FP, FN, Precision, Recall, F1, Mean IoU
- Tracking continuity: ID switches (separate from track breaks)
- Estimated redraws (missed reference tracks + newly added box segments)
"""
import argparse
import json
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile


def read_xml_bytes(path):
    if path.suffix.lower() == '.zip':
        with ZipFile(path, 'r') as zf:
            xml_names = [n for n in zf.namelist() if n.lower().endswith('.xml')]
            if not xml_names:
                raise ValueError(f'No XML file found inside {path}')
            return zf.read(xml_names[0])
    return path.read_bytes()


def parse_cvat_tracks(path, label_filter='car'):
    """Return dict: frame_index -> list of {'track_id': int, 'bbox': (x1, y1, x2, y2)}.
    Handles CVAT keyframe interpolation between visible keyframes until outside="1".
    """
    root = ET.fromstring(read_xml_bytes(path))
    size_el = root.find('.//size')
    total_frames = int(size_el.text) if size_el is not None and size_el.text else 0

    frames = defaultdict(list)
    track_frames = defaultdict(set)

    for tr in root.findall('track'):
        if label_filter and tr.attrib.get('label') != label_filter:
            continue
        tid = int(tr.attrib['id'])
        boxes = sorted(tr.findall('box'), key=lambda b: int(b.attrib['frame']))
        if not boxes:
            continue

        # Expand keyframes if non-keyframe boxes are omitted
        by_frame = {}
        for b in boxes:
            f = int(b.attrib['frame'])
            by_frame[f] = (
                int(b.attrib.get('outside', '0')),
                float(b.attrib['xtl']),
                float(b.attrib['ytl']),
                float(b.attrib['xbr']),
                float(b.attrib['ybr']),
            )

        sorted_f = sorted(by_frame.keys())
        for i, f in enumerate(sorted_f):
            outside, x1, y1, x2, y2 = by_frame[f]
            if outside == 1:
                continue
            frames[f].append({'track_id': tid, 'bbox': (x1, y1, x2, y2)})
            track_frames[tid].add(f)

            # Linear interpolation to next keyframe if gap exists and next box is visible
            if i + 1 < len(sorted_f):
                nf = sorted_f[i + 1]
                nout, nx1, ny1, nx2, ny2 = by_frame[nf]
                if nf > f + 1 and nout == 0:
                    span = nf - f
                    for mid in range(f + 1, nf):
                        t = (mid - f) / span
                        mb = (
                            x1 + (nx1 - x1) * t,
                            y1 + (ny1 - y1) * t,
                            x2 + (nx2 - x2) * t,
                            y2 + (ny2 - y2) * t,
                        )
                        frames[mid].append({'track_id': tid, 'bbox': mb})
                        track_frames[tid].add(mid)
            elif total_frames > 0 and f + 1 < total_frames:
                # If last box has outside=0 and CVAT file didn't write trailing boxes, do not extrapolate
                pass

    return frames, track_frames


def compute_iou(a, b):
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    denom = area_a + area_b - inter
    return inter / denom if denom > 0 else 0.0


def evaluate(ref_path, pred_path, label='car', iou_thresh=0.5):
    ref_frames, ref_tracks = parse_cvat_tracks(ref_path, label_filter=label)
    pred_frames, pred_tracks = parse_cvat_tracks(pred_path, label_filter=label)

    all_frames = sorted(set(ref_frames.keys()) | set(pred_frames.keys()))
    tp = fp = fn = 0
    iou_sum = 0.0

    last_match = {}       # ref_tid -> (frame, pred_tid)
    matched_ref_tids = set()
    id_switches = 0
    track_breaks = 0
    id_switch_events = []
    fn_by_ref_track = defaultdict(list)

    for f in all_frames:
        r_list = ref_frames.get(f, [])
        p_list = pred_frames.get(f, [])

        pairs = []
        for ri, r in enumerate(r_list):
            for pi, p in enumerate(p_list):
                iou = compute_iou(r['bbox'], p['bbox'])
                if iou >= iou_thresh:
                    pairs.append((iou, ri, pi))
        pairs.sort(reverse=True)

        used_r, used_p = set(), set()
        for iou, ri, pi in pairs:
            if ri in used_r or pi in used_p:
                continue
            used_r.add(ri)
            used_p.add(pi)
            tp += 1
            iou_sum += iou

            r_tid = r_list[ri]['track_id']
            p_tid = p_list[pi]['track_id']
            matched_ref_tids.add(r_tid)

            if r_tid in last_match:
                prev_f, prev_p = last_match[r_tid]
                had_gap = any(mid in ref_tracks[r_tid] for mid in range(prev_f + 1, f))
                if had_gap:
                    track_breaks += 1
                if p_tid != prev_p:
                    id_switches += 1
                    id_switch_events.append({
                        'frame': f,
                        'ref_track_id': r_tid,
                        'prev_pred_id': prev_p,
                        'new_pred_id': p_tid,
                        'after_gap': had_gap,
                    })
            last_match[r_tid] = (f, p_tid)

        for ri, r in enumerate(r_list):
            if ri not in used_r:
                fn += 1
                fn_by_ref_track[r['track_id']].append(f)
        fp += len(p_list) - len(used_p)

    # Missed entire reference tracks (must be drawn from scratch)
    missed_tracks = sorted(set(ref_tracks.keys()) - matched_ref_tids)

    # Count distinct contiguous FN segments per ref track (rough proxy for redraw actions)
    fn_segments = 0
    for r_tid, f_list in fn_by_ref_track.items():
        f_list.sort()
        prev = None
        for f in f_list:
            if prev is None or f != prev + 1:
                fn_segments += 1
            prev = f

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    mean_iou = iou_sum / tp if tp else 0.0

    return {
        'ref_file': str(ref_path),
        'pred_file': str(pred_path),
        'label': label,
        'iou_threshold': iou_thresh,
        'frames_evaluated': len(all_frames),
        'ref_tracks': len(ref_tracks),
        'pred_tracks': len(pred_tracks),
        'tp': tp,
        'fp': fp,
        'fn': fn,
        'precision': round(precision, 4),
        'recall': round(recall, 4),
        'f1': round(f1, 4),
        'mean_iou': round(mean_iou, 4),
        'id_switches': id_switches,
        'track_breaks': track_breaks,
        'missed_ref_tracks': len(missed_tracks),
        'missed_ref_track_ids': missed_tracks,
        'fn_segments_proxy_redraws': fn_segments,
        'id_switch_events': id_switch_events[:25],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ref', type=Path, required=True, help='Reference/reviewed CVAT XML or ZIP')
    parser.add_argument('--pred', type=Path, required=True, help='Prelabel/candidate CVAT XML or ZIP')
    parser.add_argument('--label', default='car', help='Class label to evaluate (default: car)')
    parser.add_argument('--iou', type=float, default=0.5, help='IoU matching threshold (default: 0.5)')
    parser.add_argument('--out', type=Path, help='Optional JSON report output path')
    args = parser.parse_args()

    result = evaluate(args.ref, args.pred, label=args.label, iou_thresh=args.iou)
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + '\n', encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
