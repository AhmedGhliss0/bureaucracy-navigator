"""Application layer: use cases and ports.

Use cases orchestrate the domain through ports (``typing.Protocol`` classes) such as
Retriever, Embedder, Reranker, LlmProvider and DocumentStore. Adapters implement the ports;
this layer never knows which one.
"""
