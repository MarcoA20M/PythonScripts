import os
import fitz # PyMuPDF
import tempfile
from typing import List
import json
from flask import Flask, request, send_file
from flask_cors import CORS

app = Flask(__name__)
CORS(app) # Permite llamadas desde cualquier origen (CORS)

def highlight_pdf_with_rondas_folios(
    pdf_path: str,
    search_texts: List[str],
    cargas: List[dict],
    num_casillas_extra: int = 14,
) -> str:
    doc = fitz.open(pdf_path)

    temp_output_fd, temp_output_path = tempfile.mkstemp(suffix=".pdf")
    os.close(temp_output_fd)

    # Mapeo folio -> info con ronda, máquina y operario (asegurando 'operario' está presente)
    folio_to_info_map = {
        str(carga.get("folio", "")).strip().upper(): {
            "ronda": carga.get("ronda", 1),
            "maquina": carga.get("maquina", "N/A"),
            "operario": carga.get("operario", "N/A") # Aseguramos que el operario se mapea aquí
        }
        for carga in cargas if carga.get("folio") is not None
    }

    folios_ids_from_cargas = list(folio_to_info_map.keys())
    search_flags = fitz.TEXT_PRESERVE_LIGATURES

    # Constantes para la posición de las anotaciones
    X_OFFSET_ANNOTATIONS = 0
    Y_OFFSET_ABOVE_DEPT = -13 # Para ronda sobre "Departamento"
    X_OFFSET_RIGHT_OF_LABEL = 5 # Para "Operador:" y "Equipo:"
    ANNOTATION_WIDTH = 200
    ANNOTATION_HEIGHT = 15

    for page_idx, page in enumerate(doc):
        # 1. Encontrar todos los folios presentes en esta página con sus rectángulos
        all_folios_rects_on_page = []
        for folio_id in folios_ids_from_cargas:
            instances = page.search_for(folio_id, flags=search_flags)
            for inst in instances:
                all_folios_rects_on_page.append({'folio_id': folio_id, 'rect': inst})

        # Helper para encontrar el folio más cercano a una posición dada
        def find_closest_folio_data(target_rect):
            """
            Busca el folio en la página que esté más cerca del rectángulo objetivo.
            Retorna los datos completos del folio si se encuentra uno, de lo contrario None.
            """
            if not all_folios_rects_on_page:
                return None

            closest_folio_data = None
            min_distance = float('inf')

            # Centro del rectángulo objetivo
            target_center_x = target_rect.x0 + target_rect.width / 2
            target_center_y = target_rect.y0 + target_rect.height / 2

            for folio_entry in all_folios_rects_on_page:
                folio_rect = folio_entry['rect']
                folio_center_x = folio_rect.x0 + folio_rect.width / 2
                folio_center_y = folio_rect.y0 + folio_rect.height / 2

                # Distancia euclidiana entre los centros de los rectángulos
                distance = ((target_center_x - folio_center_x)**2 + (target_center_y - folio_center_y)**2)**0.5
                
                if distance < min_distance:
                    min_distance = distance
                    closest_folio_data = folio_to_info_map[folio_entry['folio_id']]
            return closest_folio_data

        # --- Anotación para "Departamento" (Ronda) ---
        dept_instances = page.search_for("Departamento", flags=search_flags)
        for dept_rect in dept_instances:
            # Encuentra el folio más cercano para determinar la ronda
            relevant_folio_data = find_closest_folio_data(dept_rect)
            if relevant_folio_data:
                ronda_text = f"Ronda {relevant_folio_data['ronda']}"
                text_rect = fitz.Rect(
                    dept_rect.x0 + X_OFFSET_ANNOTATIONS,
                    dept_rect.y0 + Y_OFFSET_ABOVE_DEPT,
                    dept_rect.x0 + X_OFFSET_ANNOTATIONS + ANNOTATION_WIDTH,
                    dept_rect.y0 + Y_OFFSET_ABOVE_DEPT + ANNOTATION_HEIGHT
                )
                annot = page.add_freetext_annot(
                    text_rect,
                    ronda_text,
                    fontsize=10,
                    fontname="helvB",
                    text_color=(0, 0, 0),
                    fill_color=None,
                    align=0
                )
                annot.update()

        # --- Anotación para "Operador:" (Nombre del Operador) ---
        operador_instances = page.search_for("Operador:", flags=search_flags)
        for operador_rect in operador_instances:
            # Encuentra el folio más cercano para determinar el operario
            relevant_folio_data = find_closest_folio_data(operador_rect)
            if relevant_folio_data:
                operario_text = f"{relevant_folio_data['operario']}"
                text_rect = fitz.Rect(
                    operador_rect.x1 + X_OFFSET_RIGHT_OF_LABEL, # Justo a la derecha de "Operador:"
                    operador_rect.y0,
                    operador_rect.x1 + X_OFFSET_RIGHT_OF_LABEL + ANNOTATION_WIDTH,
                    operador_rect.y0 + ANNOTATION_HEIGHT
                )
                annot = page.add_freetext_annot(
                    text_rect,
                    operario_text,
                    fontsize=10,
                    fontname="helvB",
                    text_color=(0, 0, 0),
                    fill_color=None,
                    align=0
                )
                annot.update()

        # --- Anotación para "Equipo:" (Máquina) ---
        equipo_instances = page.search_for("Equipo:", flags=search_flags)
        for equipo_rect in equipo_instances:
            # Encuentra el folio más cercano para determinar la máquina
            relevant_folio_data = find_closest_folio_data(equipo_rect)
            if relevant_folio_data:
                maquina_text = f"{relevant_folio_data['maquina']}"
                text_rect = fitz.Rect(
                    equipo_rect.x1 + X_OFFSET_RIGHT_OF_LABEL, # Justo a la derecha de "Equipo:"
                    equipo_rect.y0,
                    equipo_rect.x1 + X_OFFSET_RIGHT_OF_LABEL + ANNOTATION_WIDTH,
                    equipo_rect.y0 + ANNOTATION_HEIGHT
                )
                annot = page.add_freetext_annot(
                    text_rect,
                    maquina_text,
                    fontsize=10,
                    fontname="helvB",
                    text_color=(0, 0, 0),
                    fill_color=None,
                    align=0
                )
                annot.update()

        # --- Resaltado de casillas extra ---
        for search_text in search_texts:
            text_instances = page.search_for(search_text, flags=search_flags)
            if text_instances:
                last_instance = text_instances[-1]
                estimated_char_width = last_instance.width / len(search_text) if search_text else 10
                estimated_width_per_casilla = 15 if estimated_char_width < 5 else estimated_char_width * 3
                extra_width = estimated_width_per_casilla * num_casillas_extra
                
                extended_rect = fitz.Rect(
                    last_instance.x0, last_instance.y0,
                    last_instance.x1 + extra_width, last_instance.y1
                )
                highlight = page.add_highlight_annot(extended_rect)
                highlight.set_colors(stroke=(0.7, 0.7, 0.7))
                highlight.update()

    doc.save(temp_output_path)
    doc.close()
    return temp_output_path


