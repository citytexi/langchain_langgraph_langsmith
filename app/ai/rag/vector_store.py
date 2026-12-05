import os
from langchain_ollama import OllamaEmbeddings
from langchain_postgres import PGVector

# langchain_postgres는 psycopg3 드라이버 사용 (postgresql+psycopg://)
_DATABASE_URL = os.getenv("DATABASE_URL", "").replace(
    "postgresql://", "postgresql+psycopg://"
)

# 로컬 임베딩 (Ollama). Claude API는 임베딩을 제공하지 않음
# bge-m3: 한국어 포함 다국어 지원, 1024차원. 사전 준비: ollama pull bge-m3
embeddings = OllamaEmbeddings(model="bge-m3")

# PGVector객체가 만들어지는 시점에 아래 테이블2개가 자동으로 생성
# langchain_pg_collection(컬렉션 목록 테이블), langchain_pg_embedding(실제 데이터 테이블)  
# langchain_pg_embedding : id, collection_id, embedding(vector), document(text) 컬럼으로 구성
    
vector_store = PGVector(
    embeddings=embeddings,
    connection=_DATABASE_URL,
    collection_name="documents",
    use_jsonb=True,
)
