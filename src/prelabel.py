"""Local, job-scoped YOLO + ByteTrack prelabel service for CVAT."""
import argparse
import csv
import hmac
import json
import os
import tempfile
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from src.track import run


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class CvatClient:
    def __init__(self, base, token):
        url = urlsplit(base)
        if (url.scheme != 'http' or url.hostname not in {'localhost', '127.0.0.1'}
                or url.username or url.password or url.path not in {'', '/'}
                or url.query or url.fragment):
            raise ValueError('Use the local CVAT origin, e.g. http://localhost:8080')
        self.base = base.rstrip('/')
        self.token = token
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def request(self, path, *, payload=None):
        headers = {'Authorization': f'Bearer {self.token}'}
        data = None
        if payload is not None:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(payload).encode()
        req = Request(self.base + path, data, headers, method='GET' if data is None else 'PATCH')
        try:
            with self.opener.open(req, timeout=30) as response:
                return response.read()
        except HTTPError as exc:
            raise RuntimeError(f'CVAT {req.method} {path}: HTTP {exc.code}') from exc
        except URLError as exc:
            raise RuntimeError(f'Cannot reach CVAT at {self.base}') from exc

    def json(self, path):
        return json.loads(self.request(path))


def frame_specs(job, meta):
    start, stop = job['start_frame'], job['stop_frame']
    count = stop - start + 1
    if (job['type'] != 'annotation' or job['dimension'] != '2d'
            or job.get('stage', 'annotation') != 'annotation' or not 1 <= count <= 120
            or count != job['frame_count'] or count != meta['size']
            or meta['stop_frame'] - meta['start_frame'] != count - 1
            or meta.get('included_frames') or meta.get('deleted_frames')):
        raise ValueError('Pilot supports regular 2D annotation jobs with 1–120 consecutive frames')
    entries = meta['frames']
    if len(entries) == 1:
        entries = entries * count
    if len(entries) != count or any(min(f['width'], f['height']) <= 0 for f in entries):
        raise ValueError('Invalid job frame metadata')
    dims = {(f['width'], f['height']) for f in entries}
    if len(dims) != 1:
        raise ValueError('Pilot requires constant image dimensions')
    return [(i, f['width'], f['height']) for i, f in enumerate(entries, start)]


def build_tracks(csv_path, specs, label_id):
    groups = defaultdict(dict)
    with csv_path.open(newline='', encoding='utf-8') as stream:
        for row in csv.DictReader(stream):
            idx, track = int(row['frame_index']), int(row['track_id'])
            if not 0 <= idx < len(specs) or row['class'] != 'car' or idx in groups[track]:
                raise ValueError('Invalid or duplicate tracker row')
            _, width, height = specs[idx]
            points = [float(row[k]) for k in ('x1', 'y1', 'x2', 'y2')]
            x1, y1, x2, y2 = points
            if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
                raise ValueError('Invalid tracker coordinates')
            groups[track][idx] = points

    tracks = []
    for hits in groups.values():
        shapes = []
        for idx, points in sorted(hits.items()):
            for j, outside in ((idx, False), (idx + 1, True)):
                if outside and (j >= len(specs) or j in hits):
                    continue
                shapes.append(dict(type='rectangle', frame=specs[j][0], points=points,
                                   outside=outside, occluded=False, z_order=0,
                                   rotation=0, attributes=[]))
        tracks.append(dict(frame=shapes[0]['frame'], label_id=label_id, source='auto',
                           group=0, attributes=[], shapes=shapes))
    return tracks


def require_empty(annotations):
    keys = ('tags', 'shapes', 'tracks')
    if any(annotations.get(k) for k in (*keys, 'intervals')):
        raise ValueError('CVAT job already has annotations; nothing was written')
    if any(not isinstance(annotations.get(k), list) for k in keys):
        raise RuntimeError('Unexpected CVAT annotation response')


