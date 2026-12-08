"""Prepare one development sequence from the team's 500-frame archive."""
import argparse
import csv
import hashlib
import io
from pathlib import Path
from zipfile import BadZipFile, ZipFile

SEQUENCES = {
    'clip01': 'b1c66a42-6f7d68ca',
    'clip02': 'b1c9c847-3bda4659',
    'clip03': 'b1ca2e5d-84cf9134',
    'clip04': 'b1cd1e94-549d0bfe',
    'clip05': 'b1cebfb7-284f5117',
}
FIELDS = ('sequence_id', 'frame_index', 'source_frame', 'filename', 'width', 'height', 'fps')


def prepare(source, clip, dest):
    if dest.exists():
        raise FileExistsError(f'Output exists: {dest}')
    sequence = SEQUENCES[clip]
    with ZipFile(source) as outer:
        rows = [r for r in csv.DictReader(io.StringIO(outer.read('manifest_500frames.csv').decode('utf-8-sig'))) if r['clip_id'] == clip]
        if len(rows) != 100:
            raise ValueError(f'Expected 100 manifest rows for {clip}')
        rows.sort(key=lambda r: int(r['frame_in_clip']))
        images = {}
        manifest = []
        with ZipFile(io.BytesIO(outer.read(f'clips/{clip}_{sequence}_100frames.zip'))) as archive:
            if len(archive.namelist()) != 100 or set(archive.namelist()) != {r['filename'] for r in rows}:
                raise ValueError('ZIP membership differs from manifest')
            for index, row in enumerate(rows):
                frame = index + 11
                name = f'{sequence}-{frame:07}.jpg'
                if (row['sequence_id'], row['filename'], int(row['frame_in_clip']), int(row['width']), int(row['height'])) != (sequence, name, index+1, 1280, 720):
                    raise ValueError(f'Invalid manifest row: {name}')
                data = archive.read(name)
                if len(data) != int(row['size_bytes']) or hashlib.sha256(data).hexdigest() != row['sha256']:
                    raise ValueError(f'Image verification failed: {name}')
                images[name] = data
                manifest.append((sequence, index, frame, name, 1280, 720, 5))
    dest.mkdir(parents=True, exist_ok=False)
    (dest / 'images').mkdir()
    for name, data in images.items():
        (dest / 'images' / name).write_bytes(data)
    with (dest / 'frames.csv').open('x', encoding='utf-8', newline='') as out:
        writer = csv.writer(out)
        writer.writerow(FIELDS)
        writer.writerows(manifest)
    print(f'{clip}: {len(manifest)} verified frames -> {dest}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zip', type=Path, required=True)
    parser.add_argument('--clip', choices=SEQUENCES, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    try:
        prepare(args.zip, args.clip, args.out)
    except (OSError, ValueError, KeyError, BadZipFile) as exc:
        parser.exit(1, f'Error: {exc}\n')
