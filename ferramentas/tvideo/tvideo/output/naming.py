"""
Módulo de nomenclatura legível e segura para arquivos e exportações do TVideo.
"""

import re
import unicodedata
from pathlib import Path


def slugify(text: str, max_length: int = 50) -> str:
    """
    Gera um slug legível, limpo e seguro para sistemas de arquivos a partir de um título.
    Remove caracteres especiais, acentos e normaliza espaçamentos.
    """
    if not text:
        return "video"
        
    # Tratamentos de símbolos comuns em títulos
    t = str(text).replace('$', 's').replace('/', '-').replace('\\', '-').replace('&', 'e')
    t = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode('ascii')
    
    slug = re.sub(r'[^a-zA-Z0-9_-]+', '-', t).strip('-').lower()
    slug = re.sub(r'-+', '-', slug)
    
    return slug[:max_length].rstrip('-') or "video"


def generate_filename(title: str, video_id: str, format_type: str, ext: str = "md") -> str:
    """
    Gera um nome de arquivo claro, descritivo e amigável.
    Exemplo: faco-r10k-mes-com-ia-e-vou-te-ensinar_[7oIW_OZoYJI]_context.md
    """
    slug = slugify(title)
    clean_id = re.sub(r'[^a-zA-Z0-9_-]', '', video_id) or "vid"
    clean_ext = ext.lstrip('.')
    return f"{slug}_[{clean_id}]_{format_type}.{clean_ext}"
