"""Convert YOLO + ByteTrack tracking.csv into CVAT for video 1.1 XML."""
import argparse
import csv
import math
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from src.track import is_ego_hood_box, load_manifest

LABEL_COLORS = {
    'car': '#2196f3',
    'truck': '#ff7043',
    'bus': '#ffc107',
    'pedestrian': '#66bb6a',
    'motor': '#ab47bc',
    'bicycle': '#26c6da',
    'rider': '#ec407a',
    'traffic_sign': '#8d6e63',
    'traffic_light': '#ef5350',
    'train': '#78909c',
}


def clamp(val, lo, hi):
    return max(lo, min(hi, val))


def load_tracking_csv(path):
    tracks = defaultdict(list)
    with path.open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            track_id = int(row['track_id'])
            tracks[track_id].append({
                'sequence_id': row['sequence_id'],
                'frame_index': int(row['frame_index']),
                'track_id': track_id,
                'class': row['class'].strip(),
                'x1': float(row['x1']),
                'y1': float(row['y1']),
                'x2': float(row['x2']),
                'y2': float(row['y2']),
                'confidence': float(row['confidence']),
            })
    for tid in tracks:
        tracks[tid].sort(key=lambda r: r['frame_index'])
    return tracks


def _box_stats(item):
    w = max(1.0, item['x2'] - item['x1'])
    h = max(1.0, item['y2'] - item['y1'])
    cx = 0.5 * (item['x1'] + item['x2'])
    cy = 0.5 * (item['y1'] + item['y2'])
    diag = math.hypot(w, h)
    return cx, cy, w, h, diag


def stitch_tracklets(tracks, max_gap=10):
    """Merge short-gap non-overlapping tracklets that belong to the same vehicle
    (especially distant small cars whose IoU drops to 0 across 1-10 missing frames at 5 FPS).
    """
    if max_gap <= 0 or len(tracks) <= 1:
        return tracks

    # Work on mutable dict of tid -> sorted list of detections
    pool = {tid: list(items) for tid, items in tracks.items() if items}

    while True:
        best_pair = None
        best_cost = float('inf')
        tids = sorted(pool.keys())

        for tid_a in tids:
            items_a = pool[tid_a]
            last_a = items_a[-1]
            cls_a = last_a['class']
            ax, ay, aw, ah, adiag = _box_stats(last_a)

            # Estimate damped velocity from last up to 3 frames of track A
            vx = vy = 0.0
            if len(items_a) >= 2:
                prev_a = items_a[max(0, len(items_a) - 3)]
                dt = last_a['frame_index'] - prev_a['frame_index']
                if dt > 0:
                    px0, py0, _, _, _ = _box_stats(prev_a)
                    vx = (ax - px0) / dt
                    vy = (ay - py0) / dt

            for tid_b in tids:
                if tid_a == tid_b:
                    continue
                items_b = pool[tid_b]
                first_b = items_b[0]
                if first_b['class'] != cls_a:
                    continue
                gap = first_b['frame_index'] - last_a['frame_index']
                if gap < 1 or gap > max_gap:
                    continue

                bx, by, bw, bh, bdiag = _box_stats(first_b)
                w_ratio = max(aw, bw) / min(aw, bw)
                h_ratio = max(ah, bh) / min(ah, bh)
                if w_ratio > 1.85 or h_ratio > 1.85:
                    continue

                # Predicted center with damped linear extrapolation
                step = min(gap, 4) * 0.5
                pred_x = ax + vx * step
                pred_y = ay + vy * step
                scale = max(adiag, bdiag, 25.0)
                norm_dist = math.hypot(bx - pred_x, by - pred_y) / scale
                raw_dist = math.hypot(bx - ax, by - ay) / scale
                dist = min(norm_dist, raw_dist)

                # Allow slightly larger normalized radius for small distant cars
                max_dist = (1.15 + 0.12 * gap) if max(aw, bw) <= 90.0 else (0.65 + 0.08 * gap)
                if dist > max_dist:
                    continue

                cost = dist + 0.08 * gap + 0.25 * (w_ratio - 1.0)
                if cost < best_cost:
                    best_cost = cost
                    best_pair = (tid_a, tid_b)

        if best_pair is None:
            break
        tid_a, tid_b = best_pair
        pool[tid_a].extend(pool.pop(tid_b))
        pool[tid_a].sort(key=lambda r: r['frame_index'])

    return pool


