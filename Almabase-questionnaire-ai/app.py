from flask import Flask, render_template, request, redirect, send_file
import sqlite3
import os
from docx import Document
from openai import OpenAI
import config

app = Flask(__name__)
app.secret_key = "secret123"

client = OpenAI(api_key=config.OPENAI_API_KEY)

os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
os.makedirs(config.REFERENCE_FOLDER, exist_ok=True)
os.makedirs(config.EXPORT_FOLDER, exist_ok=True)


def get_reference_text():
    text = ""
    for file in os.listdir(config.REFERENCE_FOLDER):
        path = os.path.join(config.REFERENCE_FOLDER, file)
        with open(path, "r", encoding="utf-8") as f:
            text += f.read() + "\n"
    return text


def generate_answer(question, references):

    prompt = f"""
Use the reference documents to answer the question.

References:
{references}

Question:
{question}

If answer not found return:
Not found in references.
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"user","content":prompt}]
    )

    return response.choices[0].message.content


@app.route("/", methods=["GET","POST"])
def login():

    if request.method == "POST":

        user = request.form["username"]
        pwd = request.form["password"]

        conn = sqlite3.connect(config.DATABASE)
        cur = conn.cursor()

        cur.execute("CREATE TABLE IF NOT EXISTS users(username TEXT,password TEXT)")
        cur.execute("SELECT * FROM users WHERE username=? AND password=?", (user,pwd))

        data = cur.fetchone()
        conn.close()

        if data:
            return redirect("/dashboard")

    return render_template("login.html")


@app.route("/signup", methods=["GET","POST"])
def signup():

    if request.method == "POST":

        user = request.form["username"]
        pwd = request.form["password"]

        conn = sqlite3.connect(config.DATABASE)
        cur = conn.cursor()

        cur.execute("INSERT INTO users VALUES (?,?)",(user,pwd))

        conn.commit()
        conn.close()

        return redirect("/")

    return render_template("signup.html")


@app.route("/dashboard", methods=["GET","POST"])
def dashboard():

    if request.method == "POST":

        qfile = request.files["questionnaire"]
        rfile = request.files["reference"]

        if qfile:
            qfile.save(os.path.join(config.UPLOAD_FOLDER,qfile.filename))

        if rfile:
            rfile.save(os.path.join(config.REFERENCE_FOLDER,rfile.filename))

        return redirect("/generate")

    return render_template("dashboard.html")


@app.route("/generate")
def generate():

    files = os.listdir(config.UPLOAD_FOLDER)

    if not files:
        return "No questionnaire uploaded"

    questionnaire = files[0]

    with open(os.path.join(config.UPLOAD_FOLDER,questionnaire),"r",encoding="utf-8") as f:
        questions = f.readlines()

    references = get_reference_text()

    results = []

    for q in questions:

        q = q.strip()

        answer = generate_answer(q,references)

        results.append({
            "question": q,
            "answer": answer,
            "citation": "Reference Documents"
        })

    return render_template("results.html",results=results)


@app.route("/export")
def export():

    files = os.listdir(config.UPLOAD_FOLDER)

    questionnaire = files[0]

    with open(os.path.join(config.UPLOAD_FOLDER,questionnaire),"r",encoding="utf-8") as f:
        questions = f.readlines()

    references = get_reference_text()

    doc = Document()

    for q in questions:

        q = q.strip()

        answer = generate_answer(q,references)

        doc.add_heading("Question",level=2)
        doc.add_paragraph(q)

        doc.add_heading("Answer",level=3)
        doc.add_paragraph(answer)

        doc.add_paragraph("Citation: Reference Documents")

    file_path = os.path.join(config.EXPORT_FOLDER,"output.docx")

    doc.save(file_path)

    return send_file(file_path,as_attachment=True)


if __name__ == "__main__":
    app.run(debug=True)