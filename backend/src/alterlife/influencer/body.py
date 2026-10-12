"""T65: triagem corporal local, não aprovação de identidade nem impedimento de envio.

Cache de proporções absolutas por revisão/hash: comparar outro influencer não roda pose de novo.
Só RT-DETR/ViTPose Apache-2.0; pesos locais, sem downloads implícitos nem chamadas pagas.
"""
from __future__ import annotations

import json
import math
import threading
from collections import defaultdict
from pathlib import Path
from statistics import median

from ..domain.errors import InvalidOperation
from ..library.queries import load_library
from ..storage.database import dumps
from ..storage.media import sha256_file
from .motions import file_of, motion_row
from .profiles import character_row, view_in

LIMIT = 0.85
MIN_FRAMES = 4
VERSION = 't65-body-1'
DETECTOR = ('PekingU/rtdetr_r50vd_coco_o365', '457857cec8ac28ddede40ecee9eed2beca321af8')
POSE = ('usyd-community/vitpose-base-simple', 'a93ac0c67e0b7e2c55287d21d4c460c8f3c54d45')
_LOCK = threading.Lock()
_MODEL = None


class BodyUnavailable(Exception):
    pass


class PoseMeter:
    def __init__(self, *, local_files_only=True):
        try:
            import torch
            from transformers import AutoProcessor, RTDetrForObjectDetection, VitPoseForPoseEstimation
            self.torch = torch
            torch.set_num_threads(4)
            args = dict(revision=DETECTOR[1], local_files_only=local_files_only)
            self.det_proc = AutoProcessor.from_pretrained(DETECTOR[0], **args)
            self.det = RTDetrForObjectDetection.from_pretrained(DETECTOR[0], **args).eval()
            args = dict(revision=POSE[1], local_files_only=local_files_only)
            self.pose_proc = AutoProcessor.from_pretrained(POSE[0], **args)
            self.pose = VitPoseForPoseEstimation.from_pretrained(POSE[0], **args).eval()
        except (ImportError, OSError) as exc:
            raise BodyUnavailable('Medição corporal indisponível: instale o extra body e os pesos locais RT-DETR/ViTPose (ver OPERACAO).') from exc

    def proportion(self, rgb, reference=False):
        import numpy as np
        from PIL import Image
        image = Image.fromarray(rgb)
        h, w = rgb.shape[:2]
        torch = self.torch
        with torch.inference_mode():
            out = self.det(**self.det_proc(images=image, return_tensors='pt'))
            res = self.det_proc.post_process_object_detection(out, target_sizes=torch.tensor([(h, w)]), threshold=0.4)[0]
            boxes = res['boxes'][res['labels'] == 0].numpy()
            areas = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
            # Vídeo: maior pessoa, como T64. Referência pode ser prancha: primeira pessoa com tronco válido.
            for index in np.argsort(-areas):
                x1, y1, x2, y2 = boxes[index]
                xywh = np.array([[x1, y1, x2 - x1, y2 - y1]], np.float32)
                pose = self.pose(**self.pose_proc(image, boxes=[xywh], return_tensors='pt'))
                points = self.pose_proc.post_process_pose_estimation(pose, boxes=[xywh])[0][0]
                value = proportion(points['keypoints'].numpy(), points['scores'].numpy())
                if value is not None or not reference:
                    return value
        return None


def proportion(points, scores):
    """COCO: orelhas, ombros e quadril confiáveis; quadril/tronco >= 0,30 (T64)."""
    if any(scores[i] < 0.5 for i in (3, 4, 5, 6, 11, 12)):
        return None
    def distance(a, b):
        return math.hypot(a[0] - b[0], a[1] - b[1])
    shoulders = [(points[5][i] + points[6][i]) / 2 for i in (0, 1)]
    hips = [(points[11][i] + points[12][i]) / 2 for i in (0, 1)]
    torso = distance(shoulders, hips)
    if torso <= 1e-6 or distance(points[11], points[12]) / torso < 0.30:
        return None
    value = distance(points[5], points[6]) / torso
    return float(value) if math.isfinite(value) and value > 0 else None


def measure(path: Path, *, reference=False, start_us=0, end_us=None):
    import cv2
    import numpy as np
    global _MODEL
    if _MODEL is None:
        _MODEL = PoseMeter()
    if reference:
        bgr = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        if bgr is None:
            raise BodyUnavailable('Não foi possível ler a referência corporal.')
        value = _MODEL.proportion(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), reference=True)
        return {'samples': [{'t': 0, 'value': value}], 'frames': 1, 'valid_frames': int(value is not None)}
    cap = cv2.VideoCapture(str(path))
    samples = []
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not math.isfinite(fps) or fps <= 0:
            raise BodyUnavailable('Não foi possível decodificar o vídeo para medir o corpo.')
        step = max(1, round(fps / 4))
        cap.set(cv2.CAP_PROP_POS_FRAMES, round(start_us / 1e6 * fps))
        index = round(start_us / 1e6 * fps)
        while (end_us is None or index / fps < end_us / 1e6) and cap.grab():
            if index % step == 0:
                ok, bgr = cap.retrieve()
                if not ok:
                    raise BodyUnavailable('Falha ao decodificar um quadro da medição corporal.')
                value = _MODEL.proportion(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
                samples.append({'t': round(index / fps - start_us / 1e6, 3), 'value': value})
            index += 1
    finally:
        cap.release()
    return {'samples': samples, 'frames': len(samples), 'valid_frames': sum(s['value'] is not None for s in samples)}


def cached(path, cache, key, *, reference=False, start_us=0, end_us=None, enabled=True):
    """Lock protege modelo e cache; falhas de ambiente não ficam fixadas depois de instalar os pesos."""
    with _LOCK:
        if cache.is_file():
            try:
                saved = json.loads(cache.read_text(encoding='utf-8'))
                if saved['key'] == key and saved['version'] == VERSION:
                    return saved['measurement']
            except (ValueError, KeyError):
                pass
        if not enabled:
            return {'samples': [], 'frames': 0, 'valid_frames': 0, 'reason': 'Medição corporal desativada neste ambiente isolado.'}
        try:
            result = measure(path, reference=reference, start_us=start_us, end_us=end_us)
        except Exception as exc:
            # Falhar a triagem não altera o estado da geração nem inventa zero/compatibilidade.
            reason = str(exc) if isinstance(exc, BodyUnavailable) else 'Falha local na medição corporal; confira o corpo à mão.'
            return {'samples': [], 'frames': 0, 'valid_frames': 0, 'reason': reason}
        cache.parent.mkdir(parents=True, exist_ok=True)
        temp = cache.with_suffix('.tmp')
        temp.write_text(dumps({'version': VERSION, 'key': key, 'measurement': result}), encoding='utf-8')
        temp.replace(cache)
        return result


def compare(source, reference, *, name, result=False):
    refs = [s['value'] for s in reference['samples'] if s['value'] is not None]
    values = [s['value'] for s in source['samples'] if s['value'] is not None]
    out = {'name': name, 'status': 'sem_medida', 'ratio': None, 'limit': LIMIT,
           'frames': source['frames'], 'valid_frames': len(values), 'intervals': [],
           'reason': source.get('reason') or reference.get('reason')}
    if not refs:
        out['reason'] = out['reason'] or 'A referência aprovada não mostra um tronco de frente mensurável.'
        return out
    if len(values) < MIN_FRAMES:
        out['reason'] = out['reason'] or f'Menos de {MIN_FRAMES} quadros com tronco de frente; confira à mão.'
        return out
    ref = median(refs)
    ratio = median(values) / ref
    out.update(ratio=ratio, status='compativel' if ratio >= LIMIT else 'mais_magro', reason=None)
    if result:
        seconds = defaultdict(list)
        for sample in source['samples']:
            if sample['value'] is not None:
                seconds[math.floor(sample['t'])].append(sample['value'] / ref)
        below = sorted(s for s, values in seconds.items() if median(values) < LIMIT)
        groups = []
        for second in below:
            if groups and second == groups[-1][-1] + 1:
                groups[-1].append(second)
            else:
                groups.append([second])
        out['intervals'] = [{'start_s': g[0], 'end_s': g[-1]} for g in groups if len(g) >= 2]
    return out


def reference_for(db, store, entity_id, project_id):
    with db.read() as conn:
        entity = character_row(conn, entity_id)
        if entity['project_id'] != project_id:
            raise InvalidOperation('O influencer é de outro projeto.', code='swap_profile')
        lib = load_library(conn, project_id)
        profile = view_in(conn, store, entity, lib)
        revision = profile.shown
        if revision is None or revision.status != 'approved' or profile.shown_needs_review:
            raise InvalidOperation('A medição exige ficha aprovada em vigor.', code='swap_profile')
        body_views = [v.reference_id for v in revision.look.views if v.view == 'corpo_inteiro']
        ref_id = next(iter(body_views), revision.look.master_reference_id)
        asset = lib.assets[lib.references[ref_id]['asset_id']]
        path = store.resolve(project_id=project_id, storage=asset['storage'], relative_path=asset['relative_path'], linked_root=None)
        return {'path': str(path), 'sha256': asset['sha256'], 'revision': revision.revision, 'name': entity['name']}


def reference_measurement(store, settings, project_id, reference):
    path = Path(reference['path'])
    if not path.is_file() or sha256_file(path)[0] != reference['sha256']:
        return {'samples': [], 'frames': 0, 'valid_frames': 0, 'reason': 'A referência corporal está ausente ou mudou no disco.'}
    cache = store.project_dir(project_id) / 'influencer' / 'corpos' / f"referencia-{reference['sha256']}-r{reference['revision']}.json"
    return cached(path, cache, reference, reference=True, enabled=settings.model_cache_dirs != ())


def motion_compatibility(db, store, settings, motion_id, entity_id):
    with db.read() as conn:
        motion = motion_row(conn, motion_id)
    reference = reference_for(db, store, entity_id, motion['project_id'])
    ref = reference_measurement(store, settings, motion['project_id'], reference)
    original, _ = file_of(store, motion, 'original')
    digest = sha256_file(original)[0]
    key = {'revision': motion['revision'], 'sha256': digest, 'start_us': motion['trim_start_us'], 'end_us': motion['trim_end_us']}
    cache = original.parent / f"corpo-r{motion['revision']}.json"
    if digest != motion['original_sha256']:
        source = {'samples': [], 'frames': 0, 'valid_frames': 0, 'reason': 'O vídeo original mudou no disco.'}
    else:
        source = cached(original, cache, key, start_us=motion['trim_start_us'], end_us=motion['trim_end_us'], enabled=settings.model_cache_dirs != ())
    return compare(source, ref, name=reference['name']) | {'motion_revision': motion['revision'], 'profile_revision': reference['revision']}


def result_compatibility(store, settings, row, snapshot):
    """Mede resultado contra a referência congelada no pedido, não a ficha atual."""
    folder = store.project_dir(row['project_id']) / 'influencer' / 'trocas' / row['id']
    path = folder / 'video.mp4'
    try:
        source = cached(path, folder / 'corpo-resultado.json', {'sha256': sha256_file(path)[0]}, enabled=settings.model_cache_dirs != ())
        return [compare(source, reference_measurement(store, settings, row['project_id'], p['body_reference']),
                        name=p['name'], result=True) for p in snapshot['people'] if p.get('body_reference')]
    except OSError:
        return [{'name': p['name'], 'status': 'sem_medida', 'ratio': None, 'limit': LIMIT, 'frames': 0,
                 'valid_frames': 0, 'intervals': [], 'reason': 'O resultado não está disponível para medir o corpo.'} for p in snapshot['people']]


def record_result(db, store, settings, request_id):
    """Também cobre pedidos anteriores: referência aprovada do snapshot, sem reler a ficha atual."""
    from . import swaps
    with db.read() as conn:
        row = swaps.row_of(conn, request_id)
        snapshot = json.loads(row['snapshot_json'])
    known = snapshot.get('body_result')
    if row['state'] != 'ready' or known and all(n['status'] != 'sem_medida' for n in known):
        return
    # Não fixa falta de pesos como resultado definitivo; proporções já medidas continuam no cache.
    for person in snapshot['people']:
        if not person.get('body_reference'):
            image = person['images'][0]
            person['body_reference'] = {k: image[k] for k in ('path', 'sha256')} | {
                'revision': person['revision'], 'name': person['name'],
            }
    results = result_compatibility(store, settings, row, snapshot)
    with db.transaction() as conn:
        current = json.loads(swaps.row_of(conn, request_id)['snapshot_json'])
        current['body_result'] = results
        conn.execute('UPDATE influencer_swaps SET snapshot_json=? WHERE id=?', (dumps(current), request_id))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Preparar explicitamente os modelos Apache-2.0 da triagem corporal.')
    parser.add_argument('--prepare-models', action='store_true', required=True)
    parser.parse_args()
    PoseMeter(local_files_only=False)
    print('RT-DETR e ViTPose preparados. A medição do produto usa somente estes pesos locais.')
