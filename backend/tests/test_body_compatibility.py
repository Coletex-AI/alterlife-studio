"""T65: dados numéricos reais T64; sem mídias pessoais, modelos, banco real ou provedor.
Valores copiados de corpo-compativel.json (J01) e medidas.json (resultado), 12/10/2026.
"""
from dataclasses import replace
from pathlib import Path

import pytest

from alterlife.influencer import body, profiles, swaps
from influencer_apoio import FFMPEG, decide, save
from test_trocar_pessoa import context  # noqa: F401

REF = 1.0121552219637606
ESCADARIA_SOURCE = [
    0.5432049250629186, 0.5494556126735308, 0.5817605015749117,
    0.57524133650526, 0.5701255359166216, 0.5860429580599972,
]
CAMINHONETE_SOURCE = [
    0.9637527633894826, 0.9719038157898343, 0.9781806702694913, 0.9746119279055768,
    0.9847394122956376, 0.9749596117940968, 0.9654843267675852, 0.9827067337492579,
    0.9517996421961745, 0.9704391355126877, 0.9952546333703897, 0.9981451491580098,
    1.0054870219765655, 0.9934525540159629, 1.0016665541216896, 0.9966025616138913,
    0.9945411418999571, 0.987204203118052, 0.9942987075273964, 0.9972586890983445,
    1.0002973532207322, 0.9947588083713597, 0.9956410137489182, 1.0013799269230028,
    1.008403922559218, 1.0178137120064568, 1.0459711096415683, 1.0581732310656546,
    1.1068172850779439, 1.0922757151951277, 1.0944090369695798, 1.0992667428220475,
    1.0874645881066112, 1.0918348428694251, 1.0879083918515604, 1.0871594888852876,
    1.098481442898057, 1.093213077787523, 1.09210664319221, 1.0831124471708604,
]
ESCADARIA_RESULT = [
    (0.0, 0.7823167131576514), (0.24, 0.7564017143326583), (0.48, 0.7688427385098184),
    (0.72, 0.7223166150592334), (0.96, 0.6655640287819727), (1.2, 0.47435132066477814),
    (12.0, 0.5875078528652916), (12.24, 0.6259097871102801), (12.48, 0.6328371113403448),
    (12.72, 0.6530833897712305), (12.96, 0.6626382056464477), (13.2, 0.6594961348642506),
    (13.44, 0.6408396140216119), (13.68, 0.6458668554226773), (13.92, 0.6741019169641531),
]
CAMINHONETE_RESULT = [
    1.0780048316717208, 1.078861572364677, 1.0793058139798026, 1.0996005843668795,
    1.0857631134437136, 1.0914381064697576, 1.0853263087872358, 1.0777497066969783,
    1.059242436820322, 1.0727646160542663, 1.0458608228089825, 0.9944979325380151,
    0.9685848668080553, 0.9780141570041121, 0.9965290137000056, 0.9707225563827961,
    0.9755552590615966, 0.9767953181723007, 0.983272317356571, 0.9826502412719142,
    0.9775306182572086, 0.9834418713795446, 0.9811783844107583, 0.9862325274664155,
    0.9894336385362559, 0.9737536890355291, 1.0166954168799038, 1.007138245160975,
    0.9890437842006782, 1.0031004717708791, 1.0927588271695314, 1.074311177343472,
    1.0705085975078528, 1.076832185804402, 1.0782971337576008, 1.0664930884007133,
    1.0806197231050154, 1.0483756390652834, 1.0414686964714388, 1.0541594894186161,
    1.0544952782681924, 1.0563171890169694,
]


def measurement(samples, frames=None):
    return {'samples': [{'t': t, 'value': value} for t, value in samples],
            'frames': len(samples) if frames is None else frames,
            'valid_frames': sum(v is not None for _, v in samples)}


def reference():
    return measurement([(0, REF)])


@pytest.mark.parametrize(('values', 'status', 'ratio'), [
    (ESCADARIA_SOURCE, 'mais_magro', 0.5726834362109408),
    (CAMINHONETE_SOURCE, 'compativel', 0.999221251189371),
], ids=['escadaria-008-0-J01', 'caminhonete-007-1-J01'])
def test_real_source_before_spending(values, status, ratio):
    source = measurement([(i / 4, v * REF) for i, v in enumerate(values)], frames=40)
    note = body.compare(source, reference(), name='Jonny')
    assert note['status'] == status
    assert note['ratio'] == pytest.approx(ratio)


def test_real_result_escadaria_warns_only_observed_consecutive_seconds():
    source = measurement(ESCADARIA_RESULT, frames=59)
    note = body.compare(source, reference(), name='Jonny', result=True)
    assert note['status'] == 'mais_magro'
    assert note['intervals'] == [{'start_s': 0, 'end_s': 1}, {'start_s': 12, 'end_s': 13}]
    assert note['valid_frames'] == 15


def test_real_result_caminhonete_has_no_body_warning():
    source = measurement([(i * 0.24, v) for i, v in enumerate(CAMINHONETE_RESULT)])
    note = body.compare(source, reference(), name='Jonny', result=True)
    assert note['status'] == 'compativel'
    assert note['intervals'] == []


@pytest.mark.parametrize(('count', 'value', 'status'), [(3, 1.0, 'sem_medida'), (4, 0.85, 'compativel'), (4, 0.849, 'mais_magro')])
def test_minimum_coverage_and_inclusive_limit(count, value, status):
    note = body.compare(measurement([(i / 4, value * REF) for i in range(count)]), reference(), name='Jonny')
    assert note['status'] == status
    if status == 'sem_medida':
        assert note['ratio'] is None


