from flask import Flask, render_template, redirect

from tools.print_system.app import print_system
from tools.header_system.app import header_system


app = Flask(__name__)

app.register_blueprint(print_system, url_prefix="/print_system")
app.register_blueprint(header_system, url_prefix="/header_system")


@app.route("/")
def home():
    return render_template("home.html")


@app.route("/print")
def open_print():
    return redirect("/print_system")


@app.route("/header")
def open_header():
    return redirect("/header_system")


import os

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)