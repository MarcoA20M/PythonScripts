# Importa los módulos necesarios
from flask import Flask, jsonify, request
from flask_cors import CORS
import pandas as pd
import os
import json
import requests  # Para hacer solicitudes HTTP a Spring Boot
from datetime import datetime, timedelta # Para calcular la fecha de "en proceso"

# Inicializa la aplicación Flask
app = Flask(__name__)

# Configura CORS para permitir solicitudes desde el frontend
# Asegúrate de que 'http://localhost:8080' sea el puerto donde se ejecuta tu frontend
CORS(app, resources={r"/*": {"origins": "http://localhost:8080"}}) 

# Define los umbrales para los días de alcance (constantes)
MIN_DIAS_ALCANCE = 20
MAX_DIAS_ALCANCE = 45

# --- NUEVA FUNCIÓN PARA OBTENER Y FILTRAR CARGAS RECIENTES DESDE SPRING BOOT ---
def obtener_codigos_cargas_recientes():
    """
    Obtiene todas las cargas de Spring Boot y filtra aquellas registradas en los últimos 2 días.
    Devuelve un conjunto de códigos de pintura que tienen una carga 'en proceso'.
    """
    # URL del endpoint existente de Spring Boot para obtener todas las cargas
    spring_boot_url = "http://localhost:8080/api/cargas/vinilicas"
    
    # Define el umbral de tiempo para considerar una carga 'en proceso' (últimos 2 días)
    fecha_limite = datetime.now() - timedelta(days=2)
    
    codigos_en_proceso = set() # Usamos un set para evitar duplicados y para búsquedas eficientes

    try:
        response = requests.get(spring_boot_url)
        response.raise_for_status() # Lanza un error para códigos de estado HTTP erróneos (4xx o 5xx)
        
        cargas_data = response.json()
        
        for carga in cargas_data:
            # Asegúrate de que el campo 'fecha' en Spring Boot se serialice como string (ISO 8601)
            # y que 'codigoPintura' exista en la carga
            if 'fecha' in carga and 'codigoPintura' in carga:
                try:
                    # Convierte la fecha de la carga a un objeto datetime para comparar
                    fecha_carga = datetime.fromisoformat(carga['fecha'])
                    
                    if fecha_carga > fecha_limite:
                        codigos_en_proceso.add(carga['codigoPintura'])
                except ValueError as e:
                    print(f"Error al parsear la fecha '{carga['fecha']}': {e}")
            
        return codigos_en_proceso
    except requests.exceptions.RequestException as e:
        print(f"Error al consultar el backend de Spring Boot en {spring_boot_url}: {e}")
        # Si hay un error, asumimos que no hay cargas en proceso para evitar bloquear la app
        return set()

