"""Bounded read-only metadata clients. Never follow server-supplied URLs."""
from dataclasses import dataclass, replace
from http.client import HTTPException
import json
import os
import re
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urlencode, urlsplit
from urllib.request import Request

VERSION = "1.2.0rc1"
CROSSREF = "https://api.crossref.org/works"
ZOTERO = "http://localhost:23119/api/users/0/collections"


def fetch_json(send, endpoint, label, params=None, headers=None):
    url = endpoint + ("?" + urlencode(params) if params else "")
    request = Request(url, method="GET", headers={
        "Accept": "application/json", "User-Agent": f"Research-Harness/{VERSION}",
        **(headers or {}),
    })
    try:
        with send(request) as response:
            if response.getcode() != 200:
                raise ValueError("unexpected HTTP success status")
            body = response.read(4_000_001)
        if len(body) > 4_000_000:
            raise ValueError("oversize response")
        return json.loads(body)
    except HTTPError as exc:
        exc.close()
        detail = {401: "authentication required", 403: "access denied",
                  429: "rate limited"}.get(exc.code)
        if 500 <= exc.code < 600:
            detail = "server error"
        suffix = f" ({detail})" if detail else ""
        raise ConnectionError(f"{label} HTTP {exc.code}{suffix}") from None
    except (OSError, HTTPException):
        raise ConnectionError(f"{label} connection unavailable") from None
    except (ValueError, RecursionError, AttributeError, TypeError):
        raise ConnectionError(f"{label} invalid response") from None


def bounded_query(query, limit):
    if (not isinstance(query, str) or not query.strip() or len(query) > 250
            or not query.isprintable() or type(limit) is not int or not 1 <= limit <= 50):
        raise ValueError("Use 1–250 printable query characters and a limit of 1–50.")


def normalize_doi(value):
    value = value.strip()
    resolver = re.match(r"https?://(?:dx\.)?doi\.org/", value, re.I)
    if resolver:
        return unquote(value[resolver.end():]).lower()
    return re.sub(r"^doi:\s*", "", value, flags=re.I).lower()


def doi_syntax(doi):
    return bool(re.fullmatch(r"10\.[0-9]{4,}/[!-~]+", doi))


