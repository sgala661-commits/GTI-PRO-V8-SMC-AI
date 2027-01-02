from flask import Blueprint, jsonify, request
from market_data import create_client
import threading
import time

stock_search = Blueprint("stock_search", __name__)

_cache = {}
_lock = threading.Lock()
CACHE_SECONDS = 3600


@stock_search.route("/api/stock-search")
def search_stocks():
    query = request.args.get("q", "").upper().strip()

    if not query:
        return jsonify({
            "status": "success",
            "results": []
        })

    query = query.removesuffix("-EQ").strip()

    if len(query) < 2 or len(query) > 60:
        return jsonify({
            "status": "success",
            "results": []
        })

    try:
        with _lock:
            cached = _cache.get(query)

            if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
                return jsonify({
                    "status": "success",
                    "results": cached[1]
                })

            client = create_client()

            response = client.searchScrip(
                exchange="NSE",
                searchscrip=query
            )

            if not isinstance(response, dict):
                raise RuntimeError("Invalid Angel search response")

            if not response.get("status"):
                raise RuntimeError("Angel search API failed")

            exact = []
            starts = []
            contains = []

            for item in response.get("data") or []:
                symbol = str(
                    item.get("tradingsymbol", "")
                ).upper().strip()

                token = str(
                    item.get("symboltoken", "")
                ).strip()

                if not symbol.endswith("-EQ"):
                    continue

                if not token.isdigit():
                    continue

                stock = {
                    "symbol": symbol,
                    "token": token
                }

                name = symbol.removesuffix("-EQ")

                if name == query:
                    exact.append(stock)
                elif name.startswith(query):
                    starts.append(stock)
                elif query in name:
                    contains.append(stock)

            results = (exact + starts + contains)[:30]

            _cache[query] = (time.monotonic(), results)

            return jsonify({
                "status": "success",
                "results": results
            })

    except Exception as error:
        return jsonify({
            "status": "error",
            "message": str(error)
        }), 503
