# Create venv, install deps, pull Ollama models
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[api,web]"
ollama pull llama3.2
ollama pull nomic-embed-text
Write-Host "Setup complete!"
