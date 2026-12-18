"""Adapters: implementations of the application ports.

Postgres retrieval (FTS german + pgvector), Cohere and local embedders and rerankers,
Mistral/Groq/Ollama providers, the allow-listed crawler. Each adapter has contract tests
proving it honours the port's semantics.
"""
