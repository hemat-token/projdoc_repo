"""Server Flask contoh."""
from flask import Flask, jsonify

app = Flask(__name__)


@app.route("/api/items", methods=["GET"])
def list_items(limit: int = 10, offset: int = 0):
    """Daftar item."""
    return jsonify([])


@app.post("/api/items")
def create_item(name: str, price: float = 0.0):
    """Buat item baru."""
    return jsonify({"ok": True})


class Repo:
    """Penyimpanan sederhana."""

    def __init__(self, path: str):
        self.path = path

    def load(self, key):
        return key