def build_cvat_xml(frames, tracks, allowed_classes=None, filter_ego_hood=False, min_track_len=1, stitch_gap=0):
    total_frames = len(frames)
    width = frames[0].width
    height = frames[0].height
    seq_id = frames[0].sequence

    labels_seen = set()
    filtered_tracks = {}
    for tid, items in sorted(tracks.items()):
        valid = []
        seen_frames = set()
        for item in items:
            if item['sequence_id'] != seq_id:
                raise ValueError(
                    f"Sequence mismatch: tracking.csv has {item['sequence_id']!r}, manifest has {seq_id!r}"
                )
            if not (0 <= item['frame_index'] < total_frames):
                raise ValueError(
                    f"frame_index {item['frame_index']} out of bounds [0, {total_frames - 1}]"
                )
            if allowed_classes and item['class'] not in allowed_classes:
                continue
            if item['frame_index'] in seen_frames:
                raise ValueError(f"Duplicate frame_index {item['frame_index']} for track {tid}")
            seen_frames.add(item['frame_index'])
            if filter_ego_hood and is_ego_hood_box(item['x1'], item['y1'], item['x2'], item['y2'], width, height):
                continue
            valid.append(item)
            labels_seen.add(item['class'])
        if valid:
            filtered_tracks[tid] = valid

    if stitch_gap > 0:
        filtered_tracks = stitch_tracklets(filtered_tracks, max_gap=stitch_gap)

    if min_track_len > 1:
        filtered_tracks = {tid: items for tid, items in filtered_tracks.items() if len(items) >= min_track_len}

    if not labels_seen:
        labels_seen = set(allowed_classes) if allowed_classes else {'car'}

    root = ET.Element('annotations')
    ET.SubElement(root, 'version').text = '1.1'

    meta = ET.SubElement(root, 'meta')
    task = ET.SubElement(meta, 'task')
    ET.SubElement(task, 'name').text = seq_id
    ET.SubElement(task, 'size').text = str(total_frames)
    ET.SubElement(task, 'mode').text = 'interpolation'
    ET.SubElement(task, 'overlap').text = '0'
    ET.SubElement(task, 'start_frame').text = '0'
    ET.SubElement(task, 'stop_frame').text = str(total_frames - 1)

    labels_el = ET.SubElement(task, 'labels')
    for lbl in sorted(labels_seen):
        l_el = ET.SubElement(labels_el, 'label')
        ET.SubElement(l_el, 'name').text = lbl
        ET.SubElement(l_el, 'color').text = LABEL_COLORS.get(lbl, '#2196f3')
        ET.SubElement(l_el, 'type').text = 'rectangle'
        ET.SubElement(l_el, 'attributes')

    orig = ET.SubElement(task, 'original_size')
    ET.SubElement(orig, 'width').text = str(width)
    ET.SubElement(orig, 'height').text = str(height)

    # Emit tracks with explicit outside="1" on gap/termination frames
    # so CVAT does not interpolate phantom boxes when a car disappears.
    for new_tid, (_, items) in enumerate(sorted(filtered_tracks.items())):
        label = items[0]['class']
        track_el = ET.SubElement(root, 'track', {
            'id': str(new_tid),
            'label': label,
            'source': 'file',
        })
        for idx, item in enumerate(items):
            xtl = clamp(item['x1'], 0.0, float(width))
            ytl = clamp(item['y1'], 0.0, float(height))
            xbr = clamp(item['x2'], 0.0, float(width))
            ybr = clamp(item['y2'], 0.0, float(height))
            if xbr <= xtl or ybr <= ytl:
                continue
            ET.SubElement(track_el, 'box', {
                'frame': str(item['frame_index']),
                'keyframe': '1',
                'outside': '0',
                'occluded': '0',
                'xtl': f'{xtl:.2f}',
                'ytl': f'{ytl:.2f}',
                'xbr': f'{xbr:.2f}',
                'ybr': f'{ybr:.2f}',
                'z_order': '0',
            })
            next_frame = items[idx + 1]['frame_index'] if idx + 1 < len(items) else None
            gap_frame = item['frame_index'] + 1
            if gap_frame < total_frames and (next_frame is None or next_frame > gap_frame):
                ET.SubElement(track_el, 'box', {
                    'frame': str(gap_frame),
                    'keyframe': '1',
                    'outside': '1',
                    'occluded': '0',
                    'xtl': f'{xtl:.2f}',
                    'ytl': f'{ytl:.2f}',
                    'xbr': f'{xbr:.2f}',
                    'ybr': f'{ybr:.2f}',
                    'z_order': '0',
                })

    ET.indent(root, space='  ')
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)


def convert(tracking_csv, manifest_csv, out_path, classes=None, also_zip=False,
            filter_ego_hood=False, min_track_len=1, stitch_gap=0):
    frames = load_manifest(manifest_csv)
    tracks = load_tracking_csv(tracking_csv)
    xml_bytes = build_cvat_xml(
        frames,
        tracks,
        allowed_classes=set(classes) if classes else None,
        filter_ego_hood=filter_ego_hood,
        min_track_len=min_track_len,
        stitch_gap=stitch_gap,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(xml_bytes)
    if also_zip:
        zip_path = out_path.with_suffix('.zip')
        with ZipFile(zip_path, 'w', compression=ZIP_DEFLATED) as zf:
            zf.writestr('annotations.xml', xml_bytes)
    emitted_tracks = len(ET.fromstring(xml_bytes).findall('track'))
    return emitted_tracks, len(frames)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tracking', type=Path, required=True, help='Path to tracking.csv')
    parser.add_argument('--manifest', type=Path, required=True, help='Path to frames.csv')
    parser.add_argument('--out', type=Path, required=True, help='Output CVAT XML path (e.g. annotations/prelabel/clip05.xml)')
    parser.add_argument('--classes', nargs='*', default=['car'], help='Allowed class names (default: car)')
    parser.add_argument('--zip', action='store_true', help='Also create a .zip containing annotations.xml for CVAT upload')
    parser.add_argument('--filter-ego-hood', action='store_true',
                        help='Filter wide bottom-edge ego-vehicle hood/dashboard false positives')
    parser.add_argument('--min-track-len', type=int, default=1,
                        help='Drop short noise tracks with fewer than N visible boxes (default: 1)')
    parser.add_argument('--stitch-gap', type=int, default=0,
                        help='Stitch broken tracklets separated by up to N frames (0 = disabled, recommended 8-10)')
    args = parser.parse_args()
    n_tracks, n_frames = convert(
        args.tracking,
        args.manifest,
        args.out,
        classes=args.classes,
        also_zip=args.zip,
        filter_ego_hood=args.filter_ego_hood,
        min_track_len=args.min_track_len,
        stitch_gap=args.stitch_gap,
    )
    print(f'Converted {n_tracks} tracks across {n_frames} frames -> {args.out}')


if __name__ == '__main__':
    main()
