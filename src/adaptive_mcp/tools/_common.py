"""Shared helpers used by every generated Adaptive tool.

The generated domain tools are thin wrappers: each builds its path and a dict of
query parameters, then hands them here to actually run. Centralizing that keeps
the generated code small and puts the argument-normalization rules in one place:

- ``drop_none``  — don't send query params the caller left unset.
- ``coerce_json`` — repair complex arguments (lists/objects) that an MCP client
  serialized as a JSON *string* instead of a real list/dict.

``execute_request`` ties them together and dispatches via the shared client.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote

from ..client import get_client


def drop_none(params: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of ``params`` with all ``None`` values removed.

    Unset optional query arguments arrive as ``None``; sending them would clutter
    the query string (and could be rejected), so we omit them entirely.
    """
    return {k: v for k, v in params.items() if v is not None}


def coerce_json(value: Any) -> Any:
    """Parse a JSON string that encodes a list or object back into Python.

    MCP clients sometimes serialize complex tool arguments (a list of audit-log
    ``actions``, or the ``adaptive_request`` ``params`` object) as a JSON *string*
    rather than a real list/dict. The transport then rejects them ("Input should
    be a valid list/dictionary"). This recovers them. Plain scalar strings (ids,
    cursors, dates) don't start with ``{``/``[``, so they pass through untouched;
    anything that fails to parse is left as-is.
    """
    if isinstance(value, str):
        stripped = value.lstrip()
        if stripped[:1] in ("{", "["):
            try:
                parsed = json.loads(stripped)
            except (ValueError, TypeError):
                return value
            if isinstance(parsed, (dict, list)):
                return parsed
    return value


def query_value(value: Any) -> Any:
    """Prepare one query value: a stringified list becomes a list, an object stays JSON text.

    httpx would send a dict as its Python repr, which is not JSON.
    """
    parsed = coerce_json(value)
    if isinstance(parsed, dict):
        return value if isinstance(value, str) else json.dumps(value)
    if isinstance(parsed, list):
        return [json.dumps(v) if isinstance(v, (dict, list)) else v for v in parsed]
    return parsed


def path_segment(value: Any) -> str:
    """Percent-encode a path argument so it stays a single URL segment."""
    if not str(value).strip():
        # An empty segment would call the list endpoint instead.
        raise ValueError("An ID argument must not be empty.")
    # shortcut: the one fixed segment that sits where an ID goes (.../campaigns/enrollments);
    # add any new one when the tools are regenerated.
    if str(value) == "enrollments":
        raise ValueError('"enrollments" is not an ID. It names a separate list endpoint.')
    return quote(str(value), safe="")


async def execute_request(
    path: str,
    params: dict[str, Any] | str | None = None,
) -> Any:
    """Run a GET through the shared client, normalizing query params.

    Args:
        path: The request path (path parameters already interpolated).
        params: Optional query parameters; may arrive as a real dict, or as a
            JSON string the MCP client stringified (which is coerced back). Unset
            (``None``) values inside it are dropped, a value that arrived as a
            JSON-encoded list is coerced back to a list, and an object value is
            sent as JSON text.

    Returns:
        The JSON payload returned by the client.

    Raises:
        ValueError: ``params`` is neither unset nor a JSON object.
    """
    client = await get_client()
    # The whole params object may have been stringified by the client.
    if isinstance(params, str):
        # A blank string or "null" asks for no filters.
        params = None if params.strip() in ("", "null") else coerce_json(params)
    if params is not None and not isinstance(params, dict):
        # Dropping it would run the call unfiltered and look like a success.
        raise ValueError('params must be a JSON object, e.g. {"page_size": 50}')
    raw = params or {}
    # Drop unset args first, then prepare the survivors for the query string.
    cleaned = {k: query_value(v) for k, v in drop_none(raw).items()}
    return await client.request(path, params=cleaned)
