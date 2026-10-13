import sqlite3
import json
import logging
from pathlib import Path
from datetime import datetime
from tvideo.config import config, VideoMetadata

logger = logging.getLogger(__name__)

class VideoLibrary:
    """Gerenciador da biblioteca de vídeos processados."""
    
    def __init__(self, db_path: str = None):
        if db_path:
            self.db_path = Path(db_path)
        else:
            self.db_path = config.data_dir / 'library.db'
            
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
    
    def _get_connection(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn
    
    def _init_db(self):
        """Cria as tabelas se não existirem."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS videos (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        video_id TEXT UNIQUE NOT NULL,
                        title TEXT,
                        url TEXT,
                        author TEXT,
                        platform TEXT,
                        duration INTEGER,
                        thumbnail_url TEXT,
                        description TEXT,
                        upload_date TEXT,
                        processed_at TEXT,
                        transcript_path TEXT,
                        output_path TEXT,
                        format_type TEXT,
                        language TEXT,
                        tags TEXT
                    )
                ''')
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS chat_sessions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        video_id TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        messages_json TEXT NOT NULL,
                        FOREIGN KEY(video_id) REFERENCES videos(video_id) ON DELETE CASCADE
                    )
                ''')
                conn.commit()
        except sqlite3.Error as e:
            logger.error(f"Erro ao inicializar o banco de dados: {e}")
            raise
    
    def add_video(self, metadata: VideoMetadata, transcript_path: str = '', 
                  output_path: str = '', format_type: str = '', language: str = '', tags: list[str] = None) -> int:
        """Adiciona ou atualiza um vídeo na biblioteca."""
        tags_json = json.dumps(tags or [])
        now = datetime.now().isoformat()
        lang_str = getattr(metadata, 'language', language or '')
        
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO videos (
                        video_id, title, url, author, platform, duration, 
                        thumbnail_url, description, upload_date, processed_at, 
                        transcript_path, output_path, format_type, language, tags
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(video_id) DO UPDATE SET
                        title=excluded.title,
                        url=excluded.url,
                        author=excluded.author,
                        platform=excluded.platform,
                        duration=excluded.duration,
                        thumbnail_url=excluded.thumbnail_url,
                        description=excluded.description,
                        upload_date=excluded.upload_date,
                        processed_at=excluded.processed_at,
                        transcript_path=excluded.transcript_path,
                        output_path=excluded.output_path,
                        format_type=excluded.format_type,
                        language=excluded.language,
                        tags=excluded.tags
                ''', (
                    metadata.video_id, metadata.title, metadata.url, metadata.author,
                    metadata.platform, metadata.duration, metadata.thumbnail_url,
                    metadata.description, metadata.upload_date, now,
                    transcript_path, output_path, format_type, lang_str, tags_json
                ))
                conn.commit()
                return cursor.lastrowid
        except sqlite3.Error as e:
            logger.error(f"Erro ao adicionar vídeo: {e}")
            return -1
    
    def get_video(self, video_id: str) -> dict | None:
        """Busca um vídeo pelo ID."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM videos WHERE video_id = ?", (video_id,))
                row = cursor.fetchone()
                if row:
                    data = dict(row)
                    data['tags'] = json.loads(data['tags']) if data['tags'] else []
                    return data
                return None
        except sqlite3.Error as e:
            logger.error(f"Erro ao buscar vídeo {video_id}: {e}")
            return None
    
    def list_videos(self, platform: str = None, limit: int = 50, offset: int = 0) -> list[dict]:
        """Lista vídeos com filtros opcionais."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                if platform:
                    cursor.execute("SELECT * FROM videos WHERE platform = ? ORDER BY processed_at DESC LIMIT ? OFFSET ?", (platform, limit, offset))
                else:
                    cursor.execute("SELECT * FROM videos ORDER BY processed_at DESC LIMIT ? OFFSET ?", (limit, offset))
                    
                rows = cursor.fetchall()
                results = []
                for row in rows:
                    data = dict(row)
                    data['tags'] = json.loads(data['tags']) if data['tags'] else []
                    results.append(data)
                return results
        except sqlite3.Error as e:
            logger.error(f"Erro ao listar vídeos: {e}")
            return []
    
    def search_videos(self, query: str) -> list[dict]:
        """Busca vídeos por título ou descrição."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                search_term = f"%{query}%"
                cursor.execute('''
                    SELECT * FROM videos 
                    WHERE title LIKE ? OR description LIKE ? 
                    ORDER BY processed_at DESC
                ''', (search_term, search_term))
                
                rows = cursor.fetchall()
                results = []
                for row in rows:
                    data = dict(row)
                    data['tags'] = json.loads(data['tags']) if data['tags'] else []
                    results.append(data)
                return results
        except sqlite3.Error as e:
            logger.error(f"Erro ao buscar vídeos com '{query}': {e}")
            return []
    
    def delete_video(self, video_id: str) -> bool:
        """Remove um vídeo da biblioteca."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM videos WHERE video_id = ?", (video_id,))
                conn.commit()
                return cursor.rowcount > 0
        except sqlite3.Error as e:
            logger.error(f"Erro ao deletar vídeo {video_id}: {e}")
            return False
    
    def get_stats(self) -> dict:
        """Retorna estatísticas da biblioteca."""
        stats = {
            'total_videos': 0,
            'total_by_platform': {},
            'total_by_format': {},
            'last_processed': None
        }
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                
                cursor.execute("SELECT COUNT(*) FROM videos")
                stats['total_videos'] = cursor.fetchone()[0]
                
                cursor.execute("SELECT platform, COUNT(*) FROM videos GROUP BY platform")
                for row in cursor.fetchall():
                    stats['total_by_platform'][row[0]] = row[1]
                    
                cursor.execute("SELECT format_type, COUNT(*) FROM videos GROUP BY format_type")
                for row in cursor.fetchall():
                    stats['total_by_format'][row[0]] = row[1]
                    
                cursor.execute("SELECT MAX(processed_at) FROM videos")
                last_proc = cursor.fetchone()[0]
                stats['last_processed'] = last_proc
                
            return stats
        except sqlite3.Error as e:
            logger.error(f"Erro ao obter estatísticas: {e}")
            return stats
    
    def save_chat_session(self, video_id: str, messages: list[dict]) -> int:
        """Salva uma sessão de chat."""
        try:
            now = datetime.now().isoformat()
            messages_json = json.dumps(messages)
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO chat_sessions (video_id, created_at, messages_json)
                    VALUES (?, ?, ?)
                ''', (video_id, now, messages_json))
                conn.commit()
                return cursor.lastrowid
        except sqlite3.Error as e:
            logger.error(f"Erro ao salvar sessão de chat: {e}")
            return -1
    
    def get_chat_sessions(self, video_id: str) -> list[dict]:
        """Recupera sessões de chat de um vídeo."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM chat_sessions 
                    WHERE video_id = ? 
                    ORDER BY created_at DESC
                ''', (video_id,))
                
                rows = cursor.fetchall()
                results = []
                for row in rows:
                    data = dict(row)
                    data['messages'] = json.loads(data['messages_json'])
                    del data['messages_json']
                    results.append(data)
                return results
        except sqlite3.Error as e:
            logger.error(f"Erro ao buscar sessões de chat: {e}")
            return []
    
    def add_tags(self, video_id: str, tags: list[str]) -> None:
        """Adiciona tags a um vídeo."""
        video = self.get_video(video_id)
        if not video:
            return
            
        current_tags = set(video.get('tags', []))
        current_tags.update(tags)
        
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE videos SET tags = ? WHERE video_id = ?
                ''', (json.dumps(list(current_tags)), video_id))
                conn.commit()
        except sqlite3.Error as e:
            logger.error(f"Erro ao adicionar tags: {e}")
    
    def search_by_tags(self, tags: list[str]) -> list[dict]:
        """Busca vídeos por tags."""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM videos ORDER BY processed_at DESC")
                
                rows = cursor.fetchall()
                results = []
                search_tags = set(tag.lower() for tag in tags)
                
                for row in rows:
                    data = dict(row)
                    video_tags = set(t.lower() for t in (json.loads(data['tags']) if data['tags'] else []))
                    
                    if search_tags.intersection(video_tags):
                        data['tags'] = list(video_tags)
                        results.append(data)
                return results
        except sqlite3.Error as e:
            logger.error(f"Erro ao buscar por tags: {e}")
            return []
