-- Fila de pacotes: antes de enviar de novo um item cuja tentativa anterior ficou “não aceito pelo Flow”, a extensão
-- confere a grade e o histórico desde aquela tentativa (um envio feito à mão depois não pode virar envio duplicado).
-- O resultado da conferência fica registrado na tentativa anterior.
ALTER TABLE asset_attempts ADD COLUMN recheck_json TEXT;
