from flask import Flask, request, jsonify, render_template, session, redirect
import pyodbc
import bcrypt
import requests

app = Flask(__name__)
app.secret_key = "health_secret_key"

API_KEY = "AIzaSyDolgQ0OmsOuC2nOfCxgYsXT4Lg57NrvQQ"
API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={API_KEY}"


def get_connection():
    return pyodbc.connect(
        "DRIVER={SQL Server};"
        "SERVER=localhost\SQLEXPRESS01;"
        "DATABASE=HealthApp;"
        "Trusted_Connection=yes;"
    )


# HOME
@app.route("/")
def home():
    return redirect("/login")


# LOGIN PAGE
@app.route("/login")
def login_page():
    return render_template("login.html")


# SIGNUP PAGE
@app.route("/signup")
def signup_page():
    return render_template("signup.html")


# DASHBOARD
@app.route("/dashboard")
def dashboard():
    if not session.get("username"):
        return redirect("/login")

    return render_template("dashboard.html", username=session["username"])


# DELETE CHAT
@app.route("/delete_chat/<int:chat_id>", methods=["DELETE"])
def delete_chat(chat_id):

    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Not logged in"})

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        DELETE FROM ChatHistory
        WHERE id=? AND user_id=?
    """, (chat_id, user_id))

    conn.commit()
    conn.close()

    return jsonify({"message": "deleted"})


# AI FUNCTION (clean response)
def analyze_symptoms(symptoms):

    prompt = f"""
You are a medical educational assistant.

Return STRICT bullet format only:

🧠 Possible Conditions:
- ...
💡 Advice:
- ...
⚠️ Precautions:
- ...
🏥 When to see a doctor:
- ...

Rules:
- NO paragraphs
- ONLY bullets
- SIMPLE and readable

Symptoms:
{symptoms}
"""

    payload = {
        "contents": [{"parts": [{"text": prompt}]}]
    }

    try:
        response = requests.post(API_URL, json=payload)
        data = response.json()

        if "candidates" not in data:
            return "AI error: no response"

        return data["candidates"][0]["content"]["parts"][0]["text"]

    except Exception:
        return "AI service error"


# ANALYZE
@app.route("/analyze", methods=["POST"])
def analyze():

    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Not logged in"})

    symptoms = request.json.get("symptoms")

    result = analyze_symptoms(symptoms)

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO ChatHistory (user_id, message, response)
        VALUES (?, ?, ?)
    """, (user_id, symptoms, result))

    conn.commit()
    conn.close()

    return jsonify({"result": result})


# HISTORY
@app.route("/history")
def history():

    user_id = session.get("user_id")
    if not user_id:
        return jsonify([])

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, message, response, created_at
        FROM ChatHistory
        WHERE user_id=?
        ORDER BY id DESC
    """, (user_id,))

    rows = cursor.fetchall()
    conn.close()

    return jsonify([
        {
            "id": r[0],
            "message": r[1],
            "response": r[2],
            "time": str(r[3])
        }
        for r in rows
    ])


# SIGNUP
@app.route("/signup", methods=["POST"])
def signup():

    data = request.json

    username = data.get("username")
    email = data.get("email")
    password = data.get("password")

    if not username or not email or not password:
        return jsonify({"error": "Fill all fields"})

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM Users WHERE email=?", (email,))
    if cursor.fetchone():
        return jsonify({"error": "Email exists"})

    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    cursor.execute("""
        INSERT INTO Users (username, email, password)
        VALUES (?, ?, ?)
    """, (username, email, hashed))

    conn.commit()
    conn.close()

    return jsonify({"message": "Account created"})


# LOGIN
@app.route("/login", methods=["POST"])
def login():

    data = request.json

    email = data.get("email")
    password = data.get("password")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, username, password
        FROM Users
        WHERE email=?
    """, (email,))

    user = cursor.fetchone()
    conn.close()

    if user and bcrypt.checkpw(password.encode(), user[2].encode()):

        session["user_id"] = user[0]
        session["username"] = user[1]

        return jsonify({
            "message": "Login success",
            "redirect": "/dashboard"
        })

    return jsonify({"error": "Invalid login"})


# LOGOUT
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


if __name__ == "__main__":
    app.run(debug=True)