"""Assinatura local do manifesto; a chave nunca sai da pasta de dados nem é devolvida."""

import hashlib
import hmac
import os
import secrets
import tempfile
from pathlib import Path

from ..domain.errors import InvalidOperation

KEY_FILE = "persona-hmac.key"
SIGNATURE_FILE = "persona.hmac-sha256"
KEY_BYTES = 32


def sign(data_dir: Path, manifest: bytes) -> bytes:
    """Publica a chave completa atomicamente: instâncias concorrentes usam a mesma vencedora."""
    key_path = data_dir / KEY_FILE
    try:
        if not key_path.exists():
            data_dir.mkdir(parents=True, exist_ok=True)
            # NamedTemporaryFile cria com permissão privada no POSIX; no Windows vale a ACL da pasta de dados.
            with tempfile.NamedTemporaryFile(dir=data_dir, prefix=".persona-key-", delete=False) as temporary:
                temporary_path = Path(temporary.name)
                try:
                    temporary.write(secrets.token_bytes(KEY_BYTES))
                    temporary.flush()
                    os.fsync(temporary.fileno())
                except BaseException:
                    temporary.close()
                    temporary_path.unlink(missing_ok=True)
                    raise
            try:
                os.link(temporary_path, key_path)
            except FileExistsError:
                pass  # Outra instância publicou primeiro; nunca substituir a chave dela.
            finally:
                temporary_path.unlink(missing_ok=True)
        key = key_path.read_bytes()
        if len(key) != KEY_BYTES:
            raise InvalidOperation("Não foi possível assinar o pacote: a chave local está inválida. Restaure a chave pelo backup da pasta de dados.", code="persona_key_invalid")
        return hmac.new(key, manifest, hashlib.sha256).hexdigest().encode("ascii")
    except OSError:
        raise InvalidOperation("Não foi possível assinar o pacote. Confira a permissão de gravação na pasta de dados do Estúdio.", code="persona_key_unavailable") from None


def verified(data_dir: Path, manifest: bytes, signature: bytes | None) -> bool:
    """Importação nunca cria/renova segredo; chave ausente ou assinatura externa não autoriza herança."""
    if signature is None or len(signature) != 64:
        return False
    try:
        key = (data_dir / KEY_FILE).read_bytes()
    except OSError:
        return False
    if len(key) != KEY_BYTES:
        return False
    expected = hmac.new(key, manifest, hashlib.sha256).hexdigest().encode("ascii")
    return hmac.compare_digest(expected, signature)
