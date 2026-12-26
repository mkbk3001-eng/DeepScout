import html
import json
import re
import time
from urllib.parse import quote, urlencode
from urllib.request import urlopen


def search(term):
    for attempt, filtered in enumerate((True, True, False)):
        if attempt:
            time.sleep(0.6 * attempt)
        params = {"query.bibliographic": term, "rows": 4, "select": "title,DOI,abstract,published"}
        if filtered:
            params["filter"] = "has-abstract:true"
        url = "https://api.crossref.org/works?" + urlencode(params)
        try:
            with urlopen(url, timeout=16) as response:
                items = json.load(response)["message"]["items"]
        except Exception:
            if filtered:
                continue
            raise
        hits = []
        for item in items:
            doi = item.get("DOI", "").strip().lower()
            if not doi.startswith("10.") or not item.get("title"):
                continue
            title = html.unescape(re.sub("<[^>]*>", "", item["title"][0]))[:300]
            text = html.unescape(re.sub("<[^>]*>", " ", item.get("abstract") or ""))
            year = item.get("published", {}).get("date-parts", [[None]])[0][0]
            hits.append(
                dict(
                    title=title,
                    body=" ".join(text.split())[:1200],
                    url="https://doi.org/" + quote(doi, safe="/"),
                    year=year,
                )
            )
        if hits:
            return hits
    return []
