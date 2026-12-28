"""Adversary — Bittensor subnet ekonomisi risk motoru.

`metrics.py`  : zincir verisinden açıklanabilir "Risk Skoru"
`attacks.py`  : Yuma-lite teşvik simülatörü (Sybil / kopyalama / kartel / bedavacı)
"""
from __future__ import annotations

from . import attacks, chain, metrics  # noqa: F401

__all__ = ["chain", "metrics", "attacks"]
__version__ = "0.1.0"
