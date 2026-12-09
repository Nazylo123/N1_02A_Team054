"""Pack images, CVAT label schema, and optional prelabel XML into a Team054 source.zip bundle."""
import argparse
import csv
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

ASSIGNMENT_RE = re.compile(r'^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$')
IMAGE_RE = re.compile(r'^[A-Za-z0-9._-]+\.(?:jpg|jpeg|png)$', re.IGNORECASE)
MAX_ZIP_BYTES = 50 * 1024 * 1024  # Supabase Free tier bucket limit


def load_frames(images_dir: Path, manifest_path: Path | None = None) -> list[Path]:
    if manifest_path is not None:
        frames = []
        with manifest_path.open('r', encoding='utf-8', newline='') as fh:
            for row in csv.DictReader(fh):
                fname = (row.get('filename') or '').strip()
                if not IMAGE_RE.fullmatch(fname):
                    raise ValueError(f'Tên ảnh không hợp lệ trong manifest: {fname}')
                fpath = images_dir / fname
                if not fpath.is_file():
                    raise ValueError(f'Thiếu ảnh trong thư mục nguồn: {fpath}')
                frames.append(fpath)
    else:
        frames = sorted(
            [p for p in images_dir.iterdir() if p.is_file() and IMAGE_RE.fullmatch(p.name)],
            key=lambda p: p.name,
        )

    if not 1 <= len(frames) <= 500:
        raise ValueError(f'Số lượng ảnh phải từ 1 đến 500 (hiện có {len(frames)})')
    names = [p.name for p in frames]
    if names != sorted(set(names)):
        raise ValueError('Danh sách tên ảnh phải duy nhất và tăng dần theo thứ tự từ điển (lexicographical)')
    return frames


def load_labels(labels_path: Path) -> list[dict]:
    raw = json.loads(labels_path.read_text(encoding='utf-8'))
    if not isinstance(raw, list) or not raw:
        raise ValueError('File labels JSON phải là mảng không rỗng')
    cleaned = []
    for item in raw:
        if not isinstance(item, dict) or not isinstance(item.get('name'), str) or not item['name'].strip():
            raise ValueError('Mỗi phần tử trong labels JSON phải có trường "name"')
        entry = {
            'name': item['name'].strip(),
            'type': item.get('type', 'rectangle'),
            'attributes': item.get('attributes', []),
        }
        if item.get('color'):
            entry['color'] = item['color']
        cleaned.append(entry)
    return cleaned


def validate_prelabel_xml(xml_bytes: bytes, frame_count: int, label_names: set[str]) -> int:
    if re.search(rb'<!\s*(?:DOCTYPE|ENTITY)', xml_bytes, re.I) or b'\x00' in xml_bytes:
        raise ValueError('XML chứa cấu trúc không được hỗ trợ')
    root = ET.fromstring(xml_bytes)
    tracks = root.findall('track')
    if root.tag != 'annotations' or not tracks or root.findall('image'):
        raise ValueError('XML không đúng chuẩn CVAT for video 1.1 hoặc không có track')
    size_text = root.findtext('meta/task/size')
    if size_text is not None and size_text != str(frame_count):
        raise ValueError(f'meta/task/size ({size_text}) khác số ảnh ({frame_count})')
    for track in tracks:
        label = track.get('label')
        if label not in label_names:
            raise ValueError(f'Track có nhãn "{label}" không nằm trong labels JSON')
        boxes = track.findall('box')
        if not boxes:
            raise ValueError(f'Track id={track.get("id")} không có box')
        for box in boxes:
            frame = int(box.get('frame', '-1'))
            if not 0 <= frame < frame_count:
                raise ValueError(f'Box có frame={frame} ngoài phạm vi 0..{frame_count - 1}')
    return len(tracks)


def pack_bundle(
    *,
    images_dir: Path,
    labels_path: Path,
    assignment_id: str,
    out_path: Path,
    xml_path: Path | None = None,
    manifest_path: Path | None = None,
    clip_name: str = '',
    max_bytes: int = MAX_ZIP_BYTES,
) -> dict:
    if not ASSIGNMENT_RE.fullmatch(assignment_id):
        raise ValueError(f'assignment_id không hợp lệ: {assignment_id}')
    frames = load_frames(images_dir, manifest_path)
    labels = load_labels(labels_path)
    label_names = {l['name'] for l in labels}

    xml_bytes = None
    track_count = 0
    if xml_path is not None:
        xml_bytes = xml_path.read_bytes()
        track_count = validate_prelabel_xml(xml_bytes, len(frames), label_names)

    mode = 'ai_assisted' if xml_bytes is not None else 'manual'
    meta = {
        'version': 2,
        'assignmentId': assignment_id,
        'clipName': clip_name or assignment_id,
        'mode': mode,
        'labels': labels,
        'frames': [p.name for p in frames],
        'prelabelTracks': track_count,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(out_path, 'w') as zf:
        zf.writestr('assignment.json', json.dumps(meta, ensure_ascii=False, indent=2), compress_type=ZIP_DEFLATED)
        if xml_bytes is not None:
            zf.writestr('prelabel.xml', xml_bytes, compress_type=ZIP_DEFLATED)
        for frame_path in frames:
            # JPEGs are already compressed; store avoids CPU overhead and keeps output deterministic.
            zf.write(frame_path, arcname=f'images/{frame_path.name}', compress_type=ZIP_STORED)

    size_bytes = out_path.stat().st_size
    if size_bytes > max_bytes:
        out_path.unlink(missing_ok=True)
        raise ValueError(
            f'Gói ZIP ({size_bytes / 1048576:.1f} MB) vượt quá giới hạn {max_bytes / 1048576:.0f} MB của Supabase Free'
        )
    return {
        'out': str(out_path),
        'assignmentId': assignment_id,
        'mode': mode,
        'frames': len(frames),
        'labels': [l['name'] for l in labels],
        'tracks': track_count,
        'sizeBytes': size_bytes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--images', type=Path, required=True, help='Thư mục chứa ảnh JPEG/PNG của clip')
    parser.add_argument('--manifest', type=Path, default=None, help='File frames.csv tùy chọn để xác minh thứ tự ảnh')
    parser.add_argument('--labels', type=Path, required=True, help='File JSON schema nhãn CVAT (VD: configs/cvat_labels_car.json)')
    parser.add_argument('--xml', type=Path, default=None, help='File prelabel CVAT 1.1 XML (bỏ trống nếu đóng gói Manual)')
    parser.add_argument('--assignment-id', required=True, help='Mã định danh gói việc (VD: clip05-ai hoặc clip03-manual)')
    parser.add_argument('--clip-name', default='', help='Tên clip hiển thị trên Web (mặc định dùng assignment-id)')
    parser.add_argument('--out', type=Path, required=True, help='Đường dẫn file source.zip đầu ra')
    args = parser.parse_args()
    try:
        summary = pack_bundle(
            images_dir=args.images,
            labels_path=args.labels,
            assignment_id=args.assignment_id,
            out_path=args.out,
            xml_path=args.xml,
            manifest_path=args.manifest,
            clip_name=args.clip_name,
        )
        print(json.dumps(summary, ensure_ascii=False))
    except (ValueError, OSError, ET.ParseError, json.JSONDecodeError) as exc:
        parser.exit(1, f'Lỗi đóng gói: {exc}\n')


if __name__ == '__main__':
    main()
