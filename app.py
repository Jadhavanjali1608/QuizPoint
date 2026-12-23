
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import psycopg
from psycopg.rows import dict_row
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "quizpoint_dev_secret_key")

DATABASE_URL = os.environ.get("DATABASE_URL")

GAMES = {
    "snake_ladder": "Snake & Ladder",
    "tic_tac_toe": "Tic Tac Toe",
    "jigsaw": "Jigsaw Puzzle",
    "image_puzzle": "Image Puzzle",
    "ludo": "Ludo",
    "memory_match": "Memory Match",
    "whack_mole": "Whack-a-Mole",
    "rock_paper_scissors": "Rock Paper Scissors"
}


def get_db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL environment variable is missing.")

    connection = psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
        connect_timeout=10
    )

    with connection.cursor() as cursor:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id BIGSERIAL PRIMARY KEY,
                username TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
            )
        """)

    connection.commit()
    return connection


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not username or not email or not password or not confirm_password:
            flash("Please fill in all fields.", "error")
            return redirect(url_for("register"))

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for("register"))

        if len(password) < 6:
            flash("Password must contain at least 6 characters.", "error")
            return redirect(url_for("register"))

        try:
            with get_db() as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT id FROM users WHERE email = %s",
                        (email,)
                    )
                    if cursor.fetchone():
                        flash("Email already registered. Please login.", "error")
                        return redirect(url_for("register"))

                    hashed_password = generate_password_hash(password)

                    cursor.execute(
                        """
                        INSERT INTO users (username, email, password)
                        VALUES (%s, %s, %s)
                        """,
                        (username, email, hashed_password)
                    )

            flash("Registration successful. Please login.", "success")
            return redirect(url_for("login"))

        except Exception:
            app.logger.exception("Registration failed")
            flash("Registration failed. Please try again.", "error")
            return redirect(url_for("register"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        try:
            with get_db() as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT * FROM users WHERE email = %s",
                        (email,)
                    )
                    user = cursor.fetchone()

            if user and check_password_hash(user["password"], password):
                session.clear()
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                session["email"] = user["email"]
                return redirect(url_for("dashboard"))

        except Exception:
            app.logger.exception("Login failed")
            flash("Unable to login right now. Please try again.", "error")
            return redirect(url_for("login"))

        flash("Invalid email or password.", "error")
        return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template(
        "dashboard.html",
        games=GAMES,
        username=session.get("username")
    )


@app.route("/admin")
def admin():
    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template("admin.html")


@app.route("/game/<game_name>")
def game(game_name):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if game_name not in GAMES:
        return "Game not found", 404

    template_path = f"games/{game_name}.html"

    try:
        return render_template(template_path)
    except Exception:
        return f"Game page missing: {template_path}", 404


@app.route("/health")
def health():
    return {
        "status": "success",
        "project": "QuizPoint",
        "total_games": len(GAMES),
        "database_configured": bool(DATABASE_URL),
        "games": GAMES
    }


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
