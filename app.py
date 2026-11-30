import os
import uuid
import sqlite3
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from flask import Flask, render_template, request, jsonify, session, g

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "troque-esta-chave-antes-de-publicar")
DB_PATH = os.environ.get("DATABASE_PATH", "carteira.db")
DEMO_MODE = os.environ.get("DEMO_MODE", "true").lower() == "true"

DEPOSIT_FEE_CENTS = 500
WITHDRAW_FEE_PERCENT = Decimal("0.20")
MIN_WITHDRAW_CENTS = 2500

def money_to_cents(value):
    try:
        amount = Decimal(str(value).replace(",", "."))
        if not amount.is_finite() or amount <= 0:
            raise ValueError()
        return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError):
        raise ValueError("Informe um valor válido.")

def cents_to_money(cents):
    return f"{Decimal(cents) / 100:.2f}"

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(error=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        balance_cents INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS transactions (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        kind TEXT NOT NULL,
        amount_cents INTEGER NOT NULL,
        fee_cents INTEGER NOT NULL DEFAULT 0,
        net_cents INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL,
        description TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    """)
    conn.commit()
    conn.close()

def current_user_id():
    # Protótipo: ID aleatório de sessão. Não representa autenticação Telegram.
    if "demo_user_id" not in session:
        session["demo_user_id"] = "DEMO-" + uuid.uuid4().hex[:10].upper()
    uid = session["demo_user_id"]
    conn = db()
    conn.execute("INSERT OR IGNORE INTO users (id, balance_cents) VALUES (?, 0)", (uid,))
    conn.commit()
    return uid

@app.get("/")
def index():
    uid = current_user_id()
    return render_template("index.html", user_id=uid, demo_mode=DEMO_MODE)

@app.get("/api/wallet")
def wallet():
    uid = current_user_id()
    conn = db()
    user = conn.execute("SELECT balance_cents FROM users WHERE id=?", (uid,)).fetchone()
    rows = conn.execute(
        "SELECT kind, amount_cents, fee_cents, net_cents, status, description, created_at "
        "FROM transactions WHERE user_id=? ORDER BY created_at DESC LIMIT 20", (uid,)
    ).fetchall()
    return jsonify({
        "user_id": uid,
        "balance": cents_to_money(user["balance_cents"]),
        "transactions": [dict(r) for r in rows],
        "demo_mode": DEMO_MODE
    })

@app.post("/api/demo/deposit")
def demo_deposit():
    if not DEMO_MODE:
        return jsonify(error="Modo de demonstração desativado."), 403
    uid = current_user_id()
    data = request.get_json(silent=True) or {}
    try:
        gross = money_to_cents(data.get("amount", ""))
    except ValueError as e:
        return jsonify(error=str(e)), 400

    if gross <= DEPOSIT_FEE_CENTS:
        return jsonify(error="O depósito precisa ser maior que a taxa de R$ 5,00."), 400

    fee = DEPOSIT_FEE_CENTS
    net = gross - fee
    conn = db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("UPDATE users SET balance_cents=balance_cents+? WHERE id=?", (net, uid))
        conn.execute(
            "INSERT INTO transactions (id,user_id,kind,amount_cents,fee_cents,net_cents,status,description) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (uuid.uuid4().hex, uid, "DEPOSITO_DEMO", gross, fee, net, "SIMULADO",
             "Crédito fictício de demonstração; não é um Pix real.")
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return jsonify(message="Depósito fictício registrado.", credited=cents_to_money(net))

@app.post("/api/withdraw")
def withdraw():
    uid = current_user_id()
    data = request.get_json(silent=True) or {}
    pix_key = str(data.get("pix_key", "")).strip()
    if not pix_key or len(pix_key) > 150:
        return jsonify(error="Informe uma chave Pix válida para registrar a solicitação."), 400
    try:
        amount = money_to_cents(data.get("amount", ""))
    except ValueError as e:
        return jsonify(error=str(e)), 400

    if amount < MIN_WITHDRAW_CENTS:
        return jsonify(error="O saque mínimo é de R$ 25,00."), 400

    fee = int((Decimal(amount) * WITHDRAW_FEE_PERCENT).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    net = amount - fee
    if net <= 0:
        return jsonify(error="O valor líquido precisa ser maior que zero."), 400

    conn = db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        user = conn.execute("SELECT balance_cents FROM users WHERE id=?", (uid,)).fetchone()
        if not user or user["balance_cents"] < amount:
            conn.rollback()
            return jsonify(error="Saldo insuficiente para cobrir o valor total do saque."), 400

        # Em teste, debita o valor pedido e registra como pendente/fictício.
        conn.execute("UPDATE users SET balance_cents=balance_cents-? WHERE id=?", (amount, uid))
        conn.execute(
            "INSERT INTO transactions (id,user_id,kind,amount_cents,fee_cents,net_cents,status,description) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (uuid.uuid4().hex, uid, "SAQUE_DEMO", amount, fee, net, "PENDENTE_DEMO",
             "Solicitação fictícia. Nenhum Pix foi enviado. Chave: " + pix_key)
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return jsonify(message="Solicitação fictícia registrada. Nenhum Pix foi enviado.",
                   fee=cents_to_money(fee), net=cents_to_money(net))

@app.errorhandler(500)
def internal_error(error):
    return jsonify(error="Erro interno. Confira os logs do Render."), 500

init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
