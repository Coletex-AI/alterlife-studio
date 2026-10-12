-- V06: deslocamento por revisão, sem alterar mídia fonte ou revisões anteriores.
ALTER TABLE timeline_clip_edits ADD COLUMN audio_shift_us INTEGER NOT NULL DEFAULT 0
    CHECK (audio_shift_us BETWEEN -750000 AND 750000 AND (action = 'set' OR audio_shift_us = 0));
CREATE TRIGGER timeline_clip_edits_shift_immutable BEFORE UPDATE ON timeline_clip_edits
WHEN NEW.audio_shift_us IS NOT OLD.audio_shift_us
BEGIN
    SELECT RAISE (ABORT, 'sincronia: crie uma revisão nova');
END;
