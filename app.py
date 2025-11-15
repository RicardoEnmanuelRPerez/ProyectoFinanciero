import datetime
import urllib
import logging
from flask import Flask, render_template, request, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.sql import func # Para usar SUM, AVG, etc.

# Configurar logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# --- Configuración Inicial ---
app = Flask(__name__)

# --- Configuración de la Base de Datos (SQL SERVER) ---
# !!! MODIFICA ESTOS VALORES !!!ODBC Driver 17 for SQL Server
nombre_servidor = 'DESKTOP-ND3SPV7' 
nombre_base_datos = 'FinancieraDB'
driver = 'SQL Server'
autenticacion_windows = True 

# (El resto del código de conexión es igual que antes)
if autenticacion_windows:
    params = urllib.parse.quote_plus(
        f"DRIVER={{{driver}}};"
        f"SERVER={nombre_servidor};"
        f"DATABASE={nombre_base_datos};"
        "Trusted_Connection=yes;"
    )
else:
    # Agrega tu usuario/pass si no usas Autenticación de Windows
    nombre_usuario = 'tu_usuario_sql'
    contrasena = 'tu_contraseña_sql'
    params = urllib.parse.quote_plus(
        f"DRIVER={{{driver}}};"
        f"SERVER={nombre_servidor};"
        f"DATABASE={nombre_base_datos};"
        f"UID={nombre_usuario};"
        f"PWD={contrasena};"
    )

app.config['SQLALCHEMY_DATABASE_URI'] = f"mssql+pyodbc:///?odbc_connect={params}"
db = SQLAlchemy(app)

# --- FASE 3: Mapeo de Modelos (Tu DB como Clases de Python) ---

# Le decimos a SQLAlchemy que no vamos a usar su sistema de migración
class Base(db.Model):
    __abstract__ = True
    # No necesitamos 'id' en esta base, ya que tus tablas tienen IDs con nombres específicos

db.Model = db._make_declarative_base(Base)

class ClasificacionSuperior(db.Model):
    __tablename__ = 'ClasificacionSuperior'
    ID_ClasifSup = db.Column(db.Integer, primary_key=True)
    Nombre_ClasifSup = db.Column(db.String(50), nullable=False, unique=True)
    Tipo_Estado = db.Column(db.String(20), nullable=False)
    # Relación: Un padre tiene muchos hijos (Detalle)
    detalles = db.relationship('ClasificacionDetalle', backref='superior')

class ClasificacionDetalle(db.Model):
    __tablename__ = 'ClasificacionDetalle'
    ID_ClasifDet = db.Column(db.Integer, primary_key=True)
    Nombre_ClasifDet = db.Column(db.String(50), nullable=False)
    ID_ClasifSup = db.Column(db.Integer, db.ForeignKey('ClasificacionSuperior.ID_ClasifSup'), nullable=False)
    # Relación: Un detalle tiene muchas cuentas
    cuentas = db.relationship('CatalogoCuentas', backref='detalle')

class CatalogoCuentas(db.Model):
    __tablename__ = 'CatalogoCuentas'
    ID_Cuenta = db.Column(db.Integer, primary_key=True, autoincrement=True)
    Nombre_Cuenta = db.Column(db.String(100), nullable=False, unique=True)
    ID_ClasifDet = db.Column(db.Integer, db.ForeignKey('ClasificacionDetalle.ID_ClasifDet'), nullable=False)
    Es_Deudor = db.Column(db.Boolean, nullable=False)
    Es_Editable = db.Column(db.Boolean, nullable=False, default=True)
    Fecha_Creacion = db.Column(db.DateTime, nullable=False, default=datetime.datetime.utcnow)
    # Relación: Una cuenta puede tener muchos datos ingresados
    datos = db.relationship('DatosIngresados', backref='cuenta')

class Empresas(db.Model):
    __tablename__ = 'Empresas'
    ID_Empresa = db.Column(db.String(10), primary_key=True)
    Nombre_Empresa = db.Column(db.String(100), nullable=False)
    Industria = db.Column(db.String(50))
    # Relación: Una empresa puede tener muchos datos ingresados
    datos = db.relationship('DatosIngresados', backref='empresa')

class DatosIngresados(db.Model):
    __tablename__ = 'Datos_Ingresados'
    ID_Registro = db.Column(db.Integer, primary_key=True, autoincrement=True)
    ID_Empresa = db.Column(db.String(10), db.ForeignKey('Empresas.ID_Empresa'), nullable=False)
    Periodo = db.Column(db.Integer, nullable=False)
    ID_Cuenta = db.Column(db.Integer, db.ForeignKey('CatalogoCuentas.ID_Cuenta'), nullable=False)
    Valor = db.Column(db.Numeric(18, 2), nullable=False)
    # Restricción de unicidad
    __table_args__ = (db.UniqueConstraint('ID_Empresa', 'Periodo', 'ID_Cuenta'),)


# --- FASE 4: Módulo de Ingreso de Datos ---

# Ruta principal: Muestra un "Dashboard" de empresas y análisis existentes
@app.route('/')
def dashboard():
    # Busca todas las empresas
    empresas = Empresas.query.all()
    
    # Busca los análisis existentes (agrupados por empresa y periodo)
    analisis_existentes = db.session.query(
        DatosIngresados.ID_Empresa, 
        DatosIngresados.Periodo,
        Empresas.Nombre_Empresa
    ).join(Empresas).group_by(
        DatosIngresados.ID_Empresa, 
        DatosIngresados.Periodo,
        Empresas.Nombre_Empresa
    ).order_by(DatosIngresados.Periodo.desc()).all()

    return render_template('dashboard.html', 
                           empresas=empresas, 
                           analisis=analisis_existentes)

# Ruta para crear una nueva empresa
@app.route('/crear_empresa', methods=['POST'])
def crear_empresa():
    id_empresa = request.form.get('id_empresa')
    nombre_empresa = request.form.get('nombre_empresa')
    industria = request.form.get('industria')
    
    # Verificar si la empresa ya existe
    empresa_existente = Empresas.query.filter_by(ID_Empresa=id_empresa).first()
    if empresa_existente:
        return f"Error: La empresa con ID {id_empresa} ya existe.", 400
    
    # Crear nueva empresa
    nueva_empresa = Empresas(
        ID_Empresa=id_empresa,
        Nombre_Empresa=nombre_empresa,
        Industria=industria if industria else None
    )
    
    try:
        db.session.add(nueva_empresa)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return f"Error al crear empresa: {str(e)}", 500
    
    return redirect(url_for('dashboard'))

# Ruta para mostrar el formulario de NUEVO ingreso
# ... existing code ...
# Ruta para mostrar el formulario de NUEVO ingreso
@app.route('/ingresar_datos')
def ingresar_datos_form():
    # Pasamos el catálogo de cuentas al formulario
    # Lo unimos (join) con sus clasificaciones para poder agruparlo
    
    # --- MODIFICACIÓN AQUÍ ---
    # Añadimos .filter() para jalar SOLO las cuentas de 'Balance'
    cuentas = db.session.query(CatalogoCuentas, ClasificacionDetalle, ClasificacionSuperior)\
        .join(ClasificacionDetalle, CatalogoCuentas.ID_ClasifDet == ClasificacionDetalle.ID_ClasifDet)\
        .join(ClasificacionSuperior, ClasificacionDetalle.ID_ClasifSup == ClasificacionSuperior.ID_ClasifSup)\
        .filter(ClasificacionSuperior.Tipo_Estado == 'Balance')\
        .order_by(ClasificacionSuperior.ID_ClasifSup, ClasificacionDetalle.ID_ClasifDet, CatalogoCuentas.ID_Cuenta)\
        .all()
    # --- FIN DE LA MODIFICACIÓN ---
    
    # También pasamos las empresas para un selector
    empresas = Empresas.query.all()
    
    # Agrupamos las cuentas para el template
    cuentas_agrupadas = cuentas
    
    return render_template('Index.html', 
                          cuentas_agrupadas=cuentas_agrupadas,
                          empresas=empresas)

