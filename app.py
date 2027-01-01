import os

from flask import Flask, render_template, jsonify, request

from chart_api import chart_api
from scanner import run_cash_scan
from options_live_scanner import run_live_options_scan
from fo_breakout_scanner import run_fo_breakout_scan

app = Flask(__name__)
app.register_blueprint(chart_api)


@app.route("/")
def home():
    return render_template("chart.html")


@app.route("/health")
def health():
    return jsonify({
        "status": "GTI PRO V8 is running",
        "automatic_orders": False
    })


# ==========================================
# CASH SCANNER
# ==========================================

@app.route("/api/scanner/cash", methods=["GET"])
def cash_scanner_api():

    timeframe = request.args.get(
        "timeframe", "5M"
    ).upper()

    try:
        limit = int(request.args.get("limit", "2"))

        if limit < 1 or limit > 5:
            return jsonify({
                "status": "error",
                "message": "Limit must be between 1 and 5"
            }), 400

        if timeframe not in ["5M", "15M"]:
            return jsonify({
                "status": "error",
                "message": "Use 5M or 15M timeframe"
            }), 400

        result = run_cash_scan(
            limit=limit,
            timeframe=timeframe
        )

        return jsonify(result)

    except Exception as error:
        return jsonify({
            "status": "error",
            "scanner": "GTI PRO V8 CASH",
            "message": str(error)
        }), 503


# ==========================================
# MULTI-STOCK OPTIONS SCANNER
# ==========================================

@app.route("/api/scanner/options", methods=["GET"])
def options_scanner_api():

    try:
        batch = int(request.args.get("batch", "0"))

        if batch < 0:
            return jsonify({
                "status": "error",
                "message": "Batch cannot be negative"
            }), 400

        result = run_live_options_scan(batch=batch)

        return jsonify({
            "status": "success",
            "scanner": "GTI PRO V8 MULTI STOCK OPTIONS",
            "result": result,
            "automatic_orders": False
        })

    except Exception as error:
        return jsonify({
            "status": "error",
            "scanner": "GTI PRO V8 OPTIONS",
            "message": str(error),
            "automatic_orders": False
        }), 503


# ==========================================
# ALL F&O EARLY BREAKOUT / BREAKDOWN
# ==========================================

@app.route("/api/scanner/fo-breakout", methods=["GET"])
def fo_breakout_scanner_api():

    try:
        batch = int(request.args.get("batch", "0"))

        if batch < 0:
            return jsonify({
                "status": "error",
                "message": "Batch cannot be negative"
            }), 400

        result = run_fo_breakout_scan(batch=batch)

        return jsonify(result)

    except Exception as error:
        return jsonify({
            "status": "error",
            "scanner": "GTI PRO V8 F&O EARLY SCANNER",
            "message": str(error),
            "automatic_orders": False
        }), 503


# ==========================================
# START SERVER
# ==========================================

if __name__ == "__main__":

    port = int(os.environ.get("PORT", 5000))

    app.run(
        host="0.0.0.0",
        port=port
    )
