"""GenRank.com API v2 HTTPS client used by collect.py, data_service.py and discovery.py.

GET /api/v2/runs and /api/v2/questions/{slug}/results are the inputs to the site.
Production and the read-only check share this sender. No redirects or browser keys.
"""
from http.client import HTTPSConnection, HTTPException
import json
import re
from urllib.parse import urlencode, urlsplit

GENRANK_API_BASE = "https://www.genrank.com/api/v2/"
_MAX_BYTES = 8 * 1024 * 1024


class DataError(Exception):
    """Messages are safe for the UI. Never include response bodies or credentials."""

    def __init__(self, message, *, retry_after=None, status=None):
        super().__init__(message)
        self.retry_after = retry_after
        self.status = status  # HTTP status, when the server answered


def _unique_fields(pairs):
    # json.loads normally keeps the last occurrence, even for IDs and statuses.
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def _get(key, path, **params):
    # Parse only the fixed origin. A question slug cannot change the host carrying the key.
    api = urlsplit(GENRANK_API_BASE)
    url = api.path + path + "?" + urlencode({"language": "ko", **params})
    conn = HTTPSConnection(api.hostname, timeout=10)
    try:
        conn.request("GET", url, headers={
            "Authorization": "Bearer " + key, "Accept": "application/json",
        })
        res = conn.getresponse()
        if res.status in (429, 503):
            header = res.getheader("Retry-After", "") or ""
            delay = int(header) if re.fullmatch(r"[0-9]{1,8}", header) else None
            reason = ("GenRank.com API 요청 한도에 도달했습니다."
                      if res.status == 429 else "GenRank.com이 잠시 응답하지 않습니다.")
            when = f"{delay}초 후" if delay else "잠시 후"
            raise DataError(f"{reason} {when} 다시 시도해 주세요.", retry_after=delay, status=res.status)
        if res.status == 401:
            raise DataError("GenRank.com API 인증 실패(HTTP 401). " + _auth_reason(res), status=401)
        if res.status == 403:
            raise DataError("GenRank.com API 접근 거부(HTTP 403). 요청한 API의 조회 권한을 확인해 주세요.",
                            status=res.status)
        if res.status != 200:
            raise DataError("GenRank.com에서 해당 주의 자료를 가져오지 못했습니다.", status=res.status)
        if res.getheader("X-GenRank-Stale") is not None:
            raise DataError("GenRank.com에 이전 응답만 있어 갱신을 보류했습니다.")
        size = res.getheader("Content-Length")
        if size is not None:
            if not re.fullmatch(r"[0-9]{1,12}", size.strip()) or int(size) > _MAX_BYTES:
                raise DataError("GenRank.com 응답 크기가 예상 범위를 넘었습니다.")
        body = res.read(_MAX_BYTES + 1)
        if len(body) > _MAX_BYTES:
            raise DataError("GenRank.com 응답 크기가 예상 범위를 넘었습니다.")
        # A bounded HTTPResponse.read can return a short body without raising.
        if size is not None and len(body) != int(size):
            raise DataError("GenRank.com 응답을 끝까지 받지 못했습니다. 잠시 후 다시 시도해 주세요.")
        return json.loads(body, object_pairs_hook=_unique_fields)
    finally:
        conn.close()


def _auth_reason(response):
    """Translate only recognized GenRank diagnostics. Never display an error payload."""
    default = "설정한 API 키가 유효한지 확인해 주세요."
    try:
        content_type = response.getheader("Content-Type")
        if not isinstance(content_type, str) or content_type.split(";")[0].strip().lower() != "application/json":
            return default
        raw = response.read(4097)
        if len(raw) > 4096:
            return default
        data = json.loads(raw, object_pairs_hook=_unique_fields)
        if not isinstance(data, dict) or data.get("code") != "UNAUTHORIZED" or not isinstance(data.get("error"), str):
            return default
        message = data["error"].lower()
        if re.search(r"stopped|replaced|revoked|deactivated|disabled|폐기|교체|중지|비활성", message):
            return "중지되었거나 교체된 키입니다. 현재 활성 키를 설정해 주세요."
        if re.search(r"expired|만료", message):
            return "만료된 키입니다. 현재 활성 키를 설정해 주세요."
        if re.search(r"unknown|not recognized|not found|unrecognized|알 수 없|찾을 수 없", message):
            return "등록되지 않은 키입니다. 발급받은 키를 확인해 주세요."
        if re.search(r"missing|no (?:api )?key|without a key|required|누락|비어 있", message):
            return "인증 헤더에 키가 없습니다. 서버의 인증 설정을 확인해 주세요."
    except (ValueError, TypeError, RecursionError, HTTPException, OSError):
        pass
    return default
