from pathlib import Path
import sys
import tempfile
import uvicorn

sys.path.insert(0, str(Path(__file__).parent / 'src'))
sys.path.insert(0, str(Path(__file__).parent / 'tests'))
from alterlife.config import Settings
from alterlife.api.app import create_app
from alterlife.storage.database import Database
from alterlife.storage.media import MediaStore
from influencer_apoio import character

root = Path(tempfile.mkdtemp(prefix='a01-global-smoke-'))
settings = Settings(data_dir=root, frontend_dist=Path(__file__).parent.parent / 'frontend' / 'dist',
                    import_roots=(), tool_search_dirs=(), model_cache_dirs=(),
                    port=8816, studio_port=8816, agent_port=8817, reviewer_name='Smoke A01')
db = Database(settings.db_path)
db.migrate(settings.backups_dir)
pid, eid = character(db, MediaStore(settings.projects_dir), 'Lontra A01 sintética')
print(f'SMOKE_DATA={root}', flush=True)
print(f'SMOKE_PROJECT={pid} ENTITY={eid}', flush=True)
uvicorn.run(create_app(settings), host='127.0.0.1', port=8816, lifespan='off')
