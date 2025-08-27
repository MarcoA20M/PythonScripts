from flask import Flask, request, send_file, jsonify
from flask_cors import CORS
from openpyxl import load_workbook
import io
from datetime import datetime
import os
import uuid

app = Flask(__name__)
CORS(app)

@app.route('/obtener-folio', methods=['GET'])
def obtener_folio():
    """Genera un folio único y lo devuelve como JSON."""
    try:
        nuevo_folio = str(uuid.uuid4()).upper()
        return jsonify({"folio": nuevo_folio})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/generate-identificadores', methods=['POST'])
def generate_identificadores():
    try:
        if not request.is_json:
            return jsonify({"error": "El contenido debe ser JSON"}), 400
        
        data = request.get_json()
        
        if 'identificadores' not in data or not isinstance(data['identificadores'], list):
            return jsonify({"error": "Se requiere un array 'identificadores'"}), 400
        
        excel_path = os.path.join(os.path.dirname(__file__), 'prueba.xlsx')
        if not os.path.exists(excel_path):
            return jsonify({"error": "Plantilla de Excel no encontrada."}), 404

        wb = load_workbook(excel_path)
        ws = wb['Hoja1']
        
        if 'folio' in data['identificadores'][0]:
            ws['B8'] = data['identificadores'][0]['folio']
            
        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        
        return send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=f'Reporte_{datetime.now().strftime("%Y%m%d_%H%M")}.xlsx'
        )
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(port=5000, debug=True)