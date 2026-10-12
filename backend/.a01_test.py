import os
import sys
from pathlib import Path

os.environ['PATH'] = r'C:\ProgramData\chocolatey\bin' + os.pathsep + os.environ['PATH']
sys.path.insert(0, str(Path(__file__).parent / 'src'))
import pytest
raise SystemExit(pytest.main(['tests/test_voice_conversation.py', 'tests/test_agent_router.py', 'tests/test_gemini_web.py', 'tests/test_trocar_pessoa.py', '-q']))
