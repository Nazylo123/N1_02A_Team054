"""Convert YOLO + ByteTrack tracking.csv into CVAT for video 1.1 XML."""
import argparse
import csv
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


def resolve_track_label(items):
    """Choose a track's CVAT label by majority frame count (tie-break: total confidence, then first seen)."""
    counts = defaultdict(int)
    conf_sums = defaultdict(float)
    first_idx = {}
    for idx, item in enumerate(items):
        cls = item['class']
        counts[cls] += 1
        conf_sums[cls] += float(item.get('confidence', 0.0))
        if cls not in first_idx:
            first_idx[cls] = idx
    return max(
        counts.keys(),
        key=lambda cls: (counts[cls], conf_sums[cls], -first_idx[cls]),
    )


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


def build_cvat_xml(frames, tracks, allowed_classes=None, filter_ego_hood=False):
    total_frames = len(frames)
    width = frames[0].width
    height = frames[0].height
    seq_id = frames[0].sequence

    labels_seen = set()
    filtered_tracks = {}
    track_labels = {}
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
        if valid:
            resolved_label = resolve_track_label(valid)
            filtered_tracks[tid] = valid
            track_labels[tid] = resolved_label
            labels_seen.add(resolved_label)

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
    for new_tid, (orig_tid, items) in enumerate(sorted(filtered_tracks.items())):
        label = track_labels[orig_tid]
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


def convert(tracking_csv, manifest_csv, out_path, classes=None, also_zip=False, filter_ego_hood=False):
    frames = load_manifest(manifest_csv)
    tracks = load_tracking_csv(tracking_csv)
    xml_bytes = build_cvat_xml(
        frames,
        tracks,
        allowed_classes=set(classes) if classes else None,
        filter_ego_hood=filter_ego_hood,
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
    args = parser.parse_args()
    n_tracks, n_frames = convert(
        args.tracking,
        args.manifest,
        args.out,
        classes=args.classes,
        also_zip=args.zip,
        filter_ego_hood=args.filter_ego_hood,
    )
    print(f'Converted {n_tracks} tracks across {n_frames} frames -> {args.out}')


if __name__ == '__main__':
    main()
