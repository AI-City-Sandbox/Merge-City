"""Merge City simulation engine.

Pure, deterministic, standard-library-only Python. The engine never touches
the network, the filesystem, or the clock: the same inputs always produce the
same outputs, so every city day can be replayed and audited from the
version-controlled data files alone.

GitHub automation lives in scripts/; the test suite lives in tests/.
"""

from .util import ENGINE_VERSION

__all__ = ["ENGINE_VERSION"]
