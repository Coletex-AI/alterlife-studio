# Integração do TVideo com Agentes de IA

Este guia demonstra como utilizar o TVideo como uma poderosa fonte de contexto para agentes autônomos e pipelines de RAG (Retrieval-Augmented Generation).

## Usando a API para Contexto

O TVideo foi projetado para alimentar Agentes de IA com o conteúdo extraído de vídeos do YouTube.
Ao usar o endpoint `/process` com `format_type="context"`, o TVideo otimiza o texto gerado especificamente para inserção em bancos de dados vetoriais (Vector DBs) e consumo por LLMs, removendo formatações desnecessárias focadas em humanos e priorizando dados densos e timelines.

## Integração com LangChain

LangChain é o framework mais popular para construção de aplicações impulsionadas por LLMs.
Você pode usar a saída do TVideo para criar `Documents` no LangChain, permitindo criar um sistema de QA avançado.

Veja um exemplo completo em Python no arquivo `langchain_example.py`.

## Integração com CrewAI

CrewAI permite orquestrar agentes colaborativos. O TVideo pode ser utilizado criando uma `Tool` customizada para os seus agentes de pesquisa.

Exemplo de estrutura conceitual para CrewAI:
```python
from crewai import Agent, Task, Crew
from langchain.tools import tool
import requests

@tool("Processador de Video TVideo")
def process_video_tool(url: str) -> str:
    """Extrai contexto e transcrição de um vídeo do YouTube."""
    response = requests.post("http://localhost:8000/process", json={"url": url, "format_type": "context"})
    return response.json().get("content", "Erro ao processar")

researcher = Agent(
    role='Pesquisador de Vídeos',
    goal='Extrair e analisar informações de palestras no YouTube',
    backstory='Você é um analista especializado em resumir vídeos técnicos usando o TVideo.',
    tools=[process_video_tool],
    verbose=True
)
```

## Integração com Agentes no n8n

O n8n introduziu recentemente nós do tipo "AI Agent".
Para conectar o TVideo:
1. Adicione um nó **AI Agent**.
2. Na seção de ferramentas (Tools), adicione um **HTTP Request Tool**.
3. Configure este HTTP Request Tool para bater na rota `POST /process` do TVideo.
4. O seu Agente n8n agora poderá decidir autonomamente processar vídeos do YouTube se o usuário pedir informações sobre um vídeo específico!

## Integração com Model Context Protocol (MCP) - Futuro

O MCP é o padrão emergente para fornecer ferramentas a Assistentes (como Claude Desktop).
Em atualizações futuras, o TVideo oferecerá um Servidor MCP nativo, permitindo que agentes LLM busquem, processem e conversem sobre vídeos sem a necessidade de código customizado.
