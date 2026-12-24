"""Backend integration contract test for `from saathi_ai import build_engine`."""

from __future__ import annotations

from pathlib import Path

from saathi_ai import build_engine

AI_ROOT = Path(__file__).resolve().parent.parent


def test_backend_public_interface_contract(tmp_path: Path) -> None:
    engine = build_engine(
        {
            "catalog_path": str(AI_ROOT / "content" / "release" / "catalog.v1.json"),
            "source_registry_path": str(AI_ROOT / "content" / "sources" / "registry.json"),
            "index_dir": str(tmp_path / "idx"),
            "enable_embeddings": False,
            "ENABLE_GROQ": False,
            "LANGFUSE_ENABLED": False,
        }
    )
    try:
        health = engine.health()
        assert health["status"] == "ok"
        assert health["catalog"]["revision"] == "2026.12.24-v1"

        ans = engine.answer(
            {
                "question": "What should I do during a building fire?",
                "hazard": "fire",
                "locationId": "IN-TS-HYD",
                "lang": "en",
                "allowCloud": False,
            }
        )
        for key in ("mode", "contentLang", "answer", "claims", "sources", "notice"):
            assert key in ans

        org = engine.organize({"hazard": "cyclone", "lang": "en", "needsFlags": ["child"]})
        for key in ("revision", "summary", "mode", "priorityIds"):
            assert key in org

        chk = engine.check_claim({"claim": "Use the elevator during a fire.", "lang": "en"})
        assert chk["verdict"] == "contradicted"

        coach = engine.coach({"gapCodes": ["MISSING_DRILL_PRACTICE"], "lang": "en"})
        assert len(coach["questions"]) == 1

        simp = engine.simplify(b"invalid", "en")
        assert simp["status"] == "INVALID_PDF"

        scn = engine.scan(b"invalid", ["sup-water"], "en")
        assert scn["status"] == "INVALID_IMAGE"
    finally:
        engine.close()

    assert engine.health()["status"] == "closed"
