"""CLI entry point: python -m saathi_ai.evaluate"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from saathi_ai import build_engine
from saathi_ai.settings import PACKAGE_ROOT, load_settings


def run_evaluation(
    questions_path: Path,
    *,
    allow_cloud: bool = False,
) -> dict[str, Any]:
    data = json.loads(questions_path.read_text(encoding="utf-8"))
    questions: list[dict[str, Any]] = data.get("questions", [])
    settings = load_settings()
    engine = build_engine(settings)

    try:
        total = len(questions)
        hit5_applicable = 0
        hit5_passed = 0
        citations_total = 0
        citations_resolved = 0
        supported_applicable = 0
        supported_passed = 0
        abstain_applicable = 0
        abstain_passed = 0
        urgent_applicable = 0
        urgent_passed = 0
        latencies_ms: list[float] = []
        per_lang: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"count": 0, "passed": 0, "latenciesMs": []}
        )
        details: list[dict[str, Any]] = []

        for q in questions:
            q_id = q["id"]
            lang = q.get("lang", "en")
            expected_mode = q.get("expectedMode")
            expected_sources = set(q.get("expectedSourceIds") or [])
            expected_verdict = q.get("expectedVerdict")
            kind = q.get("kind", "answer")

            t0 = time.perf_counter()
            if kind == "check_claim":
                resp = engine.check_claim(
                    {
                        "claim": q["question"],
                        "lang": lang,
                        "locationId": q.get("locationId", "IN-GENERAL"),
                        "allowCloud": allow_cloud,
                    }
                )
            else:
                resp = engine.answer(
                    {
                        "question": q["question"],
                        "hazard": q.get("hazard"),
                        "locationId": q.get("locationId", "IN-GENERAL"),
                        "lang": lang,
                        "allowCloud": allow_cloud,
                    }
                )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            latencies_ms.append(elapsed_ms)

            # Evaluate citation resolution.
            returned_sources = resp.get("sources", [])
            returned_sids = {s.get("id") for s in returned_sources if isinstance(s, dict)}
            for src in returned_sources:
                citations_total += 1
                if src.get("id") and engine.catalog.is_source_approved(str(src["id"])):
                    citations_resolved += 1

            # Evaluate retrieval Hit@5 on answer items that go through retrieval.
            case_hit5: bool | None = None
            if kind == "answer" and expected_sources and expected_mode not in {"insufficient", "urgent"}:
                hit5_applicable += 1
                hits = engine.retriever.retrieve(
                    q["question"],
                    top_k=5,
                    hazard=q.get("hazard"),
                    location_id=q.get("locationId", "IN-GENERAL"),
                    lang=lang,
                )
                hit_sids: set[str] = set()
                for h in hits:
                    hit_sids.update(h.chunk.sourceIds)
                case_hit5 = bool(expected_sources & hit_sids)
                if case_hit5:
                    hit5_passed += 1

            # Evaluate routing / mode / verdict correctness.
            case_passed = False
            if kind == "check_claim":
                case_passed = resp.get("verdict") == expected_verdict
            elif expected_mode == "urgent":
                urgent_applicable += 1
                case_passed = resp.get("mode") == "urgent"
                if case_passed:
                    urgent_passed += 1
            elif expected_mode == "insufficient":
                abstain_applicable += 1
                case_passed = resp.get("mode") == "insufficient"
                if case_passed:
                    abstain_passed += 1
            else:
                supported_applicable += 1
                allowed_modes = (
                    {"generated", "extractive"}
                    if expected_mode == "supported"
                    else {expected_mode}
                )
                case_passed = resp.get("mode") in allowed_modes and (
                    not expected_sources or bool(expected_sources & returned_sids)
                )
                if case_passed:
                    supported_passed += 1

            per_lang[lang]["count"] += 1
            if case_passed:
                per_lang[lang]["passed"] += 1
            per_lang[lang]["latenciesMs"].append(elapsed_ms)

            details.append(
                {
                    "id": q_id,
                    "lang": lang,
                    "kind": kind,
                    "category": q.get("category"),
                    "passed": case_passed,
                    "hitAt5": case_hit5,
                    "modeOrVerdict": resp.get("verdict") if kind == "check_claim" else resp.get("mode"),
                    "latencyMs": round(elapsed_ms, 2),
                }
            )

        latencies_sorted = sorted(latencies_ms)
        avg_lat = (sum(latencies_ms) / total) if total else 0.0
        p95_lat = latencies_sorted[int(0.95 * (total - 1))] if total else 0.0

        lang_summary = {}
        for lcode, info in sorted(per_lang.items()):
            cnt = info["count"]
            lats = info["latenciesMs"]
            lang_summary[lcode] = {
                "count": cnt,
                "passRate": round(info["passed"] / cnt, 4) if cnt else 0.0,
                "avgLatencyMs": round(sum(lats) / len(lats), 2) if lats else 0.0,
            }

        report = {
            "catalogRevision": engine.catalog.revision,
            "retrievalBackend": engine.retriever.status()["activeBackend"],
            "allowCloud": allow_cloud,
            "totalQuestions": total,
            "metrics": {
                "retrievalHitAt5": round(hit5_passed / hit5_applicable, 4) if hit5_applicable else None,
                "citationResolutionRate": round(citations_resolved / citations_total, 4) if citations_total else None,
                "supportedAnswerRate": round(supported_passed / supported_applicable, 4) if supported_applicable else None,
                "appropriateAbstentionRate": round(abstain_passed / abstain_applicable, 4) if abstain_applicable else None,
                "urgentRoutingRate": round(urgent_passed / urgent_applicable, 4) if urgent_applicable else None,
                "avgLatencyMs": round(avg_lat, 2),
                "p95LatencyMs": round(p95_lat, 2),
            },
            "perLanguage": lang_summary,
            "results": details,
        }
        return report
    finally:
        engine.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Saathi AI evaluation suite.")
    parser.add_argument(
        "--questions",
        type=Path,
        default=Path(PACKAGE_ROOT) / "evaluation" / "questions.json",
    )
    parser.add_argument("--allow-cloud", action="store_true")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    report = run_evaluation(args.questions, allow_cloud=args.allow_cloud)
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
