"""Application layer: use cases and ports.

Use cases orchestrate the domain through ports (``typing.Protocol`` classes). Adapters
implement the ports; this layer never knows which one.
"""
