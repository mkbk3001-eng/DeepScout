import re
from urllib.parse import urlsplit


def combine(batches):
    sources = {}
    for group in batches:
        for item in group["items"]:
            url = item["url"]
            if urlsplit(url).scheme not in ("https", "http") or not urlsplit(url).hostname:
                continue
            key = url.lower() if url.startswith("https://doi.org/") else url.rstrip("/")
            if key not in sources:
                sources[key] = dict(
                    **item, id=len(sources) + 1, terms=[], provider=group["provider"]
                )
            ref = sources[key]
            if group["term"] not in ref["terms"]:
                ref["terms"].append(group["term"])
            if len(ref["body"]) < len(item["body"]):
                ref["body"] = item["body"]
    return list(sources.values())


def relevant(term, ref):
    def terms(text):
        words = set(re.findall(r"(?=([一-鿿]{2}))", text.lower()))
        return (words | set(re.findall("[a-z0-9]+", text.lower()))) - {
            "",
            "a",
            "an",
            "the",
            "of",
            "and",
            "for",
            "in",
            "official",
            "documentation",
            "examples",
            "case",
            "study",
        }

    keys = terms(term)
    words = terms(ref["title"] + " " + ref["body"])
    return not keys or len(keys & words) >= max(1, (len(keys) * 3 + 4) // 5)
