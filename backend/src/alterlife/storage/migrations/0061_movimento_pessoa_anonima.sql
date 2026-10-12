-- T60: conferência “pessoa anônima (não é figura pública)” do movimento. NULL = não conferido; o Flow Omni só aceita 1.
ALTER TABLE influencer_motions ADD COLUMN check_anonymous_person INTEGER CHECK (check_anonymous_person IN (0, 1));

-- Lista inicial da T61 (claude-omp5, 12/10/2026, resultados/T61/fenaky-pessoas.json, sha256 739cd5e0…87aab): 4 quadros
-- por vídeo, só sinais visíveis, sem nome. Indica risco, não recusa confirmada no Flow. Vale só para os movimentos do
-- conjunto Fenaky já no banco (origem “Fenaky · <id>”); “duvida” (26) fica não conferido; importados depois também.
-- 16 figura_publica: 6 pelo sinal da pessoa (004-1 é o do estádio que o Flow recusou duas vezes), 10 só por marca.
UPDATE influencer_motions SET check_anonymous_person = 0 WHERE origin IN (
    'Fenaky · 002-2', 'Fenaky · 003-2', 'Fenaky · 004-1', 'Fenaky · 004-4', 'Fenaky · 005-2', 'Fenaky · 005-3',
    'Fenaky · 006-0', 'Fenaky · 008-2', 'Fenaky · 009-4', 'Fenaky · 011-4', 'Fenaky · 016-3', 'Fenaky · 017-0',
    'Fenaky · 017-1', 'Fenaky · 017-2', 'Fenaky · 017-3', 'Fenaky · 018-0'
);
-- 84 anonima.
UPDATE influencer_motions SET check_anonymous_person = 1 WHERE origin IN (
    'Fenaky · 001-0', 'Fenaky · 001-1', 'Fenaky · 001-2', 'Fenaky · 001-3', 'Fenaky · 001-4', 'Fenaky · 002-0',
    'Fenaky · 002-3', 'Fenaky · 003-0', 'Fenaky · 003-4', 'Fenaky · 004-0', 'Fenaky · 004-2', 'Fenaky · 005-1',
    'Fenaky · 006-2', 'Fenaky · 006-3', 'Fenaky · 006-4', 'Fenaky · 007-1', 'Fenaky · 007-2', 'Fenaky · 007-3',
    'Fenaky · 008-0', 'Fenaky · 008-1', 'Fenaky · 008-4', 'Fenaky · 009-0', 'Fenaky · 009-1', 'Fenaky · 009-2',
    'Fenaky · 009-3', 'Fenaky · 010-0', 'Fenaky · 010-1', 'Fenaky · 010-2', 'Fenaky · 010-3', 'Fenaky · 010-4',
    'Fenaky · 011-0', 'Fenaky · 011-1', 'Fenaky · 011-2', 'Fenaky · 011-3', 'Fenaky · 012-0', 'Fenaky · 012-1',
    'Fenaky · 012-2', 'Fenaky · 012-3', 'Fenaky · 012-4', 'Fenaky · 013-1', 'Fenaky · 013-2', 'Fenaky · 013-3',
    'Fenaky · 014-2', 'Fenaky · 014-3', 'Fenaky · 014-4', 'Fenaky · 015-0', 'Fenaky · 015-1', 'Fenaky · 016-0',
    'Fenaky · 016-1', 'Fenaky · 016-2', 'Fenaky · 018-1', 'Fenaky · 1000-0', 'Fenaky · 1000-1', 'Fenaky · 1000-12',
    'Fenaky · 1000-13', 'Fenaky · 1000-15', 'Fenaky · 1000-16', 'Fenaky · 1000-17', 'Fenaky · 1000-18',
    'Fenaky · 1000-2', 'Fenaky · 1000-21', 'Fenaky · 1000-22', 'Fenaky · 1000-25', 'Fenaky · 1000-27',
    'Fenaky · 1000-29', 'Fenaky · 1000-3', 'Fenaky · 1000-31', 'Fenaky · 1000-33', 'Fenaky · 1000-34',
    'Fenaky · 1000-36', 'Fenaky · 1000-38', 'Fenaky · 1000-4', 'Fenaky · 1000-43', 'Fenaky · 1000-45',
    'Fenaky · 1000-46', 'Fenaky · 1000-48', 'Fenaky · 1000-49', 'Fenaky · 1000-5', 'Fenaky · 1000-52',
    'Fenaky · 1000-56', 'Fenaky · 1000-58', 'Fenaky · 1000-6', 'Fenaky · 1000-7', 'Fenaky · 1000-8'
);

-- V06: deslocamento por revisão, sem alterar mídia fonte ou revisões anteriores.
ALTER TABLE timeline_clip_edits ADD COLUMN audio_shift_us INTEGER NOT NULL DEFAULT 0
    CHECK (audio_shift_us BETWEEN -750000 AND 750000 AND (action = 'set' OR audio_shift_us = 0));
CREATE TRIGGER timeline_clip_edits_shift_immutable BEFORE UPDATE ON timeline_clip_edits
WHEN NEW.audio_shift_us IS NOT OLD.audio_shift_us
BEGIN
    SELECT RAISE (ABORT, 'sincronia: crie uma revisão nova');
END;
