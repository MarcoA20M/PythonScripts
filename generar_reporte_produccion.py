from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from datetime import date
import os

from excel_filler import ExcelFiller

app = Flask(__name__)
CORS(app)

TEMPLATE_FILE = 'plantilla_reporte.xlsx' 
OUTPUT_DIR = 'generated_reports' 

if not os.path.exists(OUTPUT_DIR):
    os.makedirs(OUTPUT_DIR)

@app.route('/generate-report', methods=['POST'])
def generate_report():
    if not request.is_json:
        return jsonify({"error": "La petición debe ser de tipo JSON"}), 400

    data = request.get_json()
    cargas_madre = data.get('cargas', [])

    if not cargas_madre:
        return jsonify({"error": "No se proporcionaron datos de 'cargas' en la petición"}), 400

    cargas_para_filler = cargas_madre 

    fecha_actual_str = date.today().strftime("%Y-%m-%d")
    output_filename = os.path.join(OUTPUT_DIR, f"Reporte_Vinilicas_{fecha_actual_str}.xlsx")

    try:
        filler = ExcelFiller(TEMPLATE_FILE, sheet_name="Hoja1")
        success = filler.fill_and_export(cargas_para_filler, output_filename)

        if success:
            return send_file(output_filename, 
                             as_attachment=True, 
                             download_name=f"Reporte_Vinilicas_{fecha_actual_str}.xlsx", 
                             mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        else:
            return jsonify({"error": "Fallo al generar el reporte. Revisa los logs del servidor Python."}), 500

    except FileNotFoundError:
        return jsonify({"error": f"Error del servidor: La plantilla de Excel '{TEMPLATE_FILE}' no se encontró."}), 500
    except Exception as e:
        print(f"Error inesperado al generar el reporte: {e}")
        return jsonify({"error": f"Ocurrió un error interno del servidor: {str(e)}"}), 500

if __name__ == '__main__':
    puerto = 8080
    print(f"Servidor Flask ejecutándose en http://127.0.0.1:{puerto}/")
    print(f"Esperando peticiones POST en /generate-report")
    app.run(debug=True, host='0.0.0.0', port=puerto)
