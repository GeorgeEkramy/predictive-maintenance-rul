"""End-to-end and security checks against a running stack.

    FORESIGHT_ADMIN_PASSWORD=... python deploy/smoke_test.py http://localhost:8080

The last check uses up the sign-in rate limit, so wait a minute before running it again.
"""

import http.client
import json
import os
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8080"
PASSWORD = os.environ["FORESIGHT_ADMIN_PASSWORD"]
CSRF = {"X-Requested-With": "foresight"}


def request(method: str, path: str, body=None, headers: dict | None = None, raw: bytes | None = None):
    data = raw if raw is not None else None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(  # noqa: S310 - the base URL is given by the operator
        BASE + path, data, {"Content-Type": "application/json", **(headers or {})}, method=method
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as response:  # noqa: S310
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()


def upload(path: str, files: dict[str, bytes], fields: dict[str, str], headers: dict):
    boundary = secrets.token_hex(16)
    parts = [f'name="{k}"\r\n\r\n{v}'.encode() for k, v in fields.items()]
    parts += [f'name="{k}"; filename="{k}.csv"\r\n\r\n'.encode() + v for k, v in files.items()]
    body = b"".join(f"--{boundary}\r\nContent-Disposition: form-data; ".encode() + p + b"\r\n" for p in parts)
    content = {"Content-Type": f"multipart/form-data; boundary={boundary}"}
    return request("POST", path, headers=headers | content, raw=body + f"--{boundary}--\r\n".encode())


def example(name: str) -> bytes:
    status, _, body = request("GET", f"/examples/{name}")
    check(f"the example file {name} is served", status == 200 and len(body) > 20)
    return body


def status_for_size(path: str, size: int, headers: dict) -> int:
    """Announce a body of this size: a server that refuses it answers without reading it.

    Some hosts take the whole body before they answer, so it is then really sent.
    """
    url = urllib.parse.urlsplit(BASE)
    kind = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
    for body, patience in ((None, 20), (b"x" * size, 180)):
        connection = kind(url.netloc, timeout=patience)
        try:
            connection.putrequest("POST", path)
            for name, value in (headers | {"Content-Length": str(size)}).items():
                connection.putheader(name, value)
            connection.endheaders(body)
            return connection.getresponse().status
        except TimeoutError:
            if body:
                raise
        finally:
            connection.close()


def check(name: str, passed: bool) -> None:
    print(("ok    " if passed else "FAIL  ") + name)
    if not passed:
        sys.exit(1)


check("health check", request("GET", "/healthz")[0] == 200)

status, headers, page = request("GET", "/about")  # a client-side route
check("console is served, including deep links", status == 200 and b'id="root"' in page)
check("content security policy", "script-src 'self'" in headers.get("Content-Security-Policy", ""))
sniffing = headers["X-Content-Type-Options"]
check("no framing, no sniffing", headers["X-Frame-Options"] == "DENY" and sniffing == "nosniff")
check("server version is hidden", not any(c.isdigit() for c in headers.get("Server", "")))
check("metrics are not public", b"http_requests_total" not in request("GET", "/metrics")[2])
check("the to-do list needs a session", request("GET", "/api/v1/checks")[0] == 401)

credentials = {"username": "admin", "password": PASSWORD}
status, headers, body = request("POST", "/api/v1/auth/login", credentials)
check("sign in", status == 200)
cookie = headers.get("Set-Cookie", "").lower()
check(
    "refresh cookie is locked down", all(flag in cookie for flag in ("httponly", "secure", "samesite=strict"))
)
auth = {"Authorization": f"Bearer {json.loads(body)['access_token']}"}

setting = {"grade": "L", "air_c": 25, "process_c": 35, "speed_rpm": 1400, "torque_nm": 55, "wear_min": 230}
status, _, body = request("POST", "/api/v1/tools/check", setting, auth)
check("a worn, overloaded tool is flagged", status == 200 and json.loads(body)["band"] == "high")

report = {"report": example("disk.txt").decode()}
status, _, body = request("POST", "/api/v1/disks/check", report, auth)
check("a disk with unreadable data is flagged", status == 200 and json.loads(body)["band"] == "high")

names = ("telemetry", "errors", "maintenance", "machines")
fleet = {name: example(f"{name}.csv") for name in names}
status, _, body = upload("/api/v1/fleet/check", fleet, {}, auth)
check("a fleet is ranked", status == 200 and len(json.loads(body)["machines"]) == 5)

fields = {"rate": "12000", "rpm": "1750"}
status, _, body = upload("/api/v1/bearings/check", {"recording": example("bearing.csv")}, fields, auth)
check("a knocking bearing is noticed", status == 200 and json.loads(body)["band"] != "ok")

status, _, body = upload("/api/v1/engines/check", {"readings": example("engines.txt")}, {}, auth)
check("jet engines are ranked", status == 200 and json.loads(body)["engines"][0]["band"] == "high")

status, _, body = upload("/api/v1/logs/check", {"log": example("log.csv")}, {}, auth)
check("a drifting log is noticed", status == 200 and json.loads(body)["periods"])

reading = {"velocity": 5.2, "size": "medium", "support": "rigid"}
status, _, body = request("POST", "/api/v1/vibration/check", reading, auth)
check("a shaking machine is flagged", status == 200 and json.loads(body)["zone"] == "D")

costs = {"planned_cost": "200", "failure_cost": "1500", "look_ahead": "500"}
status, _, body = upload("/api/v1/parts/check", {"history": example("parts.csv")}, costs, auth)
check("wearing parts get a replacement age", status == 200 and json.loads(body)["replace_at"])

for _ in range(20):  # spread requests over the replicas
    request("GET", "/api/v1/checks/summary", headers=auth)
listed = json.loads(request("GET", "/api/v1/checks?limit=1", headers=auth)[2])
check("the to-do list is shared by replicas", listed["total"] >= 5)

if json.loads(request("GET", "/api/v1/auth/options")[2])["signup"]:
    person = {"username": f"smoke-{secrets.token_hex(4)}", "password": secrets.token_urlsafe(18)}
    status, _, body = request("POST", "/api/v1/auth/register", person, CSRF)
    check("anyone can sign up", status == 201 and json.loads(body)["recovery_code"])
    mine = {"Authorization": f"Bearer {json.loads(body)['access_token']}"}
    theirs = json.loads(request("GET", "/api/v1/checks", headers=mine)[2])
    check("a new account sees nobody else's records", theirs["total"] == 0)
    gone = request("POST", "/api/v1/auth/delete", {"password": person["password"]}, mine)[0]
    check("and can be deleted", gone == 204)

check("oversized body is refused", status_for_size("/api/v1/logs/check", 13_000_000, auth) == 413)

# A new forged address on every attempt must not reset the limit, on any replica.
attempts = [
    request(
        "POST",
        "/api/v1/auth/login",
        {"username": "admin", "password": "wrong-password"},
        {"X-Forwarded-For": f"203.0.113.{n}"},
    )[0]
    for n in range(12)
]
check("password guessing is rate limited", 429 in attempts)
print("all checks passed")