def prelabel(client, job_id, *, safe_jobs, weights, device='0', runner=run):
    if job_id not in safe_jobs:
        raise ValueError('Job is not in the prelabel allowlist')
    base = f'/api/jobs/{job_id}'
    annotation_path = base + '/annotations/'
    require_empty(client.json(annotation_path))
    job = client.json(base)
    specs = frame_specs(job, client.json(base + '/data/meta'))
    labels = []
    page = 1
    while True:
        result = client.json('/api/labels?' + urlencode({'job_id': job_id, 'page': page}))
        labels.extend(result['results'])
        if not result.get('next'):
            break
        page += 1
    cars = [label for label in labels if label['name'] == 'car' and label.get('type', 'any') in {'rectangle', 'any'}]
    if len(cars) != 1:
        raise ValueError('Job must have exactly one compatible car label')
    with tempfile.TemporaryDirectory(prefix='cvat-prelabel-') as temp:
        folder = Path(temp)
        manifest, output = folder / 'manifest.csv', folder / 'out'
        with manifest.open('w', newline='', encoding='utf-8') as stream:
            writer = csv.writer(stream)
            writer.writerow(('frame_index', 'source_frame', 'filename', 'sequence_id', 'width', 'height', 'fps'))
            for idx, (frame, width, height) in enumerate(specs):
                name = f'{idx:06}.jpg'
                query = urlencode({'type': 'frame', 'number': frame, 'quality': 'original'})
                (folder / name).write_bytes(client.request(f'{base}/data?{query}'))
                writer.writerow((idx, frame, name, f'job-{job_id}', width, height, 1))
        runner(SimpleNamespace(manifest=manifest, images=folder, weights=weights, out=output,
                               device=device, imgsz=640))
        tracks = build_tracks(output / 'tracking.csv', specs, cars[0]['id'])
    if not tracks:
        return {'job_id': job_id, 'frames': len(specs), 'tracks': 0, 'written': False}
    current = client.json(annotation_path)
    require_empty(current)
    # Never replace annotations. Do not automatically retry a write after a timeout.
    client.request(annotation_path + '?action=create', payload=dict(
        version=current.get('version', 0), tags=[], shapes=[], intervals=[], tracks=tracks))
    stored = client.json(annotation_path)['tracks']

    def signature(items):
        return sorted((t['label_id'], tuple((s['frame'], s['outside'], tuple(round(p, 3) for p in s['points']))
                                            for s in t['shapes'])) for t in items)

    if signature(stored) != signature(tracks):
        raise RuntimeError('CVAT read-back differs; inspect the job before trying again')
    return {'job_id': job_id, 'frames': len(specs), 'tracks': len(stored), 'written': True}


def serve(port, service_key, process):
    class Handler(BaseHTTPRequestHandler):
        timeout = 15

        def reply(self, status, payload):
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self.reply(200 if self.path == '/health' else 404,
                       {'status': 'ok'} if self.path == '/health' else {'error': 'Not found'})

        def do_POST(self):
            if self.path != '/prelabel':
                return self.reply(404, {'error': 'Not found'})
            provided = self.headers.get('Authorization', '').encode()
            if not hmac.compare_digest(provided, f'Bearer {service_key}'.encode()):
                return self.reply(401, {'error': 'Unauthorized'})
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 1 <= length <= 1024:
                    raise ValueError
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict) or type(data.get('job_id')) is not int or data['job_id'] <= 0:
                    raise ValueError
            except ValueError:
                return self.reply(400, {'error': 'Expected JSON with a positive integer job_id'})
            try:
                result = process(data['job_id'])
            except ValueError as exc:
                return self.reply(409, {'error': str(exc)})
            except (RuntimeError, OSError, KeyError, ImportError) as exc:
                print(f'Prelabel job {data["job_id"]}: {exc}', flush=True)
                return self.reply(502, {'error': 'Prelabel failed; check service log and CVAT before retrying'})
            self.reply(200, result)

    with HTTPServer(('127.0.0.1', port), Handler) as server:
        print(f'Prelabel listening on 127.0.0.1:{server.server_port}', flush=True)
        server.serve_forever()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cvat', default='http://localhost:8080')
    parser.add_argument('--weights', type=Path, required=True)
    parser.add_argument('--device', default='0')
    parser.add_argument('--allow-job', action='append', type=int, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--job-id', type=int)
    mode.add_argument('--serve', type=int, metavar='PORT')
    args = parser.parse_args()
    token = os.environ.get('CVAT_ACCESS_TOKEN')
    if not token or not args.weights.is_file() or any(i <= 0 for i in args.allow_job):
        parser.error('Set CVAT_ACCESS_TOKEN, use existing local weights and positive allowed job IDs')
    client = CvatClient(args.cvat, token)

    def process(job_id):
        return prelabel(client, job_id, safe_jobs=set(args.allow_job), weights=args.weights, device=args.device)

    if args.serve is not None:
        key = os.environ.get('PRELABEL_SERVICE_KEY', '')
        if len(key) < 24 or not 1 <= args.serve <= 65535:
            parser.error('Set PRELABEL_SERVICE_KEY (at least 24 characters) and a valid port')
        serve(args.serve, key, process)
    else:
        try:
            print(json.dumps(process(args.job_id)))
        except (ValueError, RuntimeError, OSError, KeyError, ImportError) as exc:
            parser.exit(1, f'Error: {exc}\n')


if __name__ == '__main__':
    main()
