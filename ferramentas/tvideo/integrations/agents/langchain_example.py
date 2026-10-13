import requests
import json
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_core.prompts import ChatPromptTemplate
from langchain.chains import create_retrieval_chain
import os

# Defina sua API Key da OpenAI no ambiente, ex: export OPENAI_API_KEY="sk-..."
os.environ["OPENAI_API_KEY"] = os.environ.get("OPENAI_API_KEY", "SUA_API_KEY_AQUI")

TVIDEO_API_URL = "http://localhost:8000"

def get_video_context(url: str) -> str:
    """Chama a API do TVideo para extrair o contexto de um vídeo."""
    print(f"Processando vídeo: {url} no TVideo...")
    response = requests.post(
        f"{TVIDEO_API_URL}/process",
        json={
            "url": url,
            "format_type": "context" # Otimizado para RAG/Agents
        }
    )
    response.raise_for_status()
    data = response.json()
    return data.get("content", "")

def main():
    video_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ" # Exemplo de URL
    
    # 1. Obter o texto do vídeo via TVideo
    video_text = get_video_context(video_url)
    
    if not video_text:
        print("Erro: Nenhum contexto retornado.")
        return

    # 2. Criar Documento LangChain
    doc = Document(page_content=video_text, metadata={"source": video_url})
    
    # 3. Dividir o texto em chunks
    print("Dividindo texto...")
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    splits = text_splitter.split_documents([doc])
    
    # 4. Criar Vector Store (Base de dados vetorial)
    print("Criando embeddings...")
    vectorstore = FAISS.from_documents(documents=splits, embedding=OpenAIEmbeddings())
    retriever = vectorstore.as_retriever()
    
    # 5. Criar Chain de RAG
    llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0)
    system_prompt = (
        "Você é um assistente útil especializado em responder perguntas com base na transcrição do vídeo fornecida.\n"
        "Use os seguintes trechos de contexto recuperado para responder à pergunta.\n"
        "Se você não souber a resposta, diga que não sabe.\n\n"
        "{context}"
    )
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "{input}"),
    ])
    
    question_answer_chain = create_stuff_documents_chain(llm, prompt)
    rag_chain = create_retrieval_chain(retriever, question_answer_chain)
    
    # 6. Fazer uma pergunta!
    pergunta = "Qual é o tema principal deste vídeo?"
    print(f"\nPergunta: {pergunta}")
    
    response = rag_chain.invoke({"input": pergunta})
    print(f"\nResposta: {response['answer']}")

if __name__ == "__main__":
    main()
