import os
import io
from flask import Flask, render_template, request, send_file, jsonify
from flask_sqlalchemy import SQLAlchemy
import pdfplumber
from docx import Document

app = Flask(__name__)

# Baza podataka u root folderu
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'pdf_pro.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Model baze
class History(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(100))
    format = db.Column(db.String(10))
    pages = db.Column(db.Integer)

# Kreiranje baze
with app.app_context():
    db.create_all()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/stats')
def get_stats():
    try:
        h = History.query.order_by(History.id.desc()).limit(5).all()
        total = db.session.query(db.func.sum(History.pages)).scalar() or 0
        return jsonify({
            "total_pages": total, 
            "history": [{"name": i.filename, "fmt": i.format} for i in h]
        })
    except:
        return jsonify({"total_pages": 0, "history": []})

@app.route('/api/export', methods=['POST'])
def export_file():
    if 'file' not in request.files: return "Greška", 400
    file = request.files['file']
    fmt = request.form.get('format', 'txt')
    text_content = ""
    
    try:
        with pdfplumber.open(file) as pdf:
            for page in pdf.pages:
                t = page.extract_text(x_tolerance=2)
                if t: text_content += t + "\n\n"
            num_pages = len(pdf.pages)
        
        # Upis u bazu
        entry = History(filename=file.filename, format=fmt, pages=num_pages)
        db.session.add(entry)
        db.session.commit()

        output = io.BytesIO()
        if fmt == 'docx':
            doc = Document()
            doc.add_paragraph(text_content if text_content else "Prazan PDF ili slika.")
            doc.save(output)
            mtype = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            name = f"{file.filename.split('.')[0]}.docx"
        else:
            output.write(text_content.encode('utf-8'))
            mtype = "text/plain"
            name = f"{file.filename.split('.')[0]}.txt"
        
        output.seek(0)
        return send_file(output, as_attachment=True, download_name=name, mimetype=mtype)
    except Exception as e:
        return str(e), 500

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 1010))
    app.run(host='0.0.0.0', port=port)