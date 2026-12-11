import os
from flask import Flask, request, jsonify
app = Flask(__name__)

def build(loan):
    d = loan["days_left"]
    if d < 0:   level, text = "overdue", f"Muddati {-d} kunga o'tgan! Kitobni zudlik bilan qaytaring."
    elif d <= 3: level, text = "soon", f"Qaytarish muddatiga {d} kun qoldi."
    else:        level, text = "ok", "Muddat bor."
    return {**loan, "level": level, "message": text}
@app.route('/')
def home():
    return """
    <h1>Kutubhona</h1>
    <p>Sayt muvaffaqiyatli ishga tushdi!</p>
    """
@app.route("/api/remind", methods=["POST"])
def remind():
    loans = request.get_json(force=True).get("loans", [])
    return jsonify(reminders=[build(l) for l in loans])

@app.route("/health")
def health():
    return jsonify(status="ok", service="reminder")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5001)))
