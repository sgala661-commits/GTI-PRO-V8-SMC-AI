
from flask import Flask, render_template
from chart_api import chart_api

app = Flask(__name__)

app.register_blueprint(chart_api)


@app.route("/")
def home():
    return render_template("chart.html")


@app.route("/health")
def health():
    return {"status": "GTI PRO V7 is running"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
    
