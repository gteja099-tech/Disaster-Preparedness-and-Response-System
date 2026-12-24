"""CLI entry point: python -m saathi_ai.build_index"""

from __future__ import annotations

import argparse
import json
import sys

from saathi_ai.catalog.loader import load_catalog
from saathi_ai.retrieval.retriever import SaathiRetriever
from saathi_ai.settings import load_settings


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build the reproducible Saathi FAISS index from approved release content."
    )
    parser.add_argument(
        "--download-model",
        action="store_true",
        help="Explicitly download and cache the configured Hugging Face embedding model.",
    )
    args = parser.parse_args()

    settings = load_settings()
    catalog = load_catalog(settings.catalog_path, settings.source_registry_path)
    retriever = SaathiRetriever(settings, catalog)
    result = retriever.build_index(allow_download=args.download_model)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
