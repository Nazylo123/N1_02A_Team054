"""Run YOLO + ByteTrack on one ordered image sequence."""
import argparse
import csv
import json
import math
import platform
import shutil
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter


FIELDS = ('sequence_id', 'frame_index', 'track_id', 'class', 'x1', 'y1', 'x2', 'y2', 'confidence')


@dataclass(frozen=True)
class Frame:
    sequence: str
    index: int
    source: int
    name: str
    width: int
    height: int
    fps: float


def load_manifest(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        frames = [Frame(row['sequence_id'], int(row['frame_index']), int(row['source_frame']), row['filename'],
                        int(row['width']), int(row['height']), float(row['fps'])) for row in csv.DictReader(stream)]
    if not frames:
        raise ValueError('Manifest is empty')
    first = frames[0]
    if not first.sequence or min(first.width, first.height) <= 0 or not math.isfinite(first.fps) or first.fps <= 0:
        raise ValueError('Invalid sequence metadata')
    names = set()
    for i, frame in enumerate(frames):
        if (frame.sequence, frame.width, frame.height, frame.fps) != (first.sequence, first.width, first.height, first.fps):
            raise ValueError('Expected one sequence with constant dimensions and FPS')
        if frame.index != i or frame.source != first.source + i:
            raise ValueError('Expected ordered, consecutive frames starting at index 0')
        if not frame.name or frame.name in {'.', '..'} or any(c in frame.name for c in '/\\:') or frame.name.casefold() in names:
            raise ValueError(f'Invalid or repeated basename: {frame.name!r}')
        names.add(frame.name.casefold())
    return frames


def is_ego_hood_box(x1, y1, x2, y2, width, height,
                    min_width_ratio=0.80, min_y1_ratio=0.55, min_y2_ratio=0.92):
    """Return True when a box matches an ego-vehicle hood/dashboard artifact at the bottom edge."""
    if width <= 0 or height <= 0:
        return False
    cx1 = max(0.0, min(float(width), float(x1)))
    cy1 = max(0.0, min(float(height), float(y1)))
    cx2 = max(0.0, min(float(width), float(x2)))
    cy2 = max(0.0, min(float(height), float(y2)))
    bw = cx2 - cx1
    bh = cy2 - cy1
    if bw <= 0 or bh <= 0:
        return False
    if (bw / width >= min_width_ratio) and (cy1 / height >= min_y1_ratio) and (cy2 / height >= min_y2_ratio):
        return True
    # Wide dashboard/hood artifact anchored at the very bottom edge (e.g. clip05 927x101 or clip03 850x200)
    if (bw / width >= 0.50) and (bw / bh >= 3.2) and (cy1 / height >= 0.65) and (cy2 / height >= 0.95):
        return True
    return False


def run(args):
    import cv2
    import lap  # Verify the tracker dependency before starting inference.
    import torch
    import ultralytics
    from ultralytics import YOLO

    frames = load_manifest(args.manifest)
    if not args.weights.is_file():
        raise ValueError(f'Local weights not found: {args.weights}')
    for frame in frames:
        if not (args.images / frame.name).is_file():
            raise ValueError(f'Missing frame: {frame.name}')
    tracker = getattr(args, 'tracker', None) or Path(ultralytics.__path__[0]) / 'cfg' / 'trackers' / 'bytetrack.yaml'
    if not tracker.is_file():
        raise ValueError(f'ByteTrack config not found: {tracker}')
    model = YOLO(str(args.weights.resolve()), task='detect')
    car_ids = [i for i, name in model.names.items() if name == 'car']
    if model.task != 'detect' or len(car_ids) != 1:
        raise ValueError('Expected detection weights with exactly one car class')

    args.out.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(tracker, args.out / 'bytetrack.yaml')
    shutil.copyfile(args.manifest, args.out / 'frames.csv')
    first = frames[0]
    rows = 0
    filtered_hood = 0
    id_set = set()
    empty = []
    conf = float(getattr(args, 'conf', 0.1))
    filter_ego_hood = bool(getattr(args, 'filter_ego_hood', False))
    start = perf_counter()
    with (args.out / 'tracking.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(FIELDS)
        for frame in frames:
            image = cv2.imread(str(args.images / frame.name))
            if image is None or image.shape[:2] != (frame.height, frame.width):
                raise ValueError(f'Unreadable frame or unexpected dimensions: {frame.name}')
            boxes = model.track(image, persist=True, tracker=str((args.out / 'bytetrack.yaml').resolve()),
                                classes=car_ids, conf=conf, imgsz=args.imgsz, device=args.device, verbose=False)[0].boxes
            if boxes is None or boxes.id is None or len(boxes) == 0:
                empty.append(frame.index)
                continue
            frame_rows = 0
            for x1, y1, x2, y2, track_id, confidence, cls in boxes.data.cpu().tolist():
                if int(cls) != car_ids[0]:
                    raise ValueError(f'Unexpected class on frame {frame.index}: {cls}')
                if filter_ego_hood and is_ego_hood_box(x1, y1, x2, y2, frame.width, frame.height):
                    filtered_hood += 1
                    continue
                writer.writerow((frame.sequence, frame.index, int(track_id), 'car', x1, y1, x2, y2, confidence))
                rows += 1
                frame_rows += 1
                id_set.add(int(track_id))
            if frame_rows == 0:
                empty.append(frame.index)

    summary = dict(sequence_id=first.sequence, frames_processed=len(frames), first_source_frame=first.source,
                   last_source_frame=frames[-1].source, width=first.width, height=first.height, fps=first.fps,
                   weights=args.weights.name, class_name='car', tracker='bytetrack.yaml', imgsz=args.imgsz, confidence=conf,
                   filter_ego_hood=filter_ego_hood, filtered_ego_hood_boxes=filtered_hood,
                   device=args.device, python=platform.python_version(), ultralytics=ultralytics.__version__,
                   torch=str(torch.__version__), opencv=cv2.__version__, lap=lap.__version__, tracking_rows=rows,
                   distinct_track_ids=len(id_set), empty_frame_indices=empty, seconds=round(perf_counter()-start, 3))
    (args.out / 'run.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('manifest', 'images', 'weights', 'out'):
        parser.add_argument(f'--{option}', type=Path, required=True)
    parser.add_argument('--device', default='cpu', help='cpu or CUDA device index (e.g. 0)')
    parser.add_argument('--imgsz', type=int, default=640, help='YOLO inference image size')
    parser.add_argument('--conf', type=float, default=0.1, help='YOLO detection confidence threshold')
    parser.add_argument('--tracker', type=Path, help='Local ByteTrack YAML; copied into the run directory')
    parser.add_argument('--filter-ego-hood', action='store_true',
                        help='Filter wide bottom-edge ego-vehicle hood/dashboard false positives')
    args = parser.parse_args()
    if args.imgsz <= 0 or args.imgsz % 32:
        parser.error('--imgsz must be a positive multiple of 32')
    if not (0.0 < args.conf <= 1.0):
        parser.error('--conf must be in (0, 1]')
    try:
        run(args)
    except (OSError, ValueError, KeyError, ImportError) as exc:
        parser.exit(1, f'Error: {exc}\n')


if __name__ == '__main__':
    main()