@app.route("/procesar_pdf", methods=["POST"])
def procesar_pdf():
    if "file" not in request.files:
        return "No se subió ningún archivo", 400

    cargas_data = request.form.get("cargas", "[]")
    try:
        cargas = json.loads(cargas_data)
    except json.JSONDecodeError:
        print(f"Error decodificando 'cargas_data': {cargas_data}")
        return "Formato de 'cargas' inválido", 400

    file = request.files["file"]

    input_fd, input_path = tempfile.mkstemp(suffix=".pdf")
    os.close(input_fd)
    file.save(input_path)

    # Términos de búsqueda para resaltar casillas (sin cambios)
    search_terms = [
        "ADT20", "CCP15", "ABL10", "AMP10", "ECE22", "CCA20",
        "ADG10", "TRX40", "PRB20", "RRN20", "SCH10", "SME10",
        "PRS10", "RCU10", "ATT40", "ADC30", "TRX20", "STO10",
        "RTP10", "SAR10", "TTI06", "ADC10", "PRB10", "MOW10",
        "AFW10", "EAA10", "ECN20", "CCP10", "CEE20", "ADN11"
    ]

    output_path = highlight_pdf_with_rondas_folios(
        input_path,
        search_terms,
        cargas
    )

    response = send_file(
        output_path,
        as_attachment=True,
        download_name=f"resultado_rondas_y_folios.pdf",
        mimetype="application/pdf"
    )

    @response.call_on_close
    def cleanup():
        try:
            os.remove(input_path)
            os.remove(output_path)
        except OSError as e:
            print(f"Error durante la limpieza de archivos temporales: {e}")

    return response

if __name__ == "__main__":
    app.run(debug=True, port=5003)
