import openai
from config import (
    AZURE_OPENAI_ENDPOINT,
    AZURE_OPENAI_API_KEY,
    AZURE_EMBED_DEPLOYMENT,
    AZURE_CHAT_DEPLOYMENT,
)

client = openai.AzureOpenAI(
    api_key=AZURE_OPENAI_API_KEY,
    api_version="2024-10-21",
    azure_endpoint=AZURE_OPENAI_ENDPOINT,
)

def embed_texts(texts):
    resp = client.embeddings.create(
        model=AZURE_EMBED_DEPLOYMENT,
        input=texts
    )
    return [d.embedding for d in resp.data]

def chat_generate(messages, temperature=0.3):
    return client.chat.completions.create(
        model=AZURE_CHAT_DEPLOYMENT,
        messages=messages,
        temperature=temperature,
    )