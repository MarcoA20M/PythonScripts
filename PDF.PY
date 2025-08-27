from flask import Flask, request, send_file
from flask_cors import CORS
import fitz  # PyMuPDF
import tempfile
from typing import List
import json

app = Flask(__name__)
CORS(app)  # Permite llamadas desde cualquier origen (CORS)

def highlight_last_instance_per_page(
    pdf_path: str, 
    search_texts: List[str], 
    num_casillas_extra: int = 14,
    ronda: int = 1  # Nuevo parámetro para la ronda
) -> str:
    """
    Resalta la última instancia de cada texto por página en el PDF.
    Añade información de la ronda arriba de cada "Departamento" encontrado.
    Devuelve la ruta del PDF generado.
    """
    doc = fitz.open(pdf_path)
    output_path = pdf_path.replace(".pdf", "_resaltado.pdf")

    # Añadir información de la ronda en cada "Departamento"
    if len(doc) > 0:
        first_page = doc[0]

        # Buscar todas las posiciones de "Departamento"
        dept_instances = first_page.search_for("Departamento", flags=fitz.TEXT_PRESERVE_LIGATURES)
        if dept_instances:
            for dept_rect in dept_instances:
                # Posicionar arriba de cada "Departamento"
                rect = fitz.Rect(dept_rect.x0, dept_rect.y0 - 14, dept_rect.x1, dept_rect.y0)
                # Crear texto de ronda SIN fondo blanco
                annot = first_page.add_freetext_annot(
                    rect,
                    f"Ronda {ronda}",
                    fontsize=12,
                    fontname="helv",
                    text_color=(0, 0, 0),
                    fill_color=None,  # Sin recuadro
                    align=1
                )
                annot.update()
        else:
            # Posición por defecto si no se encuentra
            rect = fitz.Rect(400, 20, 580, 40)
            annot = first_page.add_freetext_annot(
                rect,
                f"Ronda {ronda}",
                fontsize=12,
                fontname="helv",
                text_color=(0, 0, 0),
                fill_color=None,
                align=1
            )
            annot.update()

    # Resaltar las últimas instancias de los textos buscados
    for search_text in search_texts:
        for page in doc:
            text_instances = page.search_for(search_text, flags=fitz.TEXT_PRESERVE_LIGATURES)
            if text_instances:
                last_instance = text_instances[-1]
                estimated_char_width = last_instance.width / len(search_text) if search_text else 10
                estimated_width_per_casilla = 15 if estimated_char_width < 5 else estimated_char_width * 3
                extra_width = estimated_width_per_casilla * num_casillas_extra
                extended_rect = fitz.Rect(
                    last_instance.x0, last_instance.y0, last_instance.x1 + extra_width, last_instance.y1
                )
                highlight = page.add_highlight_annot(extended_rect)
                highlight.set_colors(stroke=(0.7, 0.7, 0.7))  # gris
                highlight.update()

    doc.save(output_path)
    doc.close()
    return output_path

@app.route("/procesar_pdf", methods=["POST"])
def procesar_pdf():
    """
    Endpoint para recibir PDF y devolverlo resaltado con información de ronda.
    """
    if "file" not in request.files:
        return "No se subió ningún archivo", 400

    # Obtener información de cargas (folios y rondas)
    cargas_data = request.form.get("cargas", "[]")
    try:
        cargas = json.loads(cargas_data)
    except json.JSONDecodeError:
        cargas = []

    # Determinar la ronda (usamos la primera si hay múltiples)
    ronda = 1  # valor por defecto
    if cargas:
        ronda = cargas[0].get("ronda", 1)

    file = request.files["file"]

    # Guardar temporalmente el PDF subido
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        file.save(tmp.name)
        output_path = highlight_last_instance_per_page(
            tmp.name, 
            ["ADT20", "CCP15", "ABL10", "AMP10", "ECE22", "CCA20"],
            ronda=ronda  # Pasar la ronda a la función
        )

    # Devolver el PDF resaltado
    return send_file(
        output_path, 
        as_attachment=True, 
        download_name=f"resultado_ronda_{ronda}.pdf",  # Incluir ronda en el nombre
        mimetype="application/pdf"
    )

if __name__ == "__main__":
    app.run(debug=True, port=5003)     