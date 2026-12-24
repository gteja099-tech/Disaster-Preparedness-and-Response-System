"""Lightweight lexical BM25-like retrieval fallback with Indic keyword bridges."""

from __future__ import annotations

import math
from collections import Counter

from saathi_ai.embeddings.chunker import KnowledgeChunk
from saathi_ai.embeddings.preprocess import tokenize_multilingual
from saathi_ai.retrieval.faiss_store import RetrievedChunk

# Common non-negation stopwords ignored only during lexical BM25 scoring
# so out-of-domain questions do not match on function words like "what/is/the/for".
# Negations (not, no, never, don't, नहीं, मत, వద్దు) are intentionally NOT in this set.
_LEXICAL_STOPWORDS: frozenset[str] = frozenset(
    {
        "the", "and", "for", "are", "but", "you", "all", "can", "was", "one",
        "our", "out", "day", "get", "has", "him", "his", "how", "man", "new",
        "now", "old", "see", "way", "who", "boy", "did", "its", "let", "put",
        "say", "she", "too", "use", "what", "when", "where", "which", "why",
        "this", "that", "with", "from", "have", "will", "would", "could",
        "should", "into", "about", "there", "their", "they", "them", "then",
        "than", "some", "such", "also", "very", "just", "over", "does", "done",
        "were", "been", "being", "have", "had", "may", "might", "shall", "is",
        "am", "an", "as", "at", "be", "by", "do", "go", "if", "in", "it", "of",
        "on", "or", "so", "to", "up", "we", "me", "my", "us", "best", "rules",
        # Hindi non-negation postpositions/auxiliaries
        "के", "का", "की", "को", "में", "से", "पर", "है", "हैं", "हूँ", "था",
        "थी", "थे", "क्या", "कैसे", "क्यों", "चाहिए", "करें", "करना", "होता",
        "होती", "होते", "लगने", "और", "या", "तो", "भी", "यह", "वह",
        # Telugu non-negation postpositions/auxiliaries
        "మరియు", "లేదా", "కోసం", "లో", "పై", "కి", "కు", "తో", "నుండి",
        "ఏమి", "ఎలా", "ఎందుకు", "చేయాలి", "ఉండాలి", "ఉంది", "ఉన్నాయి",
    }
)

# Curated disaster-domain cross-lingual bridges so Hindi/Telugu/mixed queries
# still retrieve verified English facts when embedding weights are unavailable.
CROSS_LINGUAL_TERMS: dict[str, list[str]] = {
    # Hindi
    "बाढ़": ["flood", "floodwater", "water"],
    "पानी": ["water", "floodwater"],
    "चक्रवात": ["cyclone", "storm", "wind"],
    "तूफान": ["cyclone", "storm", "thunderstorm"],
    "भूकंप": ["earthquake", "shaking"],
    "घर": ["indoors", "inside", "home", "house"],
    "अंदर": ["indoors", "inside"],
    "बाहर": ["outdoors", "outside"],
    "आग": ["fire", "flames", "smoke"],
    "धुआं": ["smoke", "fire"],
    "भूस्खलन": ["landslide", "slope", "debris"],
    "बिजली": ["lightning", "electricity", "power"],
    "तैयारी": ["prepare", "preparedness", "kit"],
    "किट": ["kit", "supplies", "emergency"],
    "लिफ्ट": ["lift", "elevator"],
    "सीढ़ी": ["stairs", "staircase"],
    "दवा": ["medicines", "medical", "prescription"],
    "बच्चे": ["children", "child"],
    "पेड़": ["tree", "trees"],
    "हेल्पलाइन": ["helpline", "112", "1077", "101", "108"],
    "आपातकाल": ["emergency", "112"],
    "बचाव": ["rescue", "evacuate", "evacuation"],
    "पीने": ["drinking", "boiled", "chlorinated", "water"],
    "जूते": ["rubber", "shoes"],
    # Telugu
    "వరద": ["flood", "floodwater"],
    "వరదలు": ["flood", "floodwater"],
    "నీరు": ["water", "drinking", "floodwater"],
    "తుఫాను": ["cyclone", "storm", "thunderstorm"],
    "భూకంపం": ["earthquake", "shaking"],
    "ఇంట్లో": ["indoors", "inside", "home"],
    "లోపల": ["indoors", "inside"],
    "బయట": ["outdoors", "outside"],
    "అగ్ని": ["fire", "flames"],
    "మంటలు": ["fire", "flames"],
    "పొగ": ["smoke", "fire"],
    "కొండచరియలు": ["landslide", "slope", "debris"],
    "పిడుగు": ["lightning", "thunderstorm"],
    "ఉరుములు": ["thunder", "thunderstorm", "30/30"],
    "సిద్ధం": ["prepare", "preparedness"],
    "కిట్": ["kit", "supplies", "emergency"],
    "లిఫ్ట్": ["lift", "elevator"],
    "మెట్లు": ["stairs", "staircase"],
    "మందులు": ["medicines", "medical", "prescription"],
    "పిల్లలు": ["children", "child"],
    "చెట్టు": ["tree", "trees"],
    "చెట్ల": ["tree", "trees"],
    "అత్యవసర": ["emergency", "112"],
    "సహాయం": ["help", "rescue", "112"],
    "రబ్బర్": ["rubber", "shoes"],
    "షూస్": ["shoes", "rubber"],
    # Romanized Hinglish / Tenglish common terms
    "baadh": ["flood", "floodwater"],
    "varada": ["flood", "floodwater"],
    "bhukamp": ["earthquake", "shaking"],
    "bhukampam": ["earthquake", "shaking"],
    "tufan": ["cyclone", "storm"],
    "toofan": ["cyclone", "storm"],
    "aag": ["fire", "flames"],
    "manta": ["fire", "flames"],
    "bijli": ["lightning", "power"],
    "pidugu": ["lightning", "thunderstorm"],
    "taiyari": ["prepare", "preparedness"],
    "siddham": ["prepare", "preparedness"],
}


