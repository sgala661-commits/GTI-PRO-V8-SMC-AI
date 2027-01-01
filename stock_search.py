from flask import Blueprint, jsonify, request
from universe import get_universe
import time
import threading

stock_search = Blueprint("stock_search", __name__)

_cache = []
_cache_time = 0
_lock = threading.Lock()
CACHE_SECONDS = 3600


def get_stock_list():
    global _cache, _cache_time

    with _lock:
        if _cache and time.monotonic() - _cache_time < CACHE_SECONDS:
            return _cache

        universe = get_universe()
        cash = universe["cash"]

        stocks = []

        for _, row in cash.iterrows():
            symbol = str(row["symbol"]).upper().strip()
            token = str(row["token"]).strip()

            if symbol and token.isdigit():
                stocks.append({
                    "symbol": symbol,
                    "token": token
                })

        _cache = stocks
        _cache_time = time.monotonic()

        return _cache


@stock_search.route("/api/stock-search")
def search_stocks():
    try:
        query = request.args.get(
            "q", ""
        ).upper().strip()

        if not query:
            return jsonify({
                "status": "success",
                "results": []
            })

        stocks = get_stock_list()

        exact = []
        starts = []
        contains = []

        for stock in stocks:
            symbol = stock["symbol"]
            name = symbol.removesuffix("-EQ")

            if name == query:
                exact.append(stock)

            elif name.startswith(query):
                starts.append(stock)

            elif query in name:
                contains.append(stock)

        results = (exact + starts + contains)[:30]

        return jsonify({
            "status": "success",
            "results": results
        })

    except Exception as error:
        return jsonify({
            "status": "error",
            "message": str(error)
        }), 503
