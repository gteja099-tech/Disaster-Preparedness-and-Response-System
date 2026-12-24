"""CLI entry point: python -m saathi_ai.audit"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from saathi_ai.catalog.audit_checks import audit_catalog
from saathi_ai.settings import PACKAGE_ROOT, load_settings


def main() -> int:
    settings = load_settings()
    drafts_dir = Path(PACKAGE_ROOT) / "content" / "drafts"
    report = audit_catalog(
        catalog_path=settings.catalog_path,
        registry_path=settings.source_registry_path,
        drafts_dir=drafts_dir,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