# Ruta para mostrar el formulario de Estado de Resultados
@app.route('/ingresar_resultados')
def ingresar_resultados_form():
    # Filtramos solo las cuentas de 'Resultados'
    cuentas = db.session.query(CatalogoCuentas, ClasificacionDetalle, ClasificacionSuperior)\
        .join(ClasificacionDetalle, CatalogoCuentas.ID_ClasifDet == ClasificacionDetalle.ID_ClasifDet)\
        .join(ClasificacionSuperior, ClasificacionDetalle.ID_ClasifSup == ClasificacionSuperior.ID_ClasifSup)\
        .filter(ClasificacionSuperior.Tipo_Estado == 'Resultados')\
        .order_by(ClasificacionSuperior.ID_ClasifSup, ClasificacionDetalle.ID_ClasifDet, CatalogoCuentas.ID_Cuenta)\
        .all()
    
    empresas = Empresas.query.all()
    cuentas_agrupadas = cuentas
    
    return render_template('ingresar_resultados.html', 
                          cuentas_agrupadas=cuentas_agrupadas,
                          empresas=empresas)

# Ruta que RECIBE el formulario de datos
@app.route('/guardar_datos', methods=['POST'])
def guardar_datos():
    try:
        logger.debug(f"Recibiendo formulario: {list(request.form.keys())}")
        
        # 1. Obtener datos maestros y validar
        empresa_id = request.form.get('empresa_id')
        periodo_str = request.form.get('periodo')
        
        logger.debug(f"Empresa ID: {empresa_id}, Periodo: {periodo_str}")
        
        if not empresa_id:
            logger.error("No se proporcionó el ID de la empresa")
            return "Error: No se proporcionó el ID de la empresa.", 400
        
        if not periodo_str:
            logger.error("No se proporcionó el periodo")
            return "Error: No se proporcionó el periodo.", 400
        
        # Convertir periodo a entero
        try:
            periodo = int(periodo_str)
        except ValueError:
            return f"Error: El periodo '{periodo_str}' no es un número válido.", 400
        
        # Verificar que la empresa existe
        empresa = Empresas.query.get(empresa_id)
        if not empresa:
            return f"Error: La empresa con ID '{empresa_id}' no existe.", 400

        # 2. Iterar sobre todas las cuentas enviadas
        # El formulario enviará 'cuenta_1001', 'cuenta_1002', etc.
        cuentas_guardadas = 0
        errores = []
        
        for clave, valor in request.form.items():
            if clave.startswith('cuenta_'):
                try:
                    # Extraemos el ID de la cuenta
                    partes = clave.split('_')
                    if len(partes) < 2:
                        continue
                    
                    id_cuenta_str = partes[1]
                    id_cuenta = int(id_cuenta_str)
                    
                    # Solo guardamos si el usuario ingresó un valor
                    if valor and valor.strip():
                        try:
                            # Convertir a float primero, luego a Decimal para SQL Server
                            valor_float = float(valor)
                            # Asegurarnos de que el valor tenga máximo 2 decimales para Numeric(18,2)
                            from decimal import Decimal
                            valor_decimal = Decimal(str(round(valor_float, 2)))
                        except ValueError:
                            errores.append(f"Valor inválido para cuenta {id_cuenta}: '{valor}'")
                            continue
                        
                        # Verificar que la cuenta existe
                        cuenta = CatalogoCuentas.query.get(id_cuenta)
                        if not cuenta:
                            errores.append(f"La cuenta con ID {id_cuenta} no existe en el catálogo.")
                            continue
                        
                        # Buscamos si ya existe este registro (Empresa, Periodo, Cuenta)
                        existente = DatosIngresados.query.filter_by(
                            ID_Empresa=empresa_id,
                            Periodo=periodo,
                            ID_Cuenta=id_cuenta
                        ).first()

                        if existente:
                            # Si ya existe, lo actualizamos
                            existente.Valor = valor_decimal
                        else:
                            # Si no existe, creamos uno nuevo
                            nuevo_dato = DatosIngresados(
                                ID_Empresa=empresa_id,
                                Periodo=periodo,
                                ID_Cuenta=id_cuenta,
                                Valor=valor_decimal
                            )
                            db.session.add(nuevo_dato)
                        
                        cuentas_guardadas += 1
                        
                except ValueError as e:
                    logger.warning(f"Error al procesar cuenta '{clave}': {str(e)}")
                    errores.append(f"Error al procesar cuenta '{clave}': {str(e)}")
                    continue
                except Exception as e:
                    logger.warning(f"Error inesperado al procesar cuenta '{clave}': {str(e)}")
                    errores.append(f"Error inesperado al procesar cuenta '{clave}': {str(e)}")
                    continue

        # 3. Guardar todo en la base de datos
        logger.debug(f"Cuentas a guardar: {cuentas_guardadas}")
        if cuentas_guardadas > 0:
            try:
                db.session.commit()
                logger.info(f"Datos guardados exitosamente: {cuentas_guardadas} cuentas para empresa {empresa_id}, periodo {periodo}")
            except Exception as e:
                db.session.rollback()
                logger.error(f"Error al guardar en la base de datos: {str(e)}")
                import traceback
                logger.error(traceback.format_exc())
                return f"Error al guardar en la base de datos: {str(e)}", 500
        else:
            logger.warning("No se ingresaron datos válidos para guardar")
            return "Error: No se ingresaron datos válidos para guardar.", 400

        # Si hay errores menores, los mostramos pero continuamos
        if errores:
            logger.warning(f"Errores menores encontrados: {errores}")
            mensaje_errores = "Algunos datos no se pudieron guardar:\n" + "\n".join(errores)
            # Podríamos redirigir con un mensaje flash aquí

        # 4. Redirigir a la página de análisis para este nuevo periodo
        return redirect(url_for('analizar_periodo', 
                                empresa_id=empresa_id, 
                                periodo=periodo))
    
    except Exception as e:
        db.session.rollback()
        import traceback
        error_trace = traceback.format_exc()
        logger.error(f"Error interno del servidor: {str(e)}\n{error_trace}")
        return f"Error interno del servidor: {str(e)}\n\nDetalles:\n{error_trace}", 500

# Ruta que RECIBE el formulario de Estado de Resultados
@app.route('/guardar_resultados', methods=['POST'])
def guardar_resultados():
    try:
        # 1. Obtener datos maestros y validar
        empresa_id = request.form.get('empresa_id')
        periodo_str = request.form.get('periodo')
        
        if not empresa_id:
            return "Error: No se proporcionó el ID de la empresa.", 400
        
        if not periodo_str:
            return "Error: No se proporcionó el periodo.", 400
        
        # Convertir periodo a entero
        try:
            periodo = int(periodo_str)
        except ValueError:
            return f"Error: El periodo '{periodo_str}' no es un número válido.", 400
        
        # Verificar que la empresa existe
        empresa = Empresas.query.get(empresa_id)
        if not empresa:
            return f"Error: La empresa con ID '{empresa_id}' no existe.", 400

        # 2. Iterar sobre todas las cuentas enviadas
        cuentas_guardadas = 0
        errores = []
        
        for clave, valor in request.form.items():
            if clave.startswith('cuenta_'):
                try:
                    # Extraemos el ID de la cuenta
                    partes = clave.split('_')
                    if len(partes) < 2:
                        continue
                    
                    id_cuenta_str = partes[1]
                    id_cuenta = int(id_cuenta_str)
                    
                    # Solo guardamos si el usuario ingresó un valor
                    if valor and valor.strip():
                        try:
                            # Convertir a float primero, luego a Decimal para SQL Server
                            valor_float = float(valor)
                            # Asegurarnos de que el valor tenga máximo 2 decimales para Numeric(18,2)
                            from decimal import Decimal
                            valor_decimal = Decimal(str(round(valor_float, 2)))
                        except ValueError:
                            errores.append(f"Valor inválido para cuenta {id_cuenta}: '{valor}'")
                            continue
                        
                        # Verificar que la cuenta existe
                        cuenta = CatalogoCuentas.query.get(id_cuenta)
                        if not cuenta:
                            errores.append(f"La cuenta con ID {id_cuenta} no existe en el catálogo.")
                            continue
                        
                        existente = DatosIngresados.query.filter_by(
                            ID_Empresa=empresa_id,
                            Periodo=periodo,
                            ID_Cuenta=id_cuenta
                        ).first()

                        if existente:
                            existente.Valor = valor_decimal
                        else:
                            nuevo_dato = DatosIngresados(
                                ID_Empresa=empresa_id,
                                Periodo=periodo,
                                ID_Cuenta=id_cuenta,
                                Valor=valor_decimal
                            )
                            db.session.add(nuevo_dato)
                        
                        cuentas_guardadas += 1
                        
                except ValueError as e:
                    errores.append(f"Error al procesar cuenta '{clave}': {str(e)}")
                    continue
                except Exception as e:
                    errores.append(f"Error inesperado al procesar cuenta '{clave}': {str(e)}")
                    continue

        # 3. Guardar todo en la base de datos
        if cuentas_guardadas > 0:
            try:
                db.session.commit()
            except Exception as e:
                db.session.rollback()
                return f"Error al guardar en la base de datos: {str(e)}", 500
        else:
            return "Error: No se ingresaron datos válidos para guardar.", 400

        # 4. Redirigir a la página de análisis
        return redirect(url_for('analizar_periodo', 
                                empresa_id=empresa_id, 
                                periodo=periodo))
    
    except Exception as e:
        db.session.rollback()
        import traceback
        error_trace = traceback.format_exc()
        return f"Error interno del servidor: {str(e)}\n\nDetalles:\n{error_trace}", 500


# --- FASE 5: El Módulo de Análisis (El Cerebro) ---
# Esta ruta calcula TODO para un periodo específico

@app.route('/analizar/<empresa_id>/<int:periodo>')
def analizar_periodo(empresa_id, periodo):
    
    # --- Función Auxiliar para SUMAR ---
    def sumar_grupo(clasif_detalle_nombres, es_deudor=None, periodo_especifico=None):
        periodo_usar = periodo_especifico if periodo_especifico else periodo
        query = db.session.query(func.sum(DatosIngresados.Valor))\
            .join(CatalogoCuentas, DatosIngresados.ID_Cuenta == CatalogoCuentas.ID_Cuenta)\
            .join(ClasificacionDetalle, CatalogoCuentas.ID_ClasifDet == ClasificacionDetalle.ID_ClasifDet)\
            .filter(
                DatosIngresados.ID_Empresa == empresa_id,
                DatosIngresados.Periodo == periodo_usar,
                ClasificacionDetalle.Nombre_ClasifDet.in_(clasif_detalle_nombres)
            )
        
        if es_deudor is not None:
             query = query.filter(CatalogoCuentas.Es_Deudor == es_deudor)

        total = query.scalar()
        # Convertir Decimal a float para evitar problemas de tipo
        if total is None:
            return 0.0
        return float(total)

    # Función para obtener valor de una cuenta específica
    def obtener_valor_cuenta(id_cuenta, periodo_especifico=None):
        periodo_usar = periodo_especifico if periodo_especifico else periodo
        dato = DatosIngresados.query.filter_by(
            ID_Empresa=empresa_id,
            Periodo=periodo_usar,
            ID_Cuenta=id_cuenta
        ).first()
        if dato and dato.Valor is not None:
            # Convertir Decimal a float
            return float(dato.Valor)
        return 0.0

    # --- 1. CÁLCULO DE TOTALES (Para DuPont y Razones) ---
    total_activos_corrientes = sumar_grupo(['Activo Corriente'])
    total_activos_no_corrientes = sumar_grupo(['Activo No Corriente'])
    TOTAL_ACTIVOS = total_activos_corrientes + total_activos_no_corrientes

    total_pasivos_corrientes = sumar_grupo(['Pasivo Corriente'])
    total_pasivos_no_corrientes = sumar_grupo(['Pasivo No Corriente'])
    TOTAL_PASIVOS = total_pasivos_corrientes + total_pasivos_no_corrientes

    total_capital = sumar_grupo(['Capital Social', 'Resultados Acumulados'])
    TOTAL_PATRIMONIO = total_capital
    
    INGRESOS = sumar_grupo(['Ventas Netas'])
    COSTOS = sumar_grupo(['Costo de Ventas'])
    GASTOS_OP = sumar_grupo(['Gastos Operativos'])
    GASTOS_FIN_IMP = sumar_grupo(['Gastos Financieros e Impuestos'])

    utilidad_bruta = INGRESOS - COSTOS
    utilidad_operativa = utilidad_bruta - GASTOS_OP
    UTILIDAD_NETA = float(utilidad_operativa - GASTOS_FIN_IMP)
    
    # Asegurarse de que TOTAL_PATRIMONIO sea float antes de sumar
    TOTAL_PATRIMONIO = float(TOTAL_PATRIMONIO) + UTILIDAD_NETA
    
    # Obtener inventario para prueba ácida
    inventario_query = db.session.query(CatalogoCuentas.ID_Cuenta)\
        .join(ClasificacionDetalle, CatalogoCuentas.ID_ClasifDet == ClasificacionDetalle.ID_ClasifDet)\
        .filter(
            ClasificacionDetalle.Nombre_ClasifDet == 'Activo Corriente',
            CatalogoCuentas.Nombre_Cuenta.like('%Inventario%')
        ).first()
    INVENTARIO = obtener_valor_cuenta(inventario_query.ID_Cuenta) if inventario_query and inventario_query.ID_Cuenta else 0.0
    
    # --- 2. SISTEMA DUPONT ---
    try:
        margen = (UTILIDAD_NETA / INGRESOS) * 100 if INGRESOS != 0 else 0.0
        rotacion = (INGRESOS / TOTAL_ACTIVOS) if TOTAL_ACTIVOS != 0 else 0.0
        apalancamiento = (TOTAL_ACTIVOS / TOTAL_PATRIMONIO) if TOTAL_PATRIMONIO != 0 else 0.0
        roe = (margen / 100) * rotacion * apalancamiento * 100
    except ZeroDivisionError:
        margen = rotacion = apalancamiento = roe = 0.0

    resultados_dupont = {
        'margen': margen,
        'rotacion': rotacion,
        'apalancamiento': apalancamiento,
        'roe': roe
    }
    
    # --- 3. RAZONES FINANCIERAS ---
    try:
        razon_corriente = (total_activos_corrientes / total_pasivos_corrientes) if total_pasivos_corrientes != 0 else 0.0
        prueba_acida = ((total_activos_corrientes - INVENTARIO) / total_pasivos_corrientes) if total_pasivos_corrientes != 0 else 0.0
        endeudamiento = (TOTAL_PASIVOS / TOTAL_ACTIVOS) if TOTAL_ACTIVOS != 0 else 0.0
        roa = (UTILIDAD_NETA / TOTAL_ACTIVOS) * 100 if TOTAL_ACTIVOS != 0 else 0.0
    except ZeroDivisionError:
        razon_corriente = prueba_acida = endeudamiento = roa = 0.0

    razones_financieras = {
        'razon_corriente': razon_corriente,
        'prueba_acida': prueba_acida,
        'endeudamiento': endeudamiento,
        'roa': roa
    }
    
    # --- 4. ANÁLISIS VERTICAL ---
    # Obtener todas las cuentas del periodo actual
    cuentas_balance = db.session.query(
        CatalogoCuentas, ClasificacionDetalle, ClasificacionSuperior, DatosIngresados
    ).join(ClasificacionDetalle, CatalogoCuentas.ID_ClasifDet == ClasificacionDetalle.ID_ClasifDet)\
     .join(ClasificacionSuperior, ClasificacionDetalle.ID_ClasifSup == ClasificacionSuperior.ID_ClasifSup)\
     .join(DatosIngresados, CatalogoCuentas.ID_Cuenta == DatosIngresados.ID_Cuenta)\
     .filter(
         DatosIngresados.ID_Empresa == empresa_id,
         DatosIngresados.Periodo == periodo
     ).all()
    
    analisis_vertical = []
    for cuenta, detalle, superior, dato in cuentas_balance:
        # Convertir Decimal a float
        valor = float(dato.Valor) if dato.Valor is not None else 0.0
        porcentaje = 0.0
        
        # Calcular porcentaje según el tipo de estado
        if superior.Tipo_Estado == 'Balance':
            # Comparación más flexible para nombres de clasificación
            nombre_clasif = superior.Nombre_ClasifSup.lower() if superior.Nombre_ClasifSup else ''
            if 'activo' in nombre_clasif and 'pasivo' not in nombre_clasif:
                total_referencia = TOTAL_ACTIVOS
            elif 'pasivo' in nombre_clasif:
                total_referencia = TOTAL_PASIVOS
            elif 'patrimonio' in nombre_clasif or 'capital' in nombre_clasif:
                total_referencia = TOTAL_PATRIMONIO
            else:
                # Por defecto usar total de activos
                total_referencia = TOTAL_ACTIVOS
        else:  # Resultados
            total_referencia = INGRESOS if INGRESOS != 0 else 1.0
        
        if total_referencia != 0:
            porcentaje = (valor / total_referencia) * 100
        
        analisis_vertical.append({
            'cuenta': cuenta.Nombre_Cuenta,
            'valor': valor,
            'porcentaje': porcentaje,
            'tipo_estado': superior.Tipo_Estado,
            'clasificacion': superior.Nombre_ClasifSup
        })
    
    # --- 5. ANÁLISIS HORIZONTAL ---
    periodo_anterior = periodo - 1
    analisis_horizontal = []
    
    # Verificar si existe periodo anterior
    periodo_anterior_existe = DatosIngresados.query.filter_by(
        ID_Empresa=empresa_id,
        Periodo=periodo_anterior
    ).first() is not None
    
    if periodo_anterior_existe:
        # Obtener cuentas del periodo actual y anterior
        cuentas_actual = {c.ID_Cuenta: float(d.Valor) if d.Valor is not None else 0.0 for c, d in 
                         db.session.query(CatalogoCuentas, DatosIngresados)
                         .join(DatosIngresados, CatalogoCuentas.ID_Cuenta == DatosIngresados.ID_Cuenta)
                         .filter(DatosIngresados.ID_Empresa == empresa_id, DatosIngresados.Periodo == periodo).all()}
        
        cuentas_anterior = {c.ID_Cuenta: float(d.Valor) if d.Valor is not None else 0.0 for c, d in 
                           db.session.query(CatalogoCuentas, DatosIngresados)
                           .join(DatosIngresados, CatalogoCuentas.ID_Cuenta == DatosIngresados.ID_Cuenta)
                           .filter(DatosIngresados.ID_Empresa == empresa_id, DatosIngresados.Periodo == periodo_anterior).all()}
        
        # Obtener nombres de cuentas
        todas_cuentas = set(cuentas_actual.keys()) | set(cuentas_anterior.keys())
        
        for id_cuenta in todas_cuentas:
            cuenta = CatalogoCuentas.query.get(id_cuenta)
            if cuenta:
                valor_actual = cuentas_actual.get(id_cuenta, 0.0)
                valor_anterior = cuentas_anterior.get(id_cuenta, 0.0)
                variacion_abs = valor_actual - valor_anterior
                variacion_rel = (variacion_abs / valor_anterior * 100) if valor_anterior != 0 else 0.0
                
                analisis_horizontal.append({
                    'cuenta': cuenta.Nombre_Cuenta,
                    'periodo_actual': valor_actual,
                    'periodo_anterior': valor_anterior,
                    'variacion_abs': variacion_abs,
                    'variacion_rel': variacion_rel
                })
    
    # --- 6. FLUJO DE EFECTIVO (Método Indirecto) ---
    flujo_efectivo = None
    if periodo_anterior_existe:
        # Obtener balances de ambos periodos
        activos_corrientes_ant = sumar_grupo(['Activo Corriente'], periodo_especifico=periodo_anterior)
        activos_no_corrientes_ant = sumar_grupo(['Activo No Corriente'], periodo_especifico=periodo_anterior)
        pasivos_corrientes_ant = sumar_grupo(['Pasivo Corriente'], periodo_especifico=periodo_anterior)
        pasivos_no_corrientes_ant = sumar_grupo(['Pasivo No Corriente'], periodo_especifico=periodo_anterior)
        
        # Obtener utilidad neta del periodo anterior
        ingresos_ant = sumar_grupo(['Ventas Netas'], periodo_especifico=periodo_anterior)
        costos_ant = sumar_grupo(['Costo de Ventas'], periodo_especifico=periodo_anterior)
        gastos_op_ant = sumar_grupo(['Gastos Operativos'], periodo_especifico=periodo_anterior)
        gastos_fin_ant = sumar_grupo(['Gastos Financieros e Impuestos'], periodo_especifico=periodo_anterior)
        utilidad_neta_ant = ingresos_ant - costos_ant - gastos_op_ant - gastos_fin_ant
        
        # Cambios en activos y pasivos
        cambio_activos_corrientes = total_activos_corrientes - activos_corrientes_ant
        cambio_activos_no_corrientes = total_activos_no_corrientes - activos_no_corrientes_ant
        cambio_pasivos_corrientes = total_pasivos_corrientes - pasivos_corrientes_ant
        cambio_pasivos_no_corrientes = total_pasivos_no_corrientes - pasivos_no_corrientes_ant
        
        # Flujo de Efectivo - Actividades Operativas (Método Indirecto)
        flujo_operativo = UTILIDAD_NETA
        flujo_operativo -= cambio_activos_corrientes  # Aumento en activos corrientes reduce efectivo
        flujo_operativo += cambio_pasivos_corrientes  # Aumento en pasivos corrientes aumenta efectivo
        
        # Flujo de Efectivo - Actividades de Inversión
        flujo_inversion = -cambio_activos_no_corrientes  # Inversión en activos fijos
        
        # Flujo de Efectivo - Actividades de Financiamiento
        flujo_financiamiento = cambio_pasivos_no_corrientes  # Nuevos préstamos o capital
        
        # Flujo de Efectivo Neto
        flujo_neto = flujo_operativo + flujo_inversion + flujo_financiamiento
        
        flujo_efectivo = {
            'utilidad_neta': UTILIDAD_NETA,
            'flujo_operativo': flujo_operativo,
            'flujo_inversion': flujo_inversion,
            'flujo_financiamiento': flujo_financiamiento,
            'flujo_neto': flujo_neto,
            'cambio_activos_corrientes': cambio_activos_corrientes,
            'cambio_pasivos_corrientes': cambio_pasivos_corrientes,
            'cambio_activos_no_corrientes': cambio_activos_no_corrientes,
            'cambio_pasivos_no_corrientes': cambio_pasivos_no_corrientes
        }
    
    # Obtener nombre de la empresa
    empresa = Empresas.query.get(empresa_id)
    nombre_empresa = empresa.Nombre_Empresa if empresa else empresa_id

    # --- 7. Enviar todo a la plantilla ---
    return render_template('resultados.html', 
                           res=resultados_dupont,
                           razones=razones_financieras,
                           analisis_vertical=analisis_vertical,
                           analisis_horizontal=analisis_horizontal,
                           flujo_efectivo=flujo_efectivo,
                           empresa_id=empresa_id,
                           nombre_empresa=nombre_empresa,
                           periodo=periodo,
                           totales={
                               'activos': TOTAL_ACTIVOS,
                               'pasivos': TOTAL_PASIVOS,
                               'patrimonio': TOTAL_PATRIMONIO,
                               'ingresos': INGRESOS,
                               'utilidad_neta': UTILIDAD_NETA
                           })


if __name__ == '__main__':
    app.run(debug=True)