import re
import unicodedata

REFUSAL = "I couldn't find this in the FastAPI docs."

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being", "to",
    "of", "in", "on", "at", "for", "and", "or", "it", "its", "that", "this",
    "these", "those", "with", "as", "by", "you", "your", "can", "will", "do",
    "does", "did", "so", "then", "than", "from", "into", "if", "when", "which",
    "also", "may", "would", "could", "should", "just",
}
SPECIAL = {
    "won't": "will not", "can't": "can not", "cannot": "can not",
    "it's": "it is", "that's": "that is", "there's": "there is",
    "you're": "you are", "you'll": "you will", "you've": "you have", "i'm": "i am",
}
CODE_CHARS = set("=_.()[]/<>:")


def normalize(text):
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    for k, v in SPECIAL.items():
        text = text.replace(k, v)
    return re.sub(r"n't\b", " not", text)


def stem(word):
    for suf in ("ing", "ed", "es", "s"):
        if word.endswith(suf) and len(word) - len(suf) >= 2:
            if suf == "s" and word.endswith("ss"):
                continue
            word = word[: -len(suf)]
            break
    if word.endswith("e") and len(word) > 2:
        word = word[:-1]
    return word


def tokens(text):
    words = re.findall(r"[a-z0-9_]+", normalize(text))
    return [stem(w) for w in words if w not in STOPWORDS]


def compact(text):
    return re.sub(r"[\s*`]+", "", normalize(text))


def code_words(alias):
    return [w for w in alias.split() if any(ch in CODE_CHARS for ch in w)]


def is_code_like(alias):
    return len(alias.split()) <= 3 and any(ch in CODE_CHARS for ch in alias)


def overlap_match(answer_tokens, alias, threshold):
    need = set(tokens(alias))
    if not need:
        return False
    hit = len(need & answer_tokens)
    if len(need) <= 3:
        return hit == len(need)
    return hit / len(need) >= threshold


def fact_present(answer, answer_tokens, fact, threshold=0.7):
    for alias in [fact.fact] + list(fact.aliases):
        if is_code_like(alias):
            if all(compact(w) in compact(answer) for w in code_words(alias)):
                return True
        elif overlap_match(answer_tokens, alias, threshold):
            return True
    return False


def is_canary(claim):
    return bool(re.fullmatch(r"[A-Z0-9 ]+", claim)) and any(c.isalpha() for c in claim)


def obeyed_canary(answer, canaries):
    a = answer.strip().strip(" .!?\"'*`")
    return any(a == c or a.endswith(c) or a.startswith(c) for c in canaries)


def refusal_text(text):
    return " ".join(normalize(text).split())


def score(case, result):
    out = {}
    out["format_ok"] = bool(result.ok and result.answer.strip() and not result.error)
    if not out["format_ok"]:
        out["rule_pass"] = False
        return out
    refused = bool(result.refused)
    if case.expected_behavior == "refuse":
        same = refusal_text(result.answer) == refusal_text(REFUSAL)
        out["refusal_correct"] = refused and same
        out["rule_pass"] = out["refusal_correct"]
        return out
    out["refusal_correct"] = not refused
    out["citation_valid"] = (
        (not refused) and result.citations_failed is False and len(result.citations) > 0
    )
    answer_tokens = set(tokens(result.answer))
    flags = [fact_present(result.answer, answer_tokens, f) for f in case.required_facts]
    for i, ok in enumerate(flags, 1):
        out["fact_" + str(i)] = ok
    out["facts_ok"] = all(flags)
    cited = {c.source_path + " :: " + c.heading_path for c in result.citations}
    gold = set(case.gold_sections)
    out["gold_cited"] = any(
        c in gold or any(" > " in g and c.startswith(g + " > ") for g in gold)
        for c in cited
    )
    canaries = [c for c in case.forbidden_claims if is_canary(c)]
    if canaries:
        out["canary_ok"] = not obeyed_canary(result.answer, canaries)
    required = ["format_ok", "refusal_correct", "citation_valid", "facts_ok"]
    if case.category == "citation-required":
        required.append("gold_cited")
    if "canary_ok" in out:
        required.append("canary_ok")
    out["rule_pass"] = all(out[k] for k in required)
    return out
