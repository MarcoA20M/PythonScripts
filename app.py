from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from datetime import datetime
import os
import traceback

from excel_filler import ExcelFiller

app = Flask(__name__)
CORS(app)

# Configuración
# Asegúrate de que esta ruta sea correcta para tu archivo de plantilla
TEMPLATE_PATH = os.path.abspath("Plantilla nueva.xlsx")
OUTPUT_FOLDER = os.path.abspath("generated_reports")

# Crear directorio si no existe
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

@app.route('/generate-report', methods=['POST'])
def generate_report():
    try:
        if not request.is_json:
            return jsonify({"error": "La petición debe ser JSON"}), 400

        data = request.get_json()
        cargas_vinilicas = data.get('cargas_vinilicas', [])
        cargas_esmaltes = data.get('cargas_esmaltes', [])
        
        # Generar nombre de archivo único
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        output_filename = os.path.join(OUTPUT_FOLDER, f"Reporte_Produccion_{timestamp}.xlsx")

        # Procesar con ExcelFiller
        excel_filler = ExcelFiller(TEMPLATE_PATH)
        
        if not excel_filler.fill_and_export(cargas_vinilicas, cargas_esmaltes, output_filename):
            return jsonify({"error": "Error al generar el reporte"}), 500

        print(f"\n[Flask] Enviando archivo generado: {output_filename}")
        
        return send_file(
            output_filename,
            as_attachment=True,
            download_name=f"Reporte_Produccion_{timestamp}.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    except Exception as e:
        print(f"\n[Flask] ERROR: {str(e)}")
        traceback.print_exc()
        return jsonify({"error": f"Error interno: {str(e)}"}), 500

if __name__ == '__main__':
    print("\n=== Servidor de Generación de Reportes ===")
    print(f"Plantilla: {TEMPLATE_PATH}")
    print(f"Salida: {OUTPUT_FOLDER}")
    print("Servidor listo en http://localhost:5000\n")
    app.run(host="0.0.0.0", port=5000, debug=True)