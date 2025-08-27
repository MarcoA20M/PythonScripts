import openpyxl
import traceback
import os
from datetime import datetime

class ExcelFiller:
    MAQUINAS_VALIDAS = ["VI-101", "VI-102", "VI-103", "VI-104",
                        "VI-105", "VI-106", "VI-107", "VI-108"]
    
    RONDA_START_ROWS = {
        "1": 5,
        "2": 15,
        "3": 21,
        "4": 26
    }
    
    def __init__(self, template_path):
        self.template_path = template_path
        self.vinilicas_column_mapping = {
            'folio': 'C', 'carga': 'D', 'litros': 'E', 'dispersor': 'F',
            'medios': 'H', 'litros_envase': 'J', 'galones': 'L', 'cubetas': 'R'
        }
        self.esmaltes_column_mapping = {
            'folio': 'B', 'carga': 'D', 'tipo': 'E', 'litros': 'F'
        }
        self.esmaltes_envasado_column_mapping = {
            'medios': 'K', 'litros_envase': 'M', 'galones': 'O', 'cubetas': 'Q'
        }
        self.trazabilidad_start_row = 9
        self.consecutivo = 1

    def validate_dispersor(self, dispersor):
        if not dispersor:
            return 'VI-101'
        dispersor = dispersor.strip().upper()
        if dispersor not in self.MAQUINAS_VALIDAS:
            return 'VI-101'
        return dispersor

    def fill_vinilicas_and_trazabilidad_sheet(self, ws_vinilicas, ws_trazabilidad, cargas_vinilicas):
        """Llena la hoja de Vinílicas y la de Trazabilidad con los datos proporcionados."""
        try:
            ws_vinilicas['H2'] = datetime.now()
            print("[ExcelFiller] Llenando hoja de Vinílicas...")

            cargas_validas = [c for c in cargas_vinilicas if c is not None]
            if not cargas_validas:
                print("[ExcelFiller] No hay cargas de vinílicas para procesar.")
                return

            cargas_por_ronda = {}
            for carga in cargas_validas:
                ronda = str(carga.get('rondaAsignada', '1'))
                if ronda not in cargas_por_ronda:
                    cargas_por_ronda[ronda] = []
                cargas_por_ronda[ronda].append(carga)
            
            fecha_codigo = datetime.now().strftime("%y%m%d")
            
            vinilicas_trazabilidad_index = 0
            
            for ronda, cargas_en_ronda in cargas_por_ronda.items():
                if ronda not in self.RONDA_START_ROWS:
                    continue
                
                start_row = self.RONDA_START_ROWS[ronda]
                
                for i, carga in enumerate(cargas_en_ronda):
                    row = start_row + i
                    folio_tina = f"{fecha_codigo}{self.consecutivo:02d}"
                    ws_vinilicas[f"G{row}"] = folio_tina
                    self.consecutivo += 1

                    datos = {
                        'folio': str(carga.get('folio', '')).strip(),
                        'carga': str(carga.get('codigoPintura', '')).strip(),
                        'litros': float(carga.get('litrosAsignados', 0)),
                        'dispersor': self.validate_dispersor(
                            carga.get('dispersor') or carga.get('maquinaAsignada')
                        ),
                        'medios': carga.get('medios', 0),
                        'litros_envase': carga.get('litros_envase', 0),
                        'galones': carga.get('galones', 0),
                        'cubetas': carga.get('cubetas', 0)
                    }

                    for campo, col in self.vinilicas_column_mapping.items():
                        valor = datos.get(campo)
                        if valor not in [None, 0]:
                            ws_vinilicas[f"{col}{row}"] = valor
                    
                    row_trazabilidad_vinilicas = self.trazabilidad_start_row + vinilicas_trazabilidad_index
                    ws_trazabilidad[f'C{row_trazabilidad_vinilicas}'] = datos['folio']
                    ws_trazabilidad[f'D{row_trazabilidad_vinilicas}'] = datos['carga']
                    vinilicas_trazabilidad_index += 1
            
            print("[ExcelFiller] Hoja de Vinílicas y Trazabilidad llenadas correctamente.")
        except Exception as e:
            print(f"[ExcelFiller] ERROR al llenar hojas de Vinílicas y Trazabilidad: {e}")
            traceback.print_exc()
            raise

    def fill_esmaltes_sheet(self, ws_esmaltes, ws_trazabilidad, cargas_esmaltes):
        """Llena la hoja de Esmaltes y la de Trazabilidad con los datos proporcionados."""
        try:
            print("[ExcelFiller] Llenando hoja de Esmaltes...")
            if not cargas_esmaltes:
                print("[ExcelFiller] No hay cargas de esmaltes para procesar.")
                return

            fecha_codigo = datetime.now().strftime("%y%m%d")
            start_row = 5
            esmaltes_trazabilidad_index = 0
            
            for i, carga in enumerate(cargas_esmaltes):
                row = start_row + i

                # Generar folio de tina para esmaltes
                folio_tina = f"{fecha_codigo}{self.consecutivo:02d}"
                ws_esmaltes[f'G{row}'] = folio_tina
                self.consecutivo += 1
                
                # Combinar asignaciones
                asignado_molienda = carga.get('asignadoMolienda', '')
                asignado_terminado = carga.get('asignadoTerminado', '')
                
                asignacion_final = ""
                if asignado_molienda and asignado_terminado:
                    asignacion_final = f"{asignado_molienda} / {asignado_terminado}"
                elif asignado_molienda:
                    asignacion_final = asignado_molienda
                elif asignado_terminado:
                    asignacion_final = asignado_terminado

                # Escribir datos de la carga
                ws_esmaltes[f'C{row}'] = carga.get('folio', '')
                ws_esmaltes[f'D{row}'] = carga.get('codigoPintura', '')
                
                # Litros totales en la columna E
                total_litros = carga.get('totalLitros', 0)
                if total_litros != 0:
                    ws_esmaltes[f'E{row}'] = total_litros
                
                # Asignación de envasado en la columna F
                ws_esmaltes[f'F{row}'] = asignacion_final

                # Escribir datos de envasado
                datos_envasado = {
                    'medios': carga.get('medios', 0),
                    'litros_envase': carga.get('litros_envase', 0),
                    'galones': carga.get('galones', 0),
                    'cubetas': carga.get('cubetas', 0)
                }

                esmaltes_envasado_mapping_ajustado = {
                    'medios': 'K', 'litros_envase': 'N', 'galones': 'O', 'cubetas': 'Q'
                }

                for campo, col in esmaltes_envasado_mapping_ajustado.items():
                    valor = datos_envasado.get(campo)
                    if valor not in [None, 0]:
                        ws_esmaltes[f"{col}{row}"] = valor

                # Lógica para la hoja de Trazabilidad
                row_trazabilidad_esmaltes = self.trazabilidad_start_row + esmaltes_trazabilidad_index
                ws_trazabilidad[f'T{row_trazabilidad_esmaltes}'] = carga.get('folio', '')
                ws_trazabilidad[f'U{row_trazabilidad_esmaltes}'] = carga.get('codigoPintura', '')
                esmaltes_trazabilidad_index += 1

            print("[ExcelFiller] Hoja de Esmaltes y Trazabilidad llenadas correctamente.")
        except Exception as e:
            print(f"[ExcelFiller] ERROR al llenar hoja de Esmaltes: {e}")
            traceback.print_exc()
            raise
    
    def fill_and_export(self, cargas_vinilicas, cargas_esmaltes, output_path):
        """
        Método principal que recibe y llena todas las hojas de cálculo.
        """
        try:
            print(f"\n[ExcelFiller] Iniciando proceso con plantilla: {self.template_path}")
            
            if not os.path.exists(self.template_path):
                raise FileNotFoundError(f"Archivo plantilla no encontrado: {self.template_path}")

            wb = openpyxl.load_workbook(self.template_path)
            
            self.consecutivo = 1 
            
            if 'Vinílicas' in wb.sheetnames and 'Trazabilidad' in wb.sheetnames:
                ws_vinilicas = wb['Vinílicas']
                ws_trazabilidad = wb['Trazabilidad']
                self.fill_vinilicas_and_trazabilidad_sheet(ws_vinilicas, ws_trazabilidad, cargas_vinilicas)
            else:
                print("¡ADVERTENCIA! Hoja 'Vinílicas' o 'Trazabilidad' no encontrada. Se saltará el llenado de ambas.")

            if 'Esmaltes' in wb.sheetnames and 'Trazabilidad' in wb.sheetnames:
                ws_esmaltes = wb['Esmaltes']
                ws_trazabilidad = wb['Trazabilidad']
                self.fill_esmaltes_sheet(ws_esmaltes, ws_trazabilidad, cargas_esmaltes)
            else:
                print("¡ADVERTENCIA! Hoja 'Esmaltes' o 'Trazabilidad' no encontrada. Se saltará el llenado.")
            
            print("El llenado de la hoja de Etiquetas se realizará automáticamente con las fórmulas de la plantilla.")
            
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            wb.save(output_path)
            print(f"\nArchivo guardado correctamente en: {output_path}")
            return True

        except Exception as e:
            print(f"\n[ExcelFiller] ERROR: {str(e)}")
            traceback.print_exc()
            return False