
import os
from flask import Flask, render_template
from chart_api import chart_api

app = Flask(__name__)

app.register_blueprint(chart_api)


@app.route("/")
def home():
    return render_template("chart.html")


@app.route("/health")
def health():
    return {"status": "GTI PRO V8 is running"}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
    