# --- RUTA PRINCIPAL DE RECOMENDACIÓN ---
@app.route('/recomendar', methods=['POST'])
def recomendar():
    if 'file' not in request.files:
        return jsonify({"error": "No se encontró el archivo en la solicitud. Asegúrate de que el campo se llame 'file'."}), 400
    
    file = request.files['file']

    if file.filename == '':
        return jsonify({"error": "No se seleccionó ningún archivo."}), 400

    if file:
        temp_dir = "/tmp" 
        if not os.path.exists(temp_dir):
            os.makedirs(temp_dir)
            
        filepath = os.path.join(temp_dir, file.filename)
        file.save(filepath)

        try:
            df = pd.read_excel(filepath)

            columnas_esperadas_excel = {
                'Articulo': 'Producto', 
                'Salidas': 'Salidas',
                'Alcance en Dias': 'Alcances en Dia'
            }
            
            missing_columns = [col for col in columnas_esperadas_excel.keys() if col not in df.columns]
            if missing_columns:
                return jsonify({"error": f"Las siguientes columnas esperadas no se encontraron en el archivo Excel: {', '.join(missing_columns)}. Por favor, asegúrate de que el archivo contiene 'Articulo', 'Salidas' y 'Alcance en Dias'. Columnas encontradas en el archivo: {list(df.columns)}"}), 400

            df_filtrado = df[list(columnas_esperadas_excel.keys())].copy()
            df_filtrado.rename(columns=columnas_esperadas_excel, inplace=True)
            df_filtrado.dropna(subset=['Alcances en Dia'], inplace=True)
            df_filtrado['Alcances en Dia'] = pd.to_numeric(df_filtrado['Alcances en Dia'], errors='coerce')
            df_filtrado.dropna(subset=['Alcances en Dia'], inplace=True)
            df_filtrado['Salidas'] = pd.to_numeric(df_filtrado['Salidas'], errors='coerce').fillna(0)

            warnings = []
            salidas_validas = df_filtrado[df_filtrado['Salidas'] > 0]['Salidas']
            
            if not salidas_validas.empty:
                salidas_umbral_alta = salidas_validas.quantile(0.75) 
                salidas_umbral_baja = salidas_validas.quantile(0.25)
                df_filtrado['Tipo de Rotacion'] = 'Media'
                df_filtrado.loc[df_filtrado['Salidas'] >= salidas_umbral_alta, 'Tipo de Rotacion'] = 'Alta'
                df_filtrado.loc[df_filtrado['Salidas'] <= salidas_umbral_baja, 'Tipo de Rotacion'] = 'Baja'
            else:
                df_filtrado['Tipo de Rotacion'] = 'Baja'

            # Identifica los productos CRÍTICOS (con menos de MIN_DIAS_ALCANCE días de alcance)
            productos_criticos = df_filtrado[df_filtrado['Alcances en Dia'] < MIN_DIAS_ALCANCE].copy()
            productos_criticos.sort_values(by='Alcances en Dia', inplace=True)
            
            # --- INTEGRACIÓN DE LÓGICA DE CARGAS EN PROCESO ---
            # 1. Obtener los códigos de las cargas recientes desde Spring Boot
            codigos_cargas_recientes = obtener_codigos_cargas_recientes()
            
            # 2. Clasificar los productos críticos
            criticos_sin_carga = []
            criticos_con_carga = []

            for _, row in productos_criticos.iterrows():
                # Verifica si el código de este producto crítico está en la lista de cargas recientes
                if row['Producto'] in codigos_cargas_recientes:
                    criticos_con_carga.append(row.to_dict())
                else:
                    criticos_sin_carga.append(row.to_dict())
            
            # También reclasificamos las sugerencias críticas de alta rotación
            # Ahora solo incluirán productos de alta rotación que NO tienen una carga en proceso.
            sugerencias_criticas_alta_rotacion = [
                item for item in criticos_sin_carga 
                if item['Tipo de Rotacion'] == 'Alta'
            ]

            # Identifica los productos con INVENTARIO EXCEDENTE (más de MAX_DIAS_ALCANCE días)
            productos_excedente = df_filtrado[df_filtrado['Alcances en Dia'] > MAX_DIAS_ALCANCE].copy()
            productos_excedente.sort_values(by='Alcances en Dia', ascending=False, inplace=True)

            resultados = {
                "mensaje": "Análisis completado exitosamente.",
                "warnings": warnings,
                "productos_criticos_sin_carga": criticos_sin_carga,
                "productos_criticos_con_carga": criticos_con_carga,
                "productos_excedente": productos_excedente.to_dict('records'),
                "sugerencias_criticas_alta_rotacion": sugerencias_criticas_alta_rotacion # Esta lista ya solo tiene los "sin carga"
            }
            return jsonify(resultados)

        except Exception as e:
            # Mensaje de error más informativo si el backend de Spring Boot no está disponible
            error_msg = f"Error al procesar el archivo Excel: {str(e)}. "
            if "ConnectionRefusedError" in str(e) or "Max retries exceeded with url" in str(e):
                error_msg += "Parece que el backend de Spring Boot (http://localhost:8080) no está corriendo o es inaccesible. Asegúrate de que tu aplicación Java esté funcionando."
            else:
                error_msg += "Por favor, verifique el formato del archivo y los nombres de las columnas (Articulo, Salidas, Alcance en Dias)."
            return jsonify({"error": error_msg}), 500
        finally:
            if os.path.exists(filepath):
                os.remove(filepath)
    
    return jsonify({"error": "Solicitud no válida o archivo no proporcionado."}), 400

if __name__ == '__main__':
    if not os.path.exists("/tmp"):
        os.makedirs("/tmp")
    app.run(port=5001, debug=True)
