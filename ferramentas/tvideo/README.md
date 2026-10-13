# 🎬 TVideo

**Ferramenta unificada para assistir, transcrever e entender vídeos do YouTube.**

Transforma vídeos em contexto Markdown estruturado para uso com agentes de IA, combinando as melhores funcionalidades de VidBee, Video Summarizer, YouTubeRAG, YouTube Chat, AI Video Transcriber e rag-for-video.

## ✨ Funcionalidades

- 📥 **Download** via yt-dlp (YouTube, TikTok, Twitter/X, Instagram, +1000 sites)
- 🎤 **Transcrição inteligente** — prioriza legendas existentes, usa faster-whisper quando necessário
- 📝 **7 formatos de saída** — resumo, contexto para IA, Q&A, tutorial, fact-check, pontos-chave, diagrama Mermaid
- 🔍 **RAG com ChromaDB** — chat interativo com busca semântica sobre o conteúdo
- 🔗 **Timestamps** — respostas com links que abrem o vídeo no ponto exato
- 💾 **Cache SHA-256** — reprocesse sem re-baixar
- 🤖 **Ollama local** — funciona 100% offline, sem API keys
- 📁 **Exportação** — SRT, VTT, TXT, JSON, Markdown

## 🚀 Instalação

### Pré-requisitos

1. **Python 3.11+**
2. **FFmpeg** — [Download](https://ffmpeg.org/download.html)
3. **Ollama** — [Download](https://ollama.ai/download)

### Instalar o TVideo

```bash
# Clonar o repositório
cd Tvideo

# Criar ambiente virtual
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/macOS

# Instalar dependências
pip install -e .
```

### Preparar o Ollama

```bash
# Baixar modelo de linguagem
ollama pull llama3.2

# Baixar modelo de embeddings
ollama pull nomic-embed-text
```

## 📖 Uso

### CLI — Processar um vídeo

```bash
# Resumo padrão
tvideo process "https://youtube.com/watch?v=..."

# Formato específico
tvideo process "https://youtube.com/watch?v=..." --format tutorial

# Especificar idioma
tvideo process "https://youtube.com/watch?v=..." --format summary --language pt-BR
```

### CLI — Chat interativo com RAG

```bash
tvideo chat "https://youtube.com/watch?v=..."
# > Quais são os 3 principais pontos do vídeo?
# > Qual tecnologia foi mencionada no minuto 5?
```

### CLI — Exportar transcrição

```bash
# Markdown
tvideo transcript "https://youtube.com/watch?v=..." --export-format md

# Legendas SRT
tvideo transcript "https://youtube.com/watch?v=..." --export-format srt
```

### CLI — Processamento em lote

```bash
# Múltiplas URLs
tvideo batch "url1" "url2" "url3"

# A partir de um arquivo
tvideo batch urls.txt
```

### CLI — Utilitários

```bash
# Listar formatos disponíveis
tvideo formats

# Verificar dependências
tvideo check
```

## 📋 Formatos de Saída

| Formato | Comando | Descrição |
|---|---|---|
| `summary` | `--format summary` | Resumo com pontos-chave e conclusões |
| `context` | `--format context` | Documento otimizado para agentes IA |
| `qa` | `--format qa` | Perguntas e respostas |
| `tutorial` | `--format tutorial` | Guia passo-a-passo |
| `fact_check` | `--format fact_check` | Verificação de afirmações |
| `key_points` | `--format key_points` | Pontos-chave em lista |
| `diagram` | `--format diagram` | Diagrama Mermaid |

## ⚙️ Configuração

Crie um arquivo `.env` na raiz do projeto:

```env
TVIDEO_OLLAMA_MODEL=llama3.2
TVIDEO_OLLAMA_EMBED_MODEL=nomic-embed-text
TVIDEO_WHISPER_MODEL=base
TVIDEO_DEFAULT_LANGUAGE=pt-BR
```

Ou use variáveis de ambiente com o prefixo `TVIDEO_`.

## 🏗️ Arquitetura

```
URL do YouTube
      ↓
yt-dlp / youtube-transcript-api
      ↓
Legenda disponível? ── não ──→ faster-whisper
      ↓ sim                        ↓
Transcrição com timestamps ←───────┘
      ↓
Chunking + Metadados
      ↓
Embeddings + ChromaDB
      ↓
Ollama/LLM → Markdown formatado
      ↓
Saída (resumo / chat RAG / exportação)
```

## 📂 Estrutura do Projeto

```
Tvideo/
├── tvideo/
│   ├── cli.py              # Interface de linha de comando
│   ├── config.py            # Configuração e modelos de dados
│   ├── core/
│   │   ├── downloader.py    # Download via yt-dlp
│   │   ├── transcriber.py   # Legendas + faster-whisper
│   │   ├── chunker.py       # Chunking com timestamps
│   │   ├── embedder.py      # Embeddings (sentence-transformers)
│   │   ├── vectorstore.py   # ChromaDB
│   │   ├── llm.py           # Interface Ollama
│   │   └── pipeline.py      # Orquestrador principal
│   ├── output/
│   │   ├── formatter.py     # Formatação com templates
│   │   ├── markdown.py      # Geração de Markdown
│   │   └── exporter.py      # Exportação SRT/VTT/TXT/JSON
│   └── prompts/             # 7 templates de prompt
├── data/                    # Dados persistentes
├── pyproject.toml
├── requirements.txt
└── README.md
```

## 📄 Licença

MIT