def expand_tokens(tokens: list[str]) -> list[str]:
    expanded: list[str] = list(tokens)
    for tok in tokens:
        mapped = CROSS_LINGUAL_TERMS.get(tok)
        if mapped:
            expanded.extend(mapped)
    return expanded


class LexicalRetriever:
    """BM25-inspired retriever requiring zero external ML models or weights."""

    def __init__(self, chunks: list[KnowledgeChunk], k1: float = 1.4, b: float = 0.7) -> None:
        self.chunks = list(chunks)
        self.k1 = k1
        self.b = b
        self._doc_tokens: list[list[str]] = []
        self._doc_tf: list[Counter[str]] = []
        self._df: Counter[str] = Counter()
        self._avg_len: float = 1.0
        self._build()

    def _build(self) -> None:
        total_len = 0
        for chunk in self.chunks:
            tokens = expand_tokens(tokenize_multilingual(chunk.embedText))
            self._doc_tokens.append(tokens)
            tf = Counter(tokens)
            self._doc_tf.append(tf)
            total_len += len(tokens)
            for term in tf.keys():
                self._df[term] += 1
        self._avg_len = (total_len / len(self.chunks)) if self.chunks else 1.0

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        hazard: str | None = None,
        location_id: str | None = None,
        lang: str | None = None,
        approved_source_ids: set[str] | None = None,
        deduplicate: bool = True,
    ) -> list[RetrievedChunk]:
        if not self.chunks:
            return []
        q_raw = [t for t in tokenize_multilingual(query) if t not in _LEXICAL_STOPWORDS]
        q_tokens = expand_tokens(q_raw)
        if not q_tokens:
            return []
        q_unique = list(dict.fromkeys(q_tokens))
        n_docs = len(self.chunks)

        # Separate terms present in the corpus from unseen words (including untranslated Indic tokens)
        # so unseen non-Latin words don't artificially crush BM25 scores on valid cross-lingual queries.
        in_vocab_terms = [t for t in q_unique if self._df.get(t, 0) > 0]
        if not in_vocab_terms:
            return []

        raw_hits: list[tuple[float, KnowledgeChunk]] = []
        max_possible = 0.0
        for term in in_vocab_terms:
            df = self._df[term]
            idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1.0)
            max_possible += idf * (self.k1 + 1.0)
        if max_possible <= 0.0:
            max_possible = 1.0

        # When no hazard is detected/specified, require reasonable vocabulary overlap
        # so out-of-domain questions mentioning one generic word (e.g. "evacuation") abstain.
        english_content_tokens = [t for t in q_raw if t.isascii() and not t.isdigit()]
        matched_english_tokens = [t for t in english_content_tokens if self._df.get(t, 0) > 0]
        if hazard is None and len(english_content_tokens) >= 4:
            overlap_ratio = len(matched_english_tokens) / len(english_content_tokens)
            if overlap_ratio < 0.35:
                return []

        for idx, chunk in enumerate(self.chunks):
            if approved_source_ids is not None:
                if not any(sid in approved_source_ids for sid in chunk.sourceIds):
                    continue
            if hazard and chunk.hazard not in {hazard, "general"}:
                continue
            if location_id and chunk.locationId not in {location_id, "IN-GENERAL"}:
                continue
            if lang and chunk.contentLang != lang:
                if not (lang in {"hi", "te"} and chunk.contentLang == "en"):
                    continue

            tf_map = self._doc_tf[idx]
            doc_len = len(self._doc_tokens[idx]) or 1
            score = 0.0
            for term in in_vocab_terms:
                tf = tf_map.get(term, 0)
                if tf == 0:
                    continue
                df = self._df[term]
                idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1.0)
                denom = tf + self.k1 * (1.0 - self.b + self.b * (doc_len / self._avg_len))
                score += idf * ((tf * (self.k1 + 1.0)) / denom)

            if score <= 0.0:
                continue
            norm_score = min(1.0, score / max_possible * 2.2)
            if location_id and chunk.locationId == location_id and location_id != "IN-GENERAL":
                norm_score = min(1.0, norm_score + 0.04)
            if hazard and chunk.hazard == hazard:
                norm_score = min(1.0, norm_score + 0.03)
            raw_hits.append((norm_score, chunk))

        raw_hits.sort(key=lambda item: item[0], reverse=True)
        hits: list[RetrievedChunk] = []
        seen_text: set[str] = set()
        for score, chunk in raw_hits:
            if deduplicate:
                sig = " ".join(chunk.text.lower().split())
                if sig in seen_text:
                    continue
                seen_text.add(sig)
            hits.append(RetrievedChunk(chunk=chunk, score=float(score), backend="lexical"))
            if len(hits) >= top_k:
                break
        return hits