def test_unknown_reference_never_passes_and_missing_seconds_break_warning():
    source = measurement([(0, .5), (.25, .5), (2, .5), (2.25, .5)])
    unknown = body.compare(source, measurement([(0, None)]), name='Jonny')
    assert unknown['status'] == 'sem_medida' and unknown['ratio'] is None
    assert body.compare(source, reference(), name='Jonny', result=True)['intervals'] == []


def test_cached_measurement_invalidates_revision_and_content(tmp_path, monkeypatch):
    calls = []
    def measure(path, **kwargs):
        calls.append(kwargs)
        return measurement([(i / 4, .5 if len(calls) == 1 else 1.0) for i in range(4)])
    monkeypatch.setattr(body, 'measure', measure)
    cache = tmp_path / 'corpo.json'
    key = {'revision': 1, 'sha256': 'first'}
    original = Path('source.mp4')
    first = body.cached(original, cache, key)
    assert body.compare(first, measurement([(0, 1)]), name='Jonny')['status'] == 'mais_magro'
    # Outro influencer reutiliza as proporções, não a classificação anterior.
    reused = body.cached(original, cache, key)
    assert body.compare(reused, measurement([(0, .5)]), name='Outro')['status'] == 'compativel'
    assert len(calls) == 1
    revised = body.cached(original, cache, key | {'revision': 2})
    assert body.compare(revised, measurement([(0, 1)]), name='Jonny')['status'] == 'compativel'
    body.cached(original, cache, key | {'revision': 2, 'sha256': 'changed'})
    assert len(calls) == 3


def test_side_pose_and_low_confidence_do_not_invent_thin_body():
    points = [[0., 0.] for _ in range(17)]
    points[3], points[4] = [-.2, -1.], [.2, -1.]
    points[5], points[6] = [-.5, 0.], [.5, 0.]
    points[11], points[12] = [-.3, 1.], [.3, 1.]
    scores = [1.] * 17
    assert body.proportion(points, scores) == pytest.approx(1.0)
    points[11], points[12] = [-.1, 1.], [.1, 1.]
    assert body.proportion(points, scores) is None
    points[11], points[12] = [-.3, 1.], [.3, 1.]
    scores[3] = .49
    assert body.proportion(points, scores) is None


@pytest.mark.skipif(not FFMPEG, reason="FFmpeg necessário")
def test_result_keeps_confirmed_reference_after_new_profile_approval(db, store, settings, context, monkeypatch):  # noqa: F811 - fixture compartilhada
    project, entity, motion, _post, intent = context
    settings = replace(settings, model_cache_dirs=None)
    frozen = body.reference_for(db, store, entity, project)
    old_profile = profiles.profile_view(db, store, entity)
    def measure(path, *, reference=False, **kwargs):
        if reference:
            same = path.name.startswith(frozen['sha256'])
            return measurement([(0, REF if same else REF / 2)])
        return measurement(ESCADARIA_RESULT[:6])
    monkeypatch.setattr(body, 'measure', measure)
    proposed = swaps.propose(db, store, settings, project, intent(), 'Humano', 'human')
    swaps.send(db, store, settings, proposed['id'], 'Humano', 'human')
    changed = save(db, store, entity, {'master_reference_id': old_profile.shown.look.master_reference_id, 'views': []})
    decide(db, store, entity, changed.current.revision)
    # A nova ficha usa outro corpo; seleção nova pode passar, mas não muda o pedido já confirmado.
    assert body.motion_compatibility(db, store, settings, motion.id, entity)['status'] == 'compativel'
    ready = swaps.process(db, store, settings, proposed['id'])
    assert ready['state'] == 'ready'
    assert ready['body_result'][0]['status'] == 'mais_magro'
    assert ready['body_result'][0]['intervals'] == [{'start_s': 0, 'end_s': 1}]
    assert ready['intent'] == proposed['intent']
    assert ready['reserved_cents'] == 0


@pytest.mark.skipif(not FFMPEG, reason="FFmpeg necessário")
def test_unavailable_pose_does_not_fail_ready_video(db, store, settings, context, monkeypatch):  # noqa: F811 - fixture compartilhada
    project, _entity, _motion, _post, intent = context
    settings = replace(settings, model_cache_dirs=None)
    def unavailable(*args, **kwargs):
        raise body.BodyUnavailable('Pesos indisponíveis neste teste.')
    monkeypatch.setattr(body, 'measure', unavailable)
    proposed = swaps.propose(db, store, settings, project, intent(), 'Humano', 'human')
    swaps.send(db, store, settings, proposed['id'], 'Humano', 'human')
    ready = swaps.process(db, store, settings, proposed['id'])
    assert ready['state'] == 'ready' and ready['review'] == 'candidate'
    note = ready['body_result'][0]
    assert note['status'] == 'sem_medida' and note['ratio'] is None
    assert 'indisponíveis' in note['reason']
    def available(path, *, reference=False, **kwargs):
        return measurement([(0, REF)]) if reference else measurement([(i / 4, REF) for i in range(4)])
    monkeypatch.setattr(body, 'measure', available)
    body.record_result(db, store, settings, proposed['id'])
    recovered = swaps.get(db, proposed['id'])
    assert recovered['state'] == 'ready' and recovered['review'] == 'candidate'
    assert recovered['body_result'][0]['status'] == 'compativel'
