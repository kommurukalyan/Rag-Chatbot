from ddgs import DDGS


def web_search(query: str, max_results: int = 4) -> list[dict]:
    try:
        results = DDGS().text(query, max_results=max_results) or []
    except Exception:
        return []
    return [
        {"text": r.get("body", ""), "source": r.get("title", "web"), "url": r.get("href", "")}
        for r in results
    ]