"""ADVERSARY — risk engine for Bittensor subnet economics.

`metrics.py`  : explainable "risk score" computed from chain data
`attacks.py`  : Yuma-lite incentive simulator (Sybil / copy / cartel / free-ride)
"""
from __future__ import annotations

from . import attacks, chain, metrics  # noqa: F401

__all__ = ["chain", "metrics", "attacks"]
__version__ = "0.1.0"
