import logging
import json
from typing import List, Dict, Any, Optional
import ollama
from pydantic import BaseModel, ValidationError

from tvideo.config import config

logger = logging.getLogger(__name__)

class AnswerResponse(BaseModel):
    answer: str
    start_time: float

class LLMClient:
    """
    Interface para interação com o LLM via Ollama.
    """
    
    def __init__(self, base_url: Optional[str] = None, model: Optional[str] = None):
        """
        Inicializa o cliente Ollama.
        
        Args:
            base_url (str, optional): URL base do Ollama.
            model (str, optional): Nome do modelo padrão.
        """
        self.base_url = base_url or getattr(config, 'ollama_base_url', 'http://localhost:11434')
        self.model = model or getattr(config, 'ollama_model', 'llama3')
        
        try:
            self.client = ollama.Client(host=self.base_url)
        except Exception as e:
            logger.error(f"Erro ao inicializar cliente Ollama: {e}")
            self.client = None

    def check_connection(self) -> bool:
        """
        Verifica se o servidor Ollama está acessível.
        
        Returns:
            bool: Verdadeiro se conectado com sucesso.
        """
        if not self.client:
            return False
            
        try:
            self.client.list()
            return True
        except Exception as e:
            logger.error(f"Falha na conexão com Ollama: {e}")
            return False

    def list_models(self) -> List[str]:
        """
        Lista os modelos disponíveis no Ollama.
        
        Returns:
            List[str]: Nomes dos modelos.
        """
        if not self.check_connection():
            return []
            
        try:
            response = self.client.list()
            models_list = getattr(response, "models", None)
            if models_list is None and isinstance(response, dict):
                models_list = response.get("models", [])
            
            names = []
            for m in (models_list or []):
                name = getattr(m, "model", None)
                if not name and isinstance(m, dict):
                    name = m.get("model") or m.get("name")
                if name:
                    names.append(str(name))
            return names
        except Exception as e:
            logger.error(f"Erro ao listar modelos: {e}")
            return []

    def generate(self, prompt: str, system: Optional[str] = None, temperature: float = 0.3) -> str:
        """
        Gera texto com base em um prompt.
        
        Args:
            prompt (str): Texto de entrada.
            system (str, optional): Prompt de sistema opcional.
            temperature (float): Temperatura para geração (criatividade).
            
        Returns:
            str: Texto gerado.
        """
        if not self.check_connection():
            raise ConnectionError("Não foi possível conectar ao servidor Ollama.")
            
        try:
            options = {"temperature": temperature, "num_ctx": 16384}
            response = self.client.generate(
                model=self.model,
                prompt=prompt,
                system=system or "",
                options=options
            )
            return response.get('response', '')
        except Exception as e:
            logger.error(f"Erro na geração de texto: {e}")
            raise

    def chat(self, messages: List[Dict[str, str]], temperature: float = 0.3) -> str:
        """
        Interação de chat usando lista de mensagens.
        
        Args:
            messages (List[Dict[str, str]]): Lista de mensagens (role/content).
            temperature (float): Temperatura de geração.
            
        Returns:
            str: Resposta do modelo.
        """
        if not self.check_connection():
            raise ConnectionError("Não foi possível conectar ao servidor Ollama.")
            
        try:
            options = {"temperature": temperature, "num_ctx": 16384}
            response = self.client.chat(
                model=self.model,
                messages=messages,
                options=options
            )
            return response.get('message', {}).get('content', '')
        except Exception as e:
            logger.error(f"Erro no chat: {e}")
            raise

    def summarize(self, text: str, prompt_template: Optional[str] = None, language: Optional[str] = None) -> str:
        """
        Resume o texto fornecido.
        
        Args:
            text (str): Texto para resumir.
            prompt_template (str, optional): Template do prompt.
            language (str, optional): Idioma da resposta.
            
        Returns:
            str: Resumo gerado.
        """
        lang = language or "português"
        template = prompt_template or f"Faça um resumo claro e conciso do seguinte texto em {lang}. Responda apenas com o resumo.\n\nTexto:\n{{text}}"
        
        prompt = template.format(text=text)
        return self.generate(prompt=prompt, temperature=0.2)

    def answer_with_context(self, question: str, context: str, video_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Gera uma resposta com base no contexto, e retorna os dados em formato JSON estruturado.
        Identifica o melhor timestamp.
        
        Args:
            question (str): Pergunta do usuário.
            context (str): Contexto (chunks) para basear a resposta.
            video_id (str, optional): ID do vídeo associado.
            
        Returns:
            Dict[str, Any]: Dicionário contendo 'answer' (str) e 'start_time' (float).
        """
        system_prompt = (
            "Você é um assistente útil e preciso. Analise o contexto a seguir para responder à pergunta. "
            "O contexto inclui carimbos de tempo (timestamps) indicando a posição de cada parte no vídeo. "
            "Você DEVE retornar APENAS um objeto JSON válido, aderindo estritamente a este formato:\n"
            "{\n"
            '  "answer": "sua resposta detalhada aqui",\n'
            '  "start_time": 123.45\n'
            "}\n"
            "Onde `start_time` é o carimbo de tempo em segundos mais relevante para o início da sua resposta. "
            "Se você não encontrar a resposta no contexto, escreva 'Não encontrei a resposta no vídeo' e retorne `start_time` como 0.0. "
            "Não inclua nenhum texto adicional além do JSON gerado."
        )
        
        user_prompt = f"Contexto:\n{context}\n\nPergunta:\n{question}"
        
        if not self.check_connection():
            raise ConnectionError("Não foi possível conectar ao servidor Ollama.")
            
        try:
            # Solicita formato JSON ao Ollama
            response = self.client.generate(
                model=self.model,
                prompt=user_prompt,
                system=system_prompt,
                format="json",
                options={"temperature": 0.1}
            )
            
            content = response.get('response', '')
            try:
                parsed_json = json.loads(content)
                if isinstance(parsed_json, dict):
                    if "answer" in parsed_json:
                        st_time = parsed_json.get("start_time", 0.0)
                        try:
                            st_time = float(st_time)
                        except (ValueError, TypeError):
                            st_time = 0.0
                        return {"answer": str(parsed_json["answer"]), "start_time": st_time}
                    vals = [f"{v}" for v in parsed_json.values() if isinstance(v, str)]
                    return {"answer": "\n".join(vals) if vals else content, "start_time": 0.0}
            except Exception as e:
                logger.warning(f"Falha ao interpretar JSON da resposta: {e}. Resposta original: {content}")
            return {
                "answer": content,
                "start_time": 0.0
            }
                
        except Exception as e:
            logger.error(f"Erro ao responder com contexto: {e}")
            raise
