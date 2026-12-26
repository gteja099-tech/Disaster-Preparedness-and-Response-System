"""Test-only repository and AI engine doubles for development and pytest."""

from __future__ import annotations

import copy
from typing import Any
import uuid

from saathi_api.services.planning import recount_checklist
from saathi_api.utils.common import utc_iso


class InMemoryStore:
    """In-memory test double implementing the saathi_db repository contract."""

    def __init__(self) -> None:
        self.users_by_id: dict[str, dict[str, Any]] = {}
        self.users_by_email: dict[str, str] = {}
        self.sessions: dict[str, dict[str, Any]] = {}
        self.plans: dict[str, dict[str, Any]] = {}
        self.inventory: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
        self.drills: dict[tuple[str, str], list[dict[str, Any]]] = {}
        self.closed = False

    def create_user(self, email: str, password_hash: str) -> dict[str, Any]:
        uid = str(uuid.uuid4())
        user = {
            "id": uid,
            "email": email,
            "passwordHash": password_hash,
            "createdAt": utc_iso(),
        }
        self.users_by_id[uid] = user
        self.users_by_email[email] = uid
        return copy.deepcopy(user)

    def find_user(self, email: str) -> dict[str, Any] | None:
        uid = self.users_by_email.get(email)
        if not uid:
            return None
        return copy.deepcopy(self.users_by_id.get(uid))

    def get_user(self, user_id: str) -> dict[str, Any] | None:
        user = self.users_by_id.get(user_id)
        return copy.deepcopy(user) if user else None

    def put_session(self, token_hash: str, session: dict[str, Any]) -> None:
        self.sessions[token_hash] = copy.deepcopy(session)

    def get_session(self, token_hash: str) -> dict[str, Any] | None:
        sess = self.sessions.get(token_hash)
        return copy.deepcopy(sess) if sess else None

    def delete_session(self, token_hash: str) -> None:
        self.sessions.pop(token_hash, None)

    def create_plan(self, owner_id: str, plan: dict[str, Any]) -> dict[str, Any]:
        pid = str(uuid.uuid4())
        stored = copy.deepcopy(plan)
        stored["id"] = pid
        stored["ownerId"] = owner_id
        self.plans[pid] = stored
        return copy.deepcopy(stored)

    def get_plan(self, owner_id: str, plan_id: str) -> dict[str, Any] | None:
        plan = self.plans.get(plan_id)
        if not plan or plan.get("ownerId") != owner_id:
            return None
        return copy.deepcopy(plan)

    def list_plans(self, owner_id: str, page: int, size: int) -> dict[str, Any]:
        owned = [
            copy.deepcopy(p)
            for p in self.plans.values()
            if p.get("ownerId") == owner_id
        ]
        owned.sort(key=lambda p: p.get("createdAt", ""), reverse=True)
        total = len(owned)
        start = (page - 1) * size
        end = start + size
        return {"items": owned[start:end], "total": total}

    def replace_plan(
        self,
        owner_id: str,
        plan_id: str,
        version: int,
        replacement: dict[str, Any],
    ) -> dict[str, Any] | None:
        current = self.plans.get(plan_id)
        if not current or current.get("ownerId") != owner_id:
            return None
        if int(current.get("version", 1)) != version:
            return None
        new_doc = copy.deepcopy(replacement)
        new_doc["id"] = plan_id
        new_doc["ownerId"] = owner_id
        new_doc["version"] = version + 1
        self.plans[plan_id] = new_doc
        return copy.deepcopy(new_doc)

    def set_done(
        self,
        owner_id: str,
        plan_id: str,
        version: int,
        item_id: str,
        done: bool,
    ) -> dict[str, Any] | None:
        current = self.plans.get(plan_id)
        if not current or current.get("ownerId") != owner_id:
            return None
        if int(current.get("version", 1)) != version:
            return None
        updated = copy.deepcopy(current)
        for item in updated.get("checklist", []):
            if item.get("id") == item_id:
                item["done"] = done
        done_count, total_count = recount_checklist(updated.get("checklist", []))
        updated["doneCount"] = done_count
        updated["totalCount"] = total_count
        updated["version"] = version + 1
        updated["updatedAt"] = utc_iso()
        self.plans[plan_id] = updated
        return copy.deepcopy(updated)

    def delete_plan(self, owner_id: str, plan_id: str, version: int) -> bool:
        current = self.plans.get(plan_id)
        if not current or current.get("ownerId") != owner_id:
            return False
        if int(current.get("version", 1)) != version:
            return False
        del self.plans[plan_id]
        self.inventory.pop((owner_id, plan_id), None)
        self.drills.pop((owner_id, plan_id), None)
        return True

    def list_inventory(self, owner_id: str, plan_id: str) -> list[dict[str, Any]]:
        bucket = self.inventory.get((owner_id, plan_id), {})
        return [copy.deepcopy(v) for v in bucket.values()]

    def put_inventory(
        self,
        owner_id: str,
        plan_id: str,
        item_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any] | None:
        bucket = self.inventory.setdefault((owner_id, plan_id), {})
        existing = bucket.get(item_id)
        incoming_ver = int(payload.get("version", 1))
        if existing is not None:
            if int(existing.get("version", 1)) != incoming_ver:
                return None
            saved = copy.deepcopy(payload)
            saved["version"] = incoming_ver + 1
        else:
            saved = copy.deepcopy(payload)
            saved["version"] = 1
        bucket[item_id] = saved
        return copy.deepcopy(saved)

    def delete_inventory(
        self,
        owner_id: str,
        plan_id: str,
        item_id: str,
        version: int,
    ) -> bool:
        bucket = self.inventory.get((owner_id, plan_id), {})
        existing = bucket.get(item_id)
        if not existing or int(existing.get("version", 1)) != version:
            return False
        del bucket[item_id]
        return True

    def budget_snapshot(self, owner_id: str, plan_id: str) -> list[dict[str, Any]]:
        return self.list_inventory(owner_id, plan_id)

    def add_drill(
        self,
        owner_id: str,
        plan_id: str,
        version: int,
        run: dict[str, Any],
    ) -> dict[str, Any]:
        did = str(uuid.uuid4())
        stored = copy.deepcopy(run)
        stored["id"] = did
        stored["planId"] = plan_id
        stored["planVersion"] = version
        self.drills.setdefault((owner_id, plan_id), []).append(stored)
        return copy.deepcopy(stored)

    def list_drills(self, owner_id: str, plan_id: str, size: int) -> list[dict[str, Any]]:
        items = self.drills.get((owner_id, plan_id), [])
        return [copy.deepcopy(d) for d in reversed(items[-size:])]

    def get_drill(self, owner_id: str, plan_id: str, drill_id: str) -> dict[str, Any] | None:
        for d in self.drills.get((owner_id, plan_id), []):
            if d.get("id") == drill_id:
                return copy.deepcopy(d)
        return None

    def delete_drill(self, owner_id: str, plan_id: str, drill_id: str) -> bool:
        items = self.drills.get((owner_id, plan_id), [])
        for idx, d in enumerate(items):
            if d.get("id") == drill_id:
                del items[idx]
                return True
        return False

    def health(self) -> str:
        return "unavailable" if self.closed else "ok"

    def close(self) -> None:
        self.closed = True


class FakeAIEngine:
    """Test double implementing the saathi_ai engine contract."""

    def __init__(self, fail_calls: bool = False) -> None:
        self.fail_calls = fail_calls
        self.last_answer_payload: dict[str, Any] | None = None
        self.last_scan_bytes: bytes | None = None
        self.closed = False

    def answer(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.last_answer_payload = payload
        if self.fail_calls:
            raise RuntimeError("Simulated raw model API key/stacktrace error")
        mode = "generated" if payload.get("allowCloud") else "extractive"
        return {
            "mode": mode,
            "contentLang": payload.get("lang", "en"),
            "answer": f"Preparedness advice for {payload.get('hazard')}: store water and follow NDMA guidance.",
            "claims": [],
            "sources": ["NDMA-FLOOD-2024", "UNTRUSTED-FAKE-SOURCE"],
            "notice": "Verified AI response.",
        }

    def organize(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.fail_calls:
            raise RuntimeError("Simulated organize failure")
        return {
            "summary": "AI-organized family readiness summary.",
            "summaryMode": "ai",
            "extraChecklist": [{"id": "ai-tip-1", "title": "Save offline maps on phones."}],
        }

    def check_claim(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.fail_calls:
            raise RuntimeError("Simulated claim check failure")
        claim = str(payload.get("claim", "")).lower()
        if "drink floodwater" in claim:
            return {
                "verdict": "contradicted",
                "explanation": "Floodwater is often contaminated; always boil or chlorinate water.",
                "evidence": ["NDMA flood guidelines require boiling or chlorinating drinking water."],
                "sources": ["NDMA-FLOOD-2024"],
                "contentLang": payload.get("lang", "en"),
                "notice": "",
            }
        return {
            "verdict": "supported",
            "explanation": "Consistent with official NDMA preparedness guidance.",
            "evidence": ["Official NDMA guidance supports storing potable water."],
            "sources": ["NDMA-FLOOD-2024"],
            "contentLang": payload.get("lang", "en"),
            "notice": "",
        }

    def coach(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.fail_calls:
            raise RuntimeError("Simulated coach failure")
        return {
            "mode": "ai",
            "tips": ["Write down your backup meeting point on a laminated card."],
        }

    def simplify(self, pdf_bytes: bytes, lang: str) -> dict[str, Any]:
        if self.fail_calls:
            raise RuntimeError("Simulated simplify failure")
        return {
            "mode": "simplified",
            "contentLang": lang,
            "pageCount": 1,
            "points": [{"page": 1, "text": "Keep emergency contacts and water ready."}],
            "uncertainPages": [],
            "notice": "User document simplified; separate from official guidance.",
        }

    def scan(self, image_bytes: bytes, allowed_items: list[str], lang: str) -> dict[str, Any]:
        self.last_scan_bytes = image_bytes
        if self.fail_calls:
            raise RuntimeError("Simulated scan failure")
        suggested = [item for item in ("water_potable", "first_aid_kit") if item in allowed_items]
        return {
            "mode": "vision",
            "suggestedItems": [{"itemId": s, "confidence": 0.91} for s in suggested],
        }

    def health(self) -> str:
        return "unavailable" if self.closed else "ok"

    def close(self) -> None:
        self.closed = True
