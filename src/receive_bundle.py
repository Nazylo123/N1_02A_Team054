"""Receive a Team054 source.zip bundle (v1 or v2) into a new task on CVAT local."""
import argparse
import getpass
import json
import os
import re
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

HOST = 'http://localhost:8080'
MEMBER = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,31}')
ASSIGNMENT = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}')
IMAGE = re.compile(r'[A-Za-z0-9._-]+\.(?:jpg|jpeg|png)', re.IGNORECASE)


def read_bundle(path, member=None):
    if member is not None and not MEMBER.fullmatch(member):
        raise ValueError('Sai định dạng mã thành viên')
    with ZipFile(path) as bundle:
        infos = bundle.infolist()
        if len(infos) > 510 or sum(i.file_size for i in infos) > 260 * 1024 * 1024:
            raise ValueError('Gói vượt giới hạn 500 ảnh hoặc 260 MiB')
        names = bundle.namelist()
        if len(names) != len(set(names)) or 'assignment.json' not in names:
            raise ValueError('Gói thiếu assignment.json hoặc có mục trùng')
        meta = json.loads(bundle.read('assignment.json'))
        version = meta.get('version')
        if version not in (1, 2):
            raise ValueError('Phiên bản assignment.json không được hỗ trợ')
        if meta.get('memberId') is not None and member is not None and meta.get('memberId') != member:
            raise ValueError('Không đúng mã thành viên được giao')
        labels = meta.get('labels')
        frames = meta.get('frames')
        if (not ASSIGNMENT.fullmatch(meta.get('assignmentId', ''))
                or not isinstance(labels, list) or not labels
                or any(not isinstance(l, dict) or not isinstance(l.get('name'), str) or not l['name'].strip() for l in labels)
                or not isinstance(frames, list) or not 1 <= len(frames) <= 500
                or any(not isinstance(f, str) or not IMAGE.fullmatch(f) for f in frames)
                or frames != sorted(set(frames))):
            raise ValueError('Manifest, schema nhãn hoặc thứ tự ảnh không hợp lệ')

        expected_names = {'assignment.json', *(f'images/{f}' for f in frames)}
        has_xml = 'prelabel.xml' in names
        if has_xml:
            expected_names.add('prelabel.xml')
        elif version == 1:
            raise ValueError('Gói v1 thiếu prelabel.xml')
        if set(names) != expected_names:
            raise ValueError('Danh sách tệp trong ZIP không khớp assignment.json')

        label_names = {l['name'].strip() for l in labels}
        xml = None
        track_count = 0
        if has_xml:
            xml = bundle.read('prelabel.xml')
            if re.search(rb'<!\s*(?:DOCTYPE|ENTITY)', xml, re.I) or b'\x00' in xml:
                raise ValueError('XML chứa cấu trúc không hỗ trợ')
            annotations = ET.fromstring(xml)
            tracks = annotations.findall('track')
            size_text = annotations.findtext('meta/task/size')
            if (annotations.tag != 'annotations' or not tracks or annotations.findall('image')
                    or (size_text is not None and size_text != str(len(frames)))
                    or annotations.findtext('meta/task/start_frame', '0') != '0'
                    or annotations.findtext('meta/task/stop_frame', str(len(frames) - 1)) != str(len(frames) - 1)
                    or any(t.get('label') not in label_names or not len(t) or any(
                        b.tag != 'box' or not 0 <= int(b.get('frame', '-1')) < len(frames) for b in t)
                        for t in tracks)):
                raise ValueError('XML không khớp lớp hoặc phạm vi frame của gói')
            track_count = len(tracks)

        images = [(f, bundle.read(f'images/{f}')) for f in frames]
    return meta, xml, images, track_count