def item_text(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("invalid text")
    return " ".join(
        "".join(char if char.isprintable() else " " for char in value).split()
    )


def public_url(value):
    if not isinstance(value, str) or not value or not value.isprintable() or any(c.isspace() for c in value) or "\\" in value:
        return ""
    try:
        url = urlsplit(value)
        url.port
        if url.scheme in {"http", "https"} and url.hostname and url.username is None:
            return value
    except ValueError:
        pass
    return ""


def candidate(title, doi=None, url=None, identifier=None):
    title = item_text(title)
    if not title.strip():
        raise ValueError("missing title")
    doi = normalize_doi(item_text(doi))
    return {"title": title, "doi": doi if doi_syntax(doi) else "",
            "url": public_url(url), "provider_id": item_text(identifier)}


def crossref_message(payload):
    if payload["status"] != "ok" or not isinstance(payload["message"], dict):
        raise ValueError("invalid envelope")
    return payload["message"]


def crossref_item(item):
    titles = item.get("title")
    if not isinstance(titles, list) or not titles:
        raise ValueError("invalid title list")
    row = candidate(titles[0], item.get("DOI"), item.get("URL"), item.get("DOI"))
    row["authors"] = [
        item_text(a.get("name")) or " ".join(filter(None, (
            item_text(a.get("given")), item_text(a.get("family")))))
        for a in optional_list(item.get("author"))
    ]
    issued = (item.get("issued") or {}).get("date-parts")
    row["issued"] = [parts for parts in optional_list(issued)
                     if isinstance(parts, list) and all(type(n) is int for n in parts)]
    return row


def optional_list(value):
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("invalid list")
    return value


def crossref_rows(payload):
    data = crossref_message(payload)
    return data["total-results"], data["items"]


def openalex_item(item):
    if not item_text(item["display_name"]):
        return None
    row = candidate(item["display_name"], item.get("doi"),
                    item.get("doi") or item.get("id"), item.get("id"))
    row["authors"] = [item_text(a["author"].get("display_name"))
                      for a in optional_list(item.get("authorships"))]
    row["year"] = year(item.get("publication_year"))
    return row


def scholar_rows(payload):
    total = payload["total"]
    if "error" in payload or "message" in payload:
        raise ValueError("provider error")
    return total, payload.get("data", [] if total == 0 else None)


def scholar_item(item):
    row = candidate(item["title"], (item.get("externalIds") or {}).get("DOI"),
                    item.get("url"), item.get("paperId"))
    row["authors"] = [item_text(a.get("name")) for a in optional_list(item.get("authors"))]
    row["year"] = year(item.get("year"))
    return row


def year(value):
    return value if type(value) is int and 1 <= value <= 9999 else None


def contains_key(value, key):
    if isinstance(value, str):
        return key.casefold() in value.casefold()
    if isinstance(value, dict):
        return any(contains_key(item, key) for item in value.values())
    if isinstance(value, list):
        return any(contains_key(item, key) for item in value)
    return False


@dataclass(frozen=True)
class Provider:
    label: str
    endpoint: str
    params: object
    rows: object
    item: object
    env_key: str | None = None
    key_header: str = ""
    key_prefix: str = ""

    def search(self, send, query, limit, use_env_key):
        bounded_query(query, limit)
        headers = {}
        key = None
        if use_env_key:
            if self.env_key is None:
                raise ValueError("This provider does not accept an environment key.")
            key = os.environ.get(self.env_key)
            if not key or not key.isascii() or not key.isprintable() or any(c.isspace() for c in key):
                raise ValueError("Requested provider environment key is missing or invalid.")
            if contains_key(query, key):
                raise ValueError("Public query must not contain the provider key.")
            headers[self.key_header] = self.key_prefix + key
        payload = fetch_json(send, self.endpoint, self.label, self.params(query, limit), headers)
        try:
            total, entries = self.rows(payload)
            if (not isinstance(entries, list) or type(total) is not int
                    or not 0 <= len(entries) <= min(limit, total)
                    or (not entries and total != 0)):
                raise ValueError("invalid count")
            rows = [row for item in entries if (row := self.item(item)) is not None]
            if key and contains_key(rows, key):
                raise ValueError("provider echoed credential")
            return total, rows
        except (ValueError, AttributeError, KeyError, IndexError, TypeError):
            raise ConnectionError(f"{self.label} invalid candidate response") from None


PROVIDERS = {
    "crossref": Provider(
        "Crossref", CROSSREF,
        lambda q, n: {"query.bibliographic": q, "rows": n},
        crossref_rows, crossref_item,
    ),
    "openalex": Provider(
        "OpenAlex", "https://api.openalex.org/works",
        lambda q, n: {"search": q, "per-page": n, "select": "id,doi,display_name,authorships,publication_year"},
        lambda p: (p["meta"]["count"], p["results"]), openalex_item,
        "OPENALEX_API_KEY", "Authorization", "Bearer ",
    ),
    "semantic-scholar": Provider(
        "Semantic Scholar", "https://api.semanticscholar.org/graph/v1/paper/search",
        lambda q, n: {"query": q, "limit": n, "fields": "paperId,title,externalIds,url,authors,year"},
        scholar_rows, scholar_item, "SEMANTIC_SCHOLAR_API_KEY", "x-api-key",
    ),
}


CITATIONS = {
    "forward": ("citations", "citingPaper"),
    "backward": ("references", "citedPaper"),
}


def citation_seed(seed, limit):
    bounded_query(seed, limit)
    if re.fullmatch(r"[a-fA-F0-9]{40}", seed):
        return seed.lower()
    doi = re.sub(r"^DOI:", "", seed, flags=re.I)
    if (re.fullmatch(r"10\.[0-9]{4,9}/[A-Za-z0-9._;()/+:-]+", doi)
            and all(part not in {"", ".", ".."} for part in doi.split("/"))):
        return "DOI:" + doi.lower()
    raise ValueError("Use a bare DOI or a 40-character Semantic Scholar paper ID.")


def citation_provider(seed, direction):
    route, field = CITATIONS[direction]
    scholar = PROVIDERS["semantic-scholar"]
    base = scholar.endpoint.removesuffix("/search")

    def rows(payload):
        if ("error" in payload or "message" in payload
                or type(payload.get("offset")) is not int or payload["offset"] != 0):
            raise ValueError("invalid first page")
        data = payload["data"]
        next_offset = payload.get("next")
        if next_offset is not None and (
            type(next_offset) is not int or not data or next_offset != len(data)
        ):
            raise ValueError("invalid next page")
        return len(data), data

    def item(entry):
        paper = entry[field]
        if paper is None:
            return None
        if isinstance(paper, dict) and "paperId" in paper and paper["paperId"] is None:
            return None  # No resolved graph record for this citation edge.
        row = scholar_item(paper)
        if not re.fullmatch(r"[a-fA-F0-9]{40}", row["provider_id"]):
            raise ValueError("invalid paper ID")
        return row

    return replace(scholar, endpoint=f"{base}/{quote(seed, safe='')}/{route}",
                   params=lambda _, n: {"limit": n, "offset": 0,
                                        "fields": "title,externalIds,url,authors,year"},
                   rows=rows, item=item)


def zotero_endpoint(collection):
    if not re.fullmatch(r"[A-Z0-9]{8}", collection):
        raise ValueError("Use an eight-character uppercase Zotero collection key.")
    return f"{ZOTERO}/{collection}/items/top"


def zotero_rows(send, endpoint, query, limit, start=0):
    bounded_query(query, limit)
    if type(start) is not int or not 0 <= start <= 10000:
        raise ValueError("Zotero start must be between 0 and 10000.")
    if not re.fullmatch(re.escape(ZOTERO) + r"/[A-Z0-9]{8}/items/top", endpoint):
        raise ValueError("Invalid Zotero Local API endpoint.")
    # Only top-level bibliographic items are retained. Never follow file or other links.
    payload = fetch_json(send, endpoint, "Zotero", {
        "q": query, "qmode": "titleCreatorYear", "limit": limit, "start": start, "format": "json",
    }, {"Zotero-API-Version": "3"})
    try:
        if not isinstance(payload, list) or len(payload) > limit:
            raise ValueError("invalid item list")
        rows = []
        for entry in payload:
            item = entry["data"]
            kind = item["itemType"]
            key = entry["key"]
            if not isinstance(kind, str) or not kind or not re.fullmatch(r"[A-Z0-9]{8}", key):
                raise ValueError("invalid item type or key")
            if kind in {"attachment", "note", "annotation"}:
                continue
            title = next((text for field in ("title", "caseName", "nameOfAct", "subject")
                          if (text := item_text(item.get(field)))), "")
            if title:
                rows.append(candidate(title, item.get("DOI"), identifier=key))
        return len(payload), rows
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ConnectionError("Zotero invalid collection item response") from None
