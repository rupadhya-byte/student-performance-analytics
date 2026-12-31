"""Deny by default. Only login and its two static assets are public."""
import json
import re
import secrets

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool

from . import faculty

PUBLIC = {("GET", "/login"), ("GET", "/static/login.js"),
          ("GET", "/static/login.css"), ("POST", "/auth/login")}
READ = {"GET", "HEAD"}
POLICY = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
          "img-src 'self' data: blob:; font-src 'self' data:; object-src 'none'; "
          "frame-ancestors 'none'; base-uri 'none'; form-action 'self'; connect-src 'self'")


def error(code, detail):
    return JSONResponse({"detail": detail}, status_code=code)


def local_origin(request):
    # Do not trust a client-supplied Host as the expected origin.
    host, port = request.scope["server"]
    if host not in ("127.0.0.1", "::1") or not request.client or request.client.host not in ("127.0.0.1", "::1"):
        return None
    scheme = request.scope["scheme"]
    if scheme not in ("http", "https"):
        return None
    suffix = "" if port == (443 if scheme == "https" else 80) else f":{port}"
    header = request.headers.get("host", "").lower()
    if header not in {name + suffix for name in ("localhost", "127.0.0.1", "[::1]")}:
        return None
    return scheme + "://" + header


async def access(request, call_next, path):
    origin = local_origin(request)
    if not origin:
        return error(403, "Use the local Student Tracker address.")
    method, route = request.method, request.scope["path"]
    secure = request.scope["scheme"] == "https"
    cookie = ("__Host-" if secure else "") + "tracker_" + str(request.scope["server"][1])
    raw = request.cookies.get(cookie, "")
    request.state.cookie, request.state.token = cookie, raw
    request.state.origin, request.state.secure = origin, secure
    if route.startswith("/static/") and not re.fullmatch(r"/static/[a-z-]+\.(js|css)", route):
        return error(404, "File unavailable.")
    if (method, route) not in PUBLIC:
        session = await run_in_threadpool(faculty.lookup, path(), origin, raw,
                                          route != "/auth/session" and method in READ)
        if not session:
            if method in READ and (route in ("/", "/upload", "/docs") or
                                   request.headers.get("sec-fetch-mode") == "navigate"):
                return RedirectResponse("/login", status_code=303)
            return error(401, "Sign in to continue.")
        request.state.session = session
        if method not in READ:
            supplied = request.headers.get("x-csrf-token", "")
            if not secrets.compare_digest(supplied.encode(), session["csrf"].encode()):
                return error(403, "Invalid request. Reload and try again.")
    if method not in READ:
        if request.headers.getlist("origin") != [origin]:
            return error(403, "Request origin rejected.")
        # Bound the body before multipart parsing or JSON validation.
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or len(size) > 12 or "transfer-encoding" in request.headers:
            return error(411, "Provide a request length.")
        limit = 16384 if route == "/auth/login" else 6 * 1024 ** 2 if route.startswith("/api/uploads/") else 16 * 1024 ** 2
        if int(size) > limit:
            return error(413, "Request too large.")
        if route != "/auth/login":
            if not await run_in_threadpool(faculty.lookup, path(), origin, raw, True):
                return error(401, "Sign in to continue.")
    return await call_next(request)


def install(app, root, path):
    @app.middleware("http")
    async def protect(request, call_next):
        try:
            response = await access(request, call_next, path)
        except Exception:
            response = error(500, "Request failed. Please retry.")
        response.headers.update({
            "Cache-Control": "no-store, private",
            "Content-Security-Policy": POLICY,
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            "Cross-Origin-Resource-Policy": "same-origin",
        })
        return response

    @app.exception_handler(RequestValidationError)
    async def validation(request, exc):
        return error(422, "Check the submitted fields and their formats.")

    @app.get("/login", include_in_schema=False)
    def login_page():
        return FileResponse(root / "frontend/login.html")

    @app.post("/auth/login", include_in_schema=False)
    async def login(request: Request):
        failure = "Unable to sign in. Check your credentials."
        if request.headers.get("content-type", "").split(";")[0].lower() != "application/json":
            return error(415, "Use JSON.")
        try:
            data = await request.json()
        except (ValueError, RecursionError):
            return error(400, failure)
        if not isinstance(data, dict) or set(data) != {"username", "password"}:
            return error(400, failure)
        name, password = data["username"], data["password"]
        if not isinstance(name, str) or not isinstance(password, str) or len(name)>128 or len(password)>1024:
            return error(400, failure)
        state = request.state
        token, retry = await run_in_threadpool(faculty.sign_in, path(), state.origin, name, password, state.token)
        if retry:
            response = error(429, "Too many attempts. Try again in a few minutes.")
            response.headers["Retry-After"] = str(retry)
            return response
        if not token:
            return error(401, failure)
        response = JSONResponse({"ok": True})
        response.set_cookie(state.cookie, token, httponly=True, samesite="strict",
                            secure=state.secure, path="/")
        return response

    @app.get("/auth/session", include_in_schema=False)
    def identity(request: Request):
        return request.state.session

    @app.post("/auth/logout", include_in_schema=False)
    def logout(request: Request):
        state = request.state
        faculty.revoke(path(), state.token)
        response = JSONResponse({"ok": True})
        response.delete_cookie(state.cookie, path="/", httponly=True, secure=state.secure, samesite="strict")
        return response

    @app.get("/docs", include_in_schema=False)
    def docs():
        return FileResponse(root / "frontend/docs.html")

    @app.get("/docs/{asset}", include_in_schema=False)
    def docs_asset(asset: str):
        if asset not in {"swagger-ui.css", "swagger-ui-bundle.js"}:
            return error(404, "File unavailable.")
        return FileResponse(root / "node_modules/swagger-ui-dist" / asset)
