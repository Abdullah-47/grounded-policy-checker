"""A deliberately conservative, dependency-free policy grounding checker."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

STOP = set("a an the of to for in on at by with from is are be been being was were "
           "it they them their you your we our "
           "this that these those and or".split())
NEGATIONS = {"not", "never", "no", "cannot", "prohibited", "forbidden"}
QUALIFIERS = {"if", "unless", "only", "except", "provided", "when", "after", "before",
              "within", "at least", "at most", "up to"}
ALIASES = {
    "customers": "customer", "orders": "order", "refunds": "refund",
    "returns": "return", "returned": "return", "returning": "return",
    "days": "day", "weeks": "week", "hours": "hour",
    "fees": "fee", "charges": "charge", "charged": "charge",
    "eligible": "qualify", "qualifies": "qualify", "qualifying": "qualify",
    "receive": "get", "receives": "get", "received": "get",
    "purchased": "purchase", "purchases": "purchase",
    "items": "item", "products": "product", "requests": "request",
    "can": "may", "free": "free", "shipping": "shipping",
    "permitted": "allow", "allowed": "allow", "allows": "allow",
    "covered": "cover", "covers": "cover", "coverage": "cover",
}
TOKEN_RE = re.compile(r"\$?\d+(?:\.\d+)?%?|[a-z]+(?:'[a-z]+)?")
NUMBER_RE = re.compile(r"^\$?\d+(?:\.\d+)?%?$")


@dataclass(frozen=True)
class Verdict:
    claim: str
    verdict: str
    evidence: str | None
    reason: str


def split_claims(text: str) -> list[str]:
    """Split sentences, list entries, semicolons and independent clauses.

    Keep decimal amounts intact; do not split every 'and' in a noun phrase.
    """
    text = re.sub(r"(?m)^\s*(?:[-*]|\d+[.)])\s+", "", text)
    parts = re.split(
        r"(?<!\d)[.!?](?=\s|$)|(?<=\d)[.!?](?=\s|$)|[;\n]+"
        r"|,?\s+(?:and|but)\s+(?=(?:customers?|users?|orders?|items?|"
        r"refunds?|returns?|shipping|delivery|we|you|they|it)\b)",
        text, flags=re.IGNORECASE,
    )
    return [part.strip(" \t,.;!?") for part in parts if part.strip(" \t,.;!?")]


def signature(text: str) -> tuple[str, ...]:
    text = text.lower().replace("'", "'")
    text = re.sub(r"\b(?:can't|cannot)\b", "can not", text)
    text = re.sub(r"\b([a-z]+)n't\b", r"\1 not", text)
    return tuple(ALIASES.get(word, word) for word in TOKEN_RE.findall(text) if word not in STOP)


def tokens(text: str) -> set[str]:
    return set(signature(text))


def numbers(words: set[str]) -> set[str]:
    return {word for word in words if NUMBER_RE.fullmatch(word)}


def qualifiers(text: str) -> set[str]:
    return {q for q in QUALIFIERS if re.search(r"\b" + re.escape(q) + r"\b", text.lower())}


def negated(words: set[str]) -> bool:
    return bool(words & NEGATIONS)


def topics(words: set[str]) -> set[str]:
    return words - numbers(words) - NEGATIONS - set(QUALIFIERS)


def check_claim(claim: str, passages: list[str]) -> Verdict:
    claim_tokens = tokens(claim)
    claim_topics = topics(claim_tokens)
    candidates = []

    for passage in passages:
        p_tokens = tokens(passage)
        p_topics = topics(p_tokens)
        shared = claim_topics & p_topics
        overlap = len(shared) / max(len(claim_topics), 1)
        score = overlap, len(shared)
        if not shared:
            continue
        # Require matching qualifiers and numbers, and retain negation.
        # Exact lexical inclusion is necessary, not proof of entailment.
        same_condition = qualifiers(claim) == qualifiers(passage)
        same_polarity = negated(claim_tokens) == negated(p_tokens)
        same_numbers = numbers(claim_tokens) == numbers(p_tokens)
        if claim_tokens and signature(claim) == signature(passage) and same_condition and same_polarity:
            candidates.append((score, "supported", passage,
                               "Matching normalized terms, numbers and qualifiers."))
        elif (len(shared) >= 2 and claim_topics == p_topics
              and same_condition and not same_polarity and same_numbers
              and tuple(w for w in signature(claim) if w not in NEGATIONS)
              == tuple(w for w in signature(passage) if w not in NEGATIONS)):
            candidates.append((score, "contradicted", passage,
                               "Matching topic but opposite negation."))
        elif (len(shared) >= 2 and claim_topics == p_topics and same_condition
              and same_polarity and numbers(claim_tokens) and numbers(p_tokens)
              and not same_numbers
              and tuple("#" if NUMBER_RE.fullmatch(w) else w for w in signature(claim))
              == tuple("#" if NUMBER_RE.fullmatch(w) else w for w in signature(passage))
              and not qualifiers(claim)):
            # Different numbers on an otherwise matching policy statement.
            candidates.append((score, "contradicted", passage,
                               "Matching policy statement but conflicting numeric value."))
        else:
            candidates.append((score, "unsupported", passage,
                               "Related policy text, but not enough evidence for the exact claim."))

    positives = [c for c in candidates if c[1] == "supported"]
    negatives = [c for c in candidates if c[1] == "contradicted"]
    if positives and negatives:
        return Verdict(claim, "unsupported", positives[0][2],
                       "Reference contains conflicting matching statements; review manually.")
    if positives or negatives:
        _, label, evidence, reason = max(positives or negatives, key=lambda c: c[0])
        return Verdict(claim, label, evidence, reason)
    if candidates:
        score, _, evidence, reason = max(candidates, key=lambda c: c[0])
        if score[0] >= 0.5 and score[1] >= 1:
            return Verdict(claim, "unsupported", evidence, reason)
    return Verdict(claim, "unsupported", None, "No sufficiently related reference passage.")


def check(reference: str, answer: str) -> dict:
    """Return a JSON-serializable report. Unsupported means not established."""
    if not reference.strip() or not answer.strip():
        raise ValueError("Reference and answer must both be non-empty.")
    passages = split_claims(reference)
    claims = split_claims(answer)
    if not passages or not claims:
        raise ValueError("Reference and answer must contain text claims.")
    results = [check_claim(claim, passages) for claim in claims]
    supported = sum(result.verdict == "supported" for result in results)
    overall = ("supported" if supported == len(results) else
               "mixed" if supported else "not_supported")
    return {"overall": overall, "claims": [asdict(result) for result in results]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, help="UTF-8 reference document")
    parser.add_argument("--answer", type=Path, help="UTF-8 AI answer")
    parser.add_argument("--demo", action="store_true", help="Run all bundled sample cases")
    args = parser.parse_args()
    try:
        if args.demo:
            cases = json.loads(Path(__file__).with_name("examples.json").read_text(encoding="utf-8"))
            report = [{"name": c["name"], **check(c["reference"], c["answer"])} for c in cases]
        elif args.reference and args.answer:
            report = check(args.reference.read_text(encoding="utf-8"),
                           args.answer.read_text(encoding="utf-8"))
        else:
            parser.error("Provide --demo or both --reference and --answer.")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
