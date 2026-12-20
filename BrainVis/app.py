"""Read-only WSGI entry point. Preserve /BrainVis/ when proxying."""

import gzip
import json

import pymysql
from flask import Flask, Response, abort, request
from werkzeug.exceptions import HTTPException

from . import data

PREFIX = "/BrainVis"
app = Flask(__name__, static_url_path=PREFIX + "/static", static_folder="static")
app.config.update(MAX_CONTENT_LENGTH=1024)


@app.after_request
def headers(response):
    response.headers.update(
        {
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; font-src 'self'; connect-src 'self'; "
            "img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; "
            "form-action 'none'; object-src 'none'",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Cross-Origin-Resource-Policy": "same-origin",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            "Cache-Control": "no-store" if "/api/" in request.path else "no-cache",
        }
    )
    return response


@app.errorhandler(Exception)
def unavailable(error):
    if isinstance(error, HTTPException):
        status = error.code
    elif isinstance(error, LookupError):
        status = 404
    else:
        status = 503 if isinstance(error, (pymysql.Error, OSError)) else 500
        # Do not put SQL, secrets, annotations or file paths into the HTTP error.
        app.logger.error("BrainVis request failed (%s)", type(error).__name__)
    return {"error": "Scan unavailable" if status == 404 else "Request unavailable"}, status


def as_json(payload):
    body = json.dumps(payload, allow_nan=False, separators=(",", ":")).encode()
    headers = {"Vary": "Accept-Encoding"}
    if len(body) > 1500 and request.accept_encodings["gzip"] > 0:
        body = gzip.compress(body, compresslevel=3)
        headers["Content-Encoding"] = "gzip"
    return Response(body, headers=headers, mimetype="application/json")


@app.get(PREFIX + "/")
def index():
    return app.send_static_file("index.html")


@app.get(PREFIX + "/api/catalog")
def catalog():
    return as_json(data.catalog())


@app.get(PREFIX + "/api/scans/start")
def start():
    result = data.first_scan()
    if not result:
        abort(404)
    return as_json(data.detail(result["id"]))


@app.get(PREFIX + "/api/scans/<int:rid>")
def detail(rid):
    if not 0 < rid <= 2_147_483_647:
        abort(404)
    return as_json(data.detail(rid))


@app.get(PREFIX + "/api/scans/<int:rid>/chunks/<int:index>")
def samples(rid, index):
    if not 0 < rid <= 2_147_483_647 or index > 1_000_000:
        abort(404)
    return Response(data.chunk(rid, index), mimetype="application/octet-stream")