def import_new(client, meta, xml, images, count):
    from cvat_sdk import models

    name = f"Team054 | {meta['assignmentId']}"
    frames = [f for f, _ in images]
    existing = [t for t in client.tasks.list(name=name) if t.name == name]
    if existing:
        ids = ', '.join(str(t.id) for t in existing)
        raise ValueError(f'Task đã tồn tại (task ID {ids}); mở lại trong CVAT, không nhập đè hoặc tạo trùng')
    with tempfile.TemporaryDirectory(prefix='team054-receive-') as folder:
        root = Path(folder)
        resources = []
        for filename, content in images:
            path = root / filename
            path.write_bytes(content)
            resources.append(path)
        labels = [
            models.PatchedLabelRequest(
                name=l['name'],
                type=l.get('type', 'rectangle'),
                attributes=l.get('attributes', []),
                **({'color': l['color']} if l.get('color') else {}),
            )
            for l in meta['labels']
        ]
        task = client.tasks.create(models.TaskWriteRequest(name=name, labels=labels, overlap=0,
                                                         segment_size=len(frames)))
        print(f'CVAT đã cấp task ID {task.id}. Nếu lỗi giữa chừng, kiểm tra task này trước khi chạy lại.', flush=True)
        task.upload_data(resources, params={'image_quality': 100, 'sorting_method': 'lexicographical'},
                         wait_for_completion=True)
        if [f.name for f in task.get_meta().frames] != frames:
            raise ValueError('Thứ tự ảnh trên CVAT khác manifest; chưa nhập XML')
        jobs = task.get_jobs()
        if len(jobs) != 1 or jobs[0].start_frame != 0 or jobs[0].stop_frame != len(frames) - 1:
            raise ValueError('CVAT không tạo đúng một job phủ toàn bộ frame; chưa nhập XML')
        current = task.get_annotations()
        if current.tracks or current.shapes or current.tags:
            raise ValueError('Task không còn trống; chưa nhập XML')
        if xml is not None:
            path = root / 'prelabel.xml'
            path.write_bytes(xml)
            task.import_annotations('CVAT 1.1', path)
            saved = jobs[0].get_annotations()
            if len(saved.tracks) != count:
                raise ValueError('Số track đọc lại không khớp; kiểm tra job, không nhập lại tự động')
        return f'{HOST}/tasks/{task.id}/jobs/{jobs[0].id}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('--member', default=None, help='Mã thành viên tùy chọn (chỉ bắt buộc nếu muốn kiểm tra gói v1 cũ)')
    parser.add_argument('--apply', action='store_true', help='Tạo task mới trên CVAT local')
    args = parser.parse_args()
    try:
        meta, xml, images, count = read_bundle(args.bundle, args.member)
        labels_str = ', '.join(l['name'] for l in meta['labels'])
        mode_str = f'{count} track prelabel' if xml is not None else 'nhánh Manual (không có prelabel)'
        print(f"Gói {meta['assignmentId']}: {len(images)} ảnh, lớp [{labels_str}], {mode_str}")
        if not args.apply:
            print('Chỉ kiểm tra gói. Chưa kết nối hoặc ghi vào CVAT.')
            return
        from cvat_sdk import make_client
        from cvat_sdk.exceptions import CvatSdkException
        token = os.environ.get('CVAT_ACCESS_TOKEN') or getpass.getpass('CVAT local Personal Access Token: ')
        if not token:
            raise ValueError('Cần token có quyền tạo task trên CVAT local')
        try:
            with make_client(HOST, access_token=token) as client:
                url = import_new(client, meta, xml, images, count)
        except CvatSdkException as exc:
            parser.exit(1, f'CVAT từ chối hoặc thao tác thất bại ({type(exc).__name__}, HTTP {getattr(exc, "status", None)}). Kiểm tra task trước khi thử lại.\n')
        print(f'Hoàn tất. Mở job: {url}')
    except (ValueError, TypeError, AttributeError, BadZipFile, ET.ParseError, OSError, ImportError) as exc:
        parser.exit(1, f'Lỗi: {exc}\n')


if __name__ == '__main__':
    main()
