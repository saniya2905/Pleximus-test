"""
app.py
------
PlexiAgent AI - Simple Web Version
A single-file Flask backend with 4 tools: Calculator, Weather,
Text Utility, and Currency Converter. Pure Python + HTML + CSS,
no JavaScript, no API key required.

Run with:
    python app.py
Then open:
    http://127.0.0.1:5000
"""

import ast
import math
import operator

import requests
from flask import Flask, render_template, request

app = Flask(__name__)

REQUEST_TIMEOUT = 10


# ---------------------------------------------------------------------------
# TOOL 1: CALCULATOR (safe evaluator, no unrestricted eval)
# ---------------------------------------------------------------------------
_ALLOWED_BINOPS = {
    ast.Add: operator.add, ast.Sub: operator.sub,
    ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.FloorDiv: operator.floordiv,
}
_ALLOWED_UNARYOPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_ALLOWED_FUNCS = {"sqrt": math.sqrt, "abs": abs, "round": round}


def _safe_eval_node(node):
    if isinstance(node, ast.Expression):
        return _safe_eval_node(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError("Only numeric constants are allowed.")
    if isinstance(node, ast.BinOp):
        op_type = type(node.op)
        if op_type not in _ALLOWED_BINOPS:
            raise ValueError("Operator not allowed.")
        return _ALLOWED_BINOPS[op_type](_safe_eval_node(node.left), _safe_eval_node(node.right))
    if isinstance(node, ast.UnaryOp):
        op_type = type(node.op)
        if op_type not in _ALLOWED_UNARYOPS:
            raise ValueError("Unary operator not allowed.")
        return _ALLOWED_UNARYOPS[op_type](_safe_eval_node(node.operand))
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in _ALLOWED_FUNCS:
            raise ValueError("Only sqrt(), abs(), round() are allowed.")
        return _ALLOWED_FUNCS[node.func.id](*[_safe_eval_node(a) for a in node.args])
    raise ValueError("Unsupported expression.")


def calculator(expression):
    if not expression or not expression.strip():
        return None, "Please enter an expression."
    cleaned = expression.strip().lower()
    if "% of" in cleaned:
        try:
            left, right = cleaned.split("% of")
            return (float(left.strip()) / 100.0) * float(right.strip()), None
        except Exception as exc:
            return None, f"Invalid percentage expression: {exc}"
    cleaned = cleaned.replace("%", "/100")
    try:
        return _safe_eval_node(ast.parse(cleaned, mode="eval")), None
    except ZeroDivisionError:
        return None, "Division by zero."
    except Exception as exc:
        return None, f"Could not evaluate: {exc}"


# ---------------------------------------------------------------------------
# TOOL 2: WEATHER (Open-Meteo, no API key)
# ---------------------------------------------------------------------------
CITY_COORDINATES = {
    "mumbai": (19.0760, 72.8777), "ratnagiri": (16.9902, 73.3120),
    "pune": (18.5204, 73.8567), "delhi": (28.6139, 77.2090),
    "bengaluru": (12.9716, 77.5946), "bangalore": (12.9716, 77.5946),
    "kolkata": (22.5726, 88.3639), "chennai": (13.0827, 80.2707),
}
_WEATHER_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog", 51: "Light drizzle",
    61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
    71: "Slight snow", 80: "Rain showers", 95: "Thunderstorm",
}


def get_weather(city):
    if not city or not city.strip():
        return None, "Please enter a city name."
    key = city.strip().lower()
    if key not in CITY_COORDINATES:
        supported = ", ".join(sorted(c.title() for c in CITY_COORDINATES))
        return None, f"'{city}' is not supported. Try: {supported}."
    lat, lon = CITY_COORDINATES[key]
    try:
        r = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={"latitude": lat, "longitude": lon, "current_weather": "true"},
            timeout=REQUEST_TIMEOUT,
        )
        r.raise_for_status()
        data = r.json().get("current_weather", {})
        if not data:
            return None, "Weather data missing from response."
        condition = _WEATHER_CODES.get(data.get("weathercode"), "Unknown")
        return {
            "city": city.title(),
            "temp": data["temperature"],
            "wind": data["windspeed"],
            "condition": condition,
        }, None
    except requests.exceptions.Timeout:
        return None, "Weather request timed out."
    except requests.exceptions.RequestException as exc:
        return None, f"Network error: {exc}"
    except (KeyError, ValueError) as exc:
        return None, f"Unexpected weather response: {exc}"


# ---------------------------------------------------------------------------
# TOOL 3: TEXT UTILITY
# ---------------------------------------------------------------------------
def text_utility(text, operation):
    if not text or not text.strip():
        return None, "Please enter some text."
    if operation == "word_count":
        return len(text.split()), None
    if operation == "char_count":
        return len(text), None
    if operation == "reverse":
        return text[::-1], None
    if operation == "uppercase":
        return text.upper(), None
    if operation == "lowercase":
        return text.lower(), None
    return None, "Unsupported operation."


# ---------------------------------------------------------------------------
# TOOL 4: CURRENCY CONVERTER (Frankfurter, no API key)
# ---------------------------------------------------------------------------
def currency_converter(amount, from_currency, to_currency):
    try:
        amount = float(amount)
    except (TypeError, ValueError):
        return None, "Amount must be a valid number."
    if amount <= 0:
        return None, "Amount must be greater than zero."
    from_code = (from_currency or "").strip().upper()
    to_code = (to_currency or "").strip().upper()
    if len(from_code) != 3 or len(to_code) != 3:
        return None, "Use 3-letter currency codes, e.g. USD, INR."
    try:
        r = requests.get(
            "https://api.frankfurter.dev/v1/latest",
            params={"from": from_code, "to": to_code},
            timeout=REQUEST_TIMEOUT,
        )
        r.raise_for_status()
        rates = r.json().get("rates", {})
        if to_code not in rates:
            return None, f"No rate found for {from_code} -> {to_code}."
        rate = rates[to_code]
        return {
            "amount": amount, "from": from_code, "to": to_code,
            "rate": rate, "converted": round(amount * rate, 2),
        }, None
    except requests.exceptions.Timeout:
        return None, "Currency request timed out."
    except requests.exceptions.RequestException as exc:
        return None, f"Network error: {exc}"


# ---------------------------------------------------------------------------
# ROUTES
# ---------------------------------------------------------------------------
@app.route("/", methods=["GET", "POST"])
def index():
    results = {"calc": None, "weather": None, "text": None, "currency": None}
    errors = {"calc": None, "weather": None, "text": None, "currency": None}

    if request.method == "POST":
        tool = request.form.get("tool")

        if tool == "calc":
            results["calc"], errors["calc"] = calculator(request.form.get("expression", ""))

        elif tool == "weather":
            results["weather"], errors["weather"] = get_weather(request.form.get("city", ""))

        elif tool == "text":
            results["text"], errors["text"] = text_utility(
                request.form.get("text", ""), request.form.get("operation", "")
            )

        elif tool == "currency":
            results["currency"], errors["currency"] = currency_converter(
                request.form.get("amount", ""),
                request.form.get("from_currency", ""),
                request.form.get("to_currency", ""),
            )

    return render_template("index.html", results=results, errors=errors, form=request.form)


if __name__ == "__main__":
    app.run(debug=True)
