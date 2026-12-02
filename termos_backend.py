"""
Backend para os Termos do AnimalLuz
Servidor Flask separado para geracao de termos de adocao e eutanasia
Executar na porta 5500: python termos_backend.py
"""

import sqlite3
from flask import Flask, render_template, request, jsonify
from datetime import datetime

app = Flask(__name__, 
            template_folder="termos",
            static_folder="static")

DB_PATH = "banco.db"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def get_animais():
    conn = get_db_connection()
    animais = conn.execute("""
        SELECT 
            prontuario,
            nome_animal,
            nome_tutor,
            cpf,
            especie,
            raca,
            sexo,
            cor,
            data_nascimento
        FROM animais 
        WHERE status = "ativo"
        ORDER BY nome_animal
    """).fetchall()
    conn.close()
    return [dict(row) for row in animais]

@app.route("/")
def index():
    return """<!DOCTYPE html>
<html lang="pt-br">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AnimalLuz - Termos</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: "Segoe UI", sans-serif; background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%); min-height: 100vh; display: flex; justify-content: center; align-items: center; padding: 20px; }
        .container { background: white; border-radius: 15px; box-shadow: 0 20px 60px rgba(0,0,0,0.3); padding: 50px; text-align: center; max-width: 600px; width: 100%; }
        h1 { color: #1e3c72; margin-bottom: 10px; font-size: 32px; }
        .subtitle { color: #666; margin-bottom: 40px; font-size: 18px; }
        .options { display: flex; flex-direction: column; gap: 20px; }
        .option-btn { display: flex; align-items: center; justify-content: center; padding: 30px; border: 2px solid #e0e0e0; border-radius: 12px; text-decoration: none; font-size: 20px; font-weight: bold; transition: all 0.3s ease; cursor: pointer; }
        .option-btn:hover { transform: translateY(-5px); box-shadow: 0 10px 30px rgba(0,0,0,0.2); }
        .option-btn.adocao { background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%); color: white; border-color: #11998e; }
        .option-btn.eutanasia { background: linear-gradient(135deg, #eb3349 0%, #f45c43 100%); color: white; border-color: #eb3349; }
        .icon { font-size: 36px; margin-right: 15px; }
        .description { font-size: 14px; font-weight: normal; opacity: 0.9; margin-top: 5px; }
        footer { margin-top: 40px; color: #999; font-size: 12px; }
    </style>
</head>
<body>
    <div class="container">
        <h1>🐾 AnimalLuz</h1>
        <p class="subtitle">Selecione o tipo de termo</p>
        <div class="options">
            <a href="/adocao" class="option-btn adocao">
                <span class="icon">🏠</span>
                <div>Termo de Adocao<div class="description">Registro de adocao responsavel</div></div>
            </a>
            <a href="/eutanasia" class="option-btn eutanasia">
                <span class="icon">📋</span>
                <div>Termo de Eutanasia<div class="description">Consentimento para eutanasia</div></div>
            </a>
        </div>
        <footer>Sistema AnimalLuz - Prefeitura de Juatuba</footer>
    </div>
</body>
</html>"""

@app.route("/adocao")
def termo_adocao():
    animais = get_animais()
    return render_template("adocao.html", animais=animais, data_hora=datetime.now().strftime("%d/%m/%Y %H:%M"))

@app.route("/eutanasia")
def termo_eutanasia():
    animais = get_animais()
    return render_template("termo_eutanasia.html", animais=animais, data_hora=datetime.now().strftime("%d/%m/%Y %H:%M"))

@app.route("/api/animais")
def api_animais():
    return jsonify(get_animais())

@app.route("/api/animal/<int:prontuario>")
def api_animal(prontuario):
    conn = get_db_connection()
    animal = conn.execute("SELECT * FROM animais WHERE prontuario = ?", (prontuario,)).fetchone()
    conn.close()
    if animal:
        return jsonify(dict(animal))
    return jsonify({"error": "Animal nao encontrado"}), 404

if __name__ == "__main__":
    print("=" * 50)
    print("🐾 Servidor de Termos AnimalLuz")
    print("=" * 50)
    print("Acesse: http://0.0.0.0:5500")
    print("=" * 50)
    app.run(host="0.0.0.0", port=5500, debug=True)
