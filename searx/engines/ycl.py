# SPDX-License-Identifier: MIT
"""Yandex Cloud Search API engine for SearXNG.

Search the public web through the official Yandex Cloud Search API
(``https://searchapi.api.cloud.yandex.net/v2/web/search``). The API
authenticates with an ``Api-Key`` header that Yandex Cloud issues as
``AQVN...``.

Configuration
=============

Place this in ``/etc/searxng/settings.yml`` under ``engines:``:

.. code:: yaml

   - name: ycl
     engine: ycl
     shortcut: ycl
     categories: general
     timeout: 5.0
     inactive: false
     api_key: ""                 # leave empty when using YANDEX_CLOUD_KEY
     folder_id: "b1gd..."
     search_type: SEARCH_TYPE_RU
     family_mode: FAMILY_MODE_NONE
     sort_mode: SORT_MODE_BY_RELEVANCE
     sort_order: SORT_ORDER_DESC
     groups_on_page: 10
     group_mode: GROUP_MODE_FLAT
     docs_in_group: 1
     max_passages: 3
     l10n: LOCALIZATION_RU

The ``api_key`` value can also be provided through the ``YANDEX_CLOUD_KEY``
environment variable (for example via SearXNG's ``/etc/searxng/searxng.env``
loaded by systemd's ``EnvironmentFile=``). When ``api_key`` is empty,
``init()`` falls back to ``os.environ.get("YANDEX_CLOUD_KEY")``.

Response shape
==============

Yandex wraps the actual search results in a base64-encoded XML payload under
``rawData``. ``response()`` decodes it and maps ``<doc>`` entries to SearXNG
results, joining all ``<passage>`` snippets as the content snippet.
"""

import base64
import logging
import os
import typing as t

from lxml import html

from searx.exceptions import SearxEngineAPIException, SearxEngineResponseException
from searx.result_types import EngineResults
from searx.utils import eval_xpath_list, extract_text

if t.TYPE_CHECKING:
    from searx.extended_types import SXNG_Response
    from searx.search.processors import OnlineParams


logger = logging.getLogger("searx.engines.ycl")

about = {
    "website": "https://cloud.yandex.com/services/search-api",
    "wikidata_id": "Q5281",
    "official_api_documentation": "https://cloud.yandex.com/docs/search-api",
    "use_official_api": True,
    "require_api_key": True,
    "results": "XML",
}

api_key: str = ""
"""Yandex Cloud Search API key (looks like ``AQVN...``)."""

folder_id: str = ""
"""Yandex Cloud folder that owns the search API key."""

base_url = "https://searchapi.api.cloud.yandex.net/v2/web/search"

search_type: str = "SEARCH_TYPE_RU"
family_mode: str = "FAMILY_MODE_NONE"
fix_typo_mode: str = "FIX_TYPO_MODE_OFF"

sort_mode: str = "SORT_MODE_BY_RELEVANCE"
sort_order: str = "SORT_ORDER_DESC"

groups_on_page: int = 10
group_mode: str = "GROUP_MODE_FLAT"
docs_in_group: int = 1

max_passages: int = 3
l10n: str = "LOCALIZATION_RU"

categories = ["general", "web"]
paging = True
time_range_support = False


def init(_: "OnlineParams") -> None:
    """Validate configuration and resolve the API key.

    The key may come from ``settings.yml`` (``api_key``) or from the
    ``YANDEX_CLOUD_KEY`` environment variable. Falling back to ``os.environ``
    keeps the secret out of YAML and lets systemd's ``EnvironmentFile=`` do
    the wiring.
    """
    if not api_key:
        env_key = os.environ.get("YANDEX_CLOUD_KEY", "").strip()
        if env_key:
            globals()["api_key"] = env_key
        else:
            raise SearxEngineAPIException("No API key provided")
    if not folder_id:
        raise SearxEngineAPIException("No folder_id provided")


def request(query: str, params: "OnlineParams") -> None:
    """Build the POST request body for the Yandex Cloud Search API."""
    body: dict[str, t.Any] = {
        "query": {
            "searchType": search_type,
            "queryText": query,
            "familyMode": family_mode,
            "page": str(max(params.get("pageno", 1) - 1, 0)),
            "fixTypoMode": fix_typo_mode,
        },
        "sortSpec": {
            "sortMode": sort_mode,
            "sortOrder": sort_order,
        },
        "groupSpec": {
            "groupsOnPage": str(groups_on_page),
            "groupMode": group_mode,
            "docsInGroup": str(docs_in_group),
        },
        "maxPassages": str(max_passages),
        "l10n": l10n,
        "folderId": folder_id,
        "responseFormat": "FORMAT_XML",
    }

    params["url"] = base_url
    params["method"] = "POST"
    params["headers"]["Content-Type"] = "application/json"
    params["headers"]["Authorization"] = f"Api-Key {api_key}"
    params["json"] = body


def _decode_raw_data(raw_data: str) -> "html.HtmlElement":
    try:
        xml_bytes = base64.b64decode(raw_data, validate=True)
    except (ValueError, TypeError) as exc:
        raise SearxEngineResponseException("Yandex rawData is not valid base64") from exc
    try:
        return html.fromstring(xml_bytes)
    except html.etree.ParserError as exc:  # type: ignore[attr-defined]
        raise SearxEngineResponseException("Yandex rawData is not valid XML") from exc


def response(resp: "SXNG_Response") -> EngineResults:
    """Map the Yandex Cloud Search XML response into SearXNG results."""
    try:
        payload = resp.json()
    except Exception as exc:  # pragma: no cover - defensive
        raise SearxEngineResponseException("Yandex response is not JSON") from exc

    if not isinstance(payload, dict):
        raise SearxEngineResponseException("Unexpected Yandex response shape")

    if "rawData" not in payload:
        # Yandex surfaces errors as ``{"error": {...}}`` or ``{"message": ...}``.
        err = payload.get("message") or payload.get("error") or payload
        raise SearxEngineAPIException(f"Yandex error: {err!r}")

    dom = _decode_raw_data(payload["rawData"])

    res = EngineResults()
    for doc in eval_xpath_list(dom, "//doc"):
        url = (extract_text(doc.xpath(".//url/text()")) or "").strip()
        if not url:
            continue
        title = (extract_text(doc.xpath(".//title/text()")) or url).strip()
        passages = [p.strip() for p in doc.xpath(".//passages/passage/text()") if p and p.strip()]
        content = " ".join(passages[:max_passages]) if passages else ""
        res.add(
            res.types.MainResult(
                url=url,
                title=title,
                content=content,
            )
        )
    return res