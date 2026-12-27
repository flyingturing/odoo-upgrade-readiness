"""Quick heuristic scan of custom Odoo addons for well-known upgrade-break patterns."""

from .scanner import VERSIONBRIDGE_URL, FOOTER

__version__ = "0.1.0"
__all__ = ["VERSIONBRIDGE_URL", "FOOTER", "__version__"]
