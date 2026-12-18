"""Entrypoints: FastAPI app, CLI commands and the composition root.

The composition root is the only place that knows which adapter implements which port,
chosen from settings. Nothing else imports adapters by name.
"""
