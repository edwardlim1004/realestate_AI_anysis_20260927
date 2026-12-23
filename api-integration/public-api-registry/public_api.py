"""Bounded read-only access to the approved public-data endpoints."""

import json
import re
import time
import xml.etree.ElementTree as ET
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, unquote
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = "https://apis.data.go.kr"
ONBID = ROOT + "/B010003/OnbidRlstListSrvc2/getRlstCltrList2"
APARTMENT = ROOT + "/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev"
VILLA = ROOT + "/1613000/RTMSDataSvcRHTrade2/getRTMSDataSvcRHTrade2"
ENDPOINTS = {ONBID, APARTMENT, VILLA}
SUCCESS_CODES = {"0", "00", "000", "0000"}
MAX_RESPONSE_BYTES = 6 * 1024 * 1024


class ApiError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def numeric_count(value):
    if isinstance(value, bool) or not re.fullmatch(r"[0-9]{1,9}", str(value)):
        raise ApiError("INVALID_TOTAL_COUNT")
    return int(value)


def provider_error(code):
    code = str(code or "").strip()
    if not re.fullmatch(r"[0-9]{1,4}", code):
        raise ApiError("INVALID_RESULT_CODE")
    if code not in SUCCESS_CODES:
        raise ApiError("PROVIDER_" + code)


def normalize_rows(items, total):
    if isinstance(items, dict) and "item" in items:
        items = items["item"]
    if items in (None, "", {}, []):
        return []
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list) or not all(isinstance(row, dict) and row for row in items):
        raise ApiError("INVALID_ITEMS")
    if len(items) > total:
        raise ApiError("INVALID_PAGE_SIZE")
    return items


def parse_page(payload):
    data = payload.lstrip(b" \r\n\t\xef\xbb\xbf")
    try:
        if data.startswith(b"{"):
            envelope = json.loads(data)
            wrapper = envelope.get("OpenAPI_ServiceResponse")
            if isinstance(wrapper, dict):
                provider_error(wrapper.get("cmmMsgHeader", {}).get("returnReasonCode"))
                raise ApiError("INVALID_RESPONSE")
            response = envelope.get("response", envelope)
            if not isinstance(response, dict) or not {"header", "body"}.issubset(response):
                raise ApiError("INVALID_JSON_ENVELOPE")
            provider_error(response.get("header", {}).get("resultCode"))
            body = response.get("body")
            if not isinstance(body, dict):
                raise ApiError("INVALID_BODY")
            total = numeric_count(body.get("totalCount"))
            return total, normalize_rows(body.get("items"), total)
        if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
            raise ApiError("INVALID_XML")
        root = ET.fromstring(data)
        if root.tag == "OpenAPI_ServiceResponse":
            provider_error(root.findtext("./cmmMsgHeader/returnReasonCode"))
            raise ApiError("INVALID_RESPONSE")
        if root.tag != "response":
            raise ApiError("INVALID_RESPONSE")
        provider_error(root.findtext("./header/resultCode"))
        body = root.find("body")
        if body is None:
            raise ApiError("INVALID_BODY")
        total = numeric_count(body.findtext("totalCount"))
        rows = [{value.tag: value.text for value in row} for row in body.findall("./items/item")]
        return total, normalize_rows(rows, total)
    except (ValueError, AttributeError, TypeError, ET.ParseError) as error:
        raise ApiError("INVALID_RESPONSE") from error


def fetch_page(endpoint, key, params):
    if endpoint not in ENDPOINTS:
        raise ApiError("ENDPOINT_NOT_APPROVED")
    if not key or not key.strip():
        raise ApiError("SECRET_MISSING")
    decoded_key = unquote(key.strip())
    query = urlencode({**params, "serviceKey": decoded_key})
    request = Request(endpoint + "?" + query, headers={"Accept": "application/json, application/xml"})
    opener = build_opener(NoRedirect())
    for attempt in range(2):
        try:
            with opener.open(request, timeout=14) as response:
                data = response.read(MAX_RESPONSE_BYTES + 1)
            if len(data) > MAX_RESPONSE_BYTES:
                raise ApiError("RESPONSE_TOO_LARGE")
            return parse_page(data)
        except HTTPError as error:
            if attempt == 0 and (error.code == 429 or 500 <= error.code < 600):
                time.sleep(1)
                continue
            raise ApiError(f"HTTP_{error.code}") from None
        except (URLError, TimeoutError, OSError):
            if attempt == 0:
                time.sleep(1)
                continue
            raise ApiError("NETWORK_ERROR") from None
