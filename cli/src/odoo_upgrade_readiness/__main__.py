"""Allow ``python -m odoo_upgrade_readiness``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
