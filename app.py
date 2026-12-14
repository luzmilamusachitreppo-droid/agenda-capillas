import streamlit as st
import pandas as pd
from datetime import datetime, date, timedelta
import uuid
import gspread
from google.oauth2.service_account import Credentials
import json
import time
import io
import re

# Configuración de página
st.set_page_config(
    page_title="Agenda de Capillas - Sistema Privado",
    page_icon="🔒",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Conexión optimizada a Google Sheets
@st.cache_resource
def get_spreadsheet():
    scope = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    raw = st.secrets["gcp_json"].strip()
    raw = re.sub(r",\s*}", "}", raw)
    creds_dict = json.loads(raw, strict=False)
    creds_dict["private_key"] = creds_dict["private_key"].replace("\\n", "\n")
    creds = Credentials.from_service_account_info(creds_dict, scopes=scope)
    client = gspread.authorize(creds)
    
    for intento in range(3):
        try:
            return client.open_by_key("12zw7JZ3cHMg7wKZWMTsfJmmWrpP4DDjLN9K2K_w715w")
        except Exception as e:
            if intento == 2:
                raise e
            time.sleep(2)

try:
    sheet = get_spreadsheet()
    ws_recordatorios = sheet.worksheet("recordatorios")
    ws_eventos = sheet.worksheet("eventos")
    
    try:
        ws_resumen = sheet.worksheet("resumen_capillas")
    except Exception:
        ws_resumen = None

    try:
        ws_gmail = sheet.worksheet("gmail_tracking")
    except Exception:
        ws_gmail = None
except Exception as e:
    st.error("⚠️ Error de conexión con Google Sheets. Por favor, aguardá un minuto y recargá la página.")
    st.stop()

# Autenticación de usuarios
USUARIOS_AUTORIZADOS = {
    "admin": "capillas2026",
    "Luzmila": "Caceresythomas456",
    "Guillermo": "Caceresythomas789",
    "Gustavo": "Caceresythomas2026",
    "Silvia": "Caceresythomas123"
}

if "usuario_autenticado" not in st.session_state:
    st.session_state["usuario_autenticado"] = False
if "usuario_actual" not in st.session_state:
    st.session_state["usuario_actual"] = ""

if not st.session_state["usuario_autenticado"]:
    col1, col2, col3 = st.columns([1, 1.2, 1])
    with col2:
        st.markdown("## 🔒 Acceso Restringido")
        st.write("Sistema Interno de Gestión de Capillas")
        with st.form("form_login_privado"):
            usr_input = st.text_input("👤 Usuario")
            pass_input = st.text_input("🔑 Contraseña", type="password")
            if st.form_submit_button("Ingresar al Sistema", type="primary", use_container_width=True):
                if usr_input.strip() in USUARIOS_AUTORIZADOS and USUARIOS_AUTORIZADOS[usr_input.strip()] == pass_input.strip():
                    st.session_state["usuario_autenticado"] = True
                    st.session_state["usuario_actual"] = usr_input.strip()
                    st.success("¡Acceso concedido!")
                    st.rerun()
                else:
                    st.error("❌ Usuario o contraseña incorrectos.")
    st.stop()

# Encabezado con usuario
c_usr, c_out = st.columns([3, 1])
with c_usr:
    st.caption(f"👤 Sesión activa: **{st.session_state['usuario_actual']}**")
with c_out:
    if st.button("🚪 Cerrar", use_container_width=True):
        st.session_state["usuario_autenticado"] = False
        st.rerun()

st.divider()

ZONAS_CAPILLAS = {
    "CAPILLAS CORRIENTES": [
        "Capilla Laguna seca", "Armenia", "Costanera", "Bella Vista", "Mendoza al sur", "Goya"
    ],
    "CAPILLA RESISTENCIA NORTE": [
        "Barrio 1", "Barrio 2", "Barrio 3", "El Colorado", "La Leonesa", "San Martin"
    ],
    "CAPILLA RESISTENCIA SUR": [
        "Alberdi", "Barrio 4", "Guiraldes", "Barranqueras", "Puerto Tirol"
    ]
}

todas_las_capillas = []
for z, caps in ZONAS_CAPILLAS.items():
    todas_las_capillas.extend(caps)

OPCIONES_CAPILLA_FORM = ["(Ninguna / Tarea General)"] + todas_las_capillas

PDF_CHECKLIST_ITEMS = {
    "🚶 Pasillos, Naves y Salón": [
        "1. Limpieza y barrido de pisos generales.",
        "2. Lavado y desinfección de pisos con producto adecuado.",
        "3. Limpieza de techos, tirantes y paredes (eliminación de telarañas).",
        "4. Sacudido y limpieza de bancos, sillas y mobiliario principal.",
        "5. Limpieza de vidrios, ventanas y marcos.",
        "6. Limpieza y sacudido de imágenes, altares y elementos litúrgicos.",
        "7. Vaciado y desinfección de papeleros y cestos de basura."
    ],
    "Resto Baños y Sanitarios": [
        "1. Limpieza y desinfección profunda de inodoros y bidet.",
        "2. Limpieza de piletas, lavamanos y griferías.",
        "3. Limpieza y secado de espejos y azulejos.",
        "4. Reposición de insumos (papel higiénico, jabón, toallas de mano).",
        "5. Barrido, trapeado y desinfección de pisos de baño.",
        "6. Vaciado y desinfección de cestos de residuos."
    ],
    "🚪 Accesos y Fachada": [
        "1. Barrido de veredas, veredones y atrio de acceso.",
        "2. Limpieza de puertas principales, picaportes y rejas.",
        "3. Reorganización de afiches, carteleras e informativos.",
        "4. Control visual de luminarias exteriores e internas."
    ]
}

CHECKLIST_JARDINERIA_DEFAULT = [
    "1. Corte de césped en sectores generales y patios.",
    "2. Bordeado, orillado y desmalezado de muros/caminos.",
    "3. Riego de plantas, arbustos y jardines.",
    "4. Podado de mantenimiento de cercos vivos y ramas bajas.",
    "5. Juntado, embolsado y retiro de restos de poda y césped.",
    "6. Control e inspección general del estado del patio/jardín."
]

PALETA_COLORES = {
    "💚 Verde - Confirmado": {"bg": "#d1e7dd", "border": "#0f5132", "text": "#0f5132"},
    "💙 Azul - En proceso": {"bg": "#cff4fc", "border": "#055160", "text": "#055160"},
    "💜 Violeta - Especial": {"bg": "#e2d9f3", "border": "#593196", "text": "#593196"},
    "💛 Amarillo - Pendiente": {"bg": "#fff3cd", "border": "#664d03", "text": "#664d03"},
    "🩷 Rosa - Alerta": {"bg": "#f8d7da", "border": "#842029", "text": "#842029"}
}

if "fecha_seleccionada" not in st.session_state:
    st.session_state["fecha_seleccionada"] = date.today()

# ==========================================
# DEFINICIÓN DE PESTAÑAS
# ==========================================
tab_agenda, tab_checklist, tab_capillas, tab_recordatorios, tab_gmail, tab_agua_luz = st.tabs([
    "📅 1. Agenda Principal", 
    "📝 2. Checklist Digital", 
    "⛪ 3. Resumen de Capillas", 
    "📌 4. Recordatorios Rápidos", 
    "✉️ 5. Gmail", 
    "⚡💧 6. Agua y Luz"
])

# ==========================================
# 1. AGENDA PRINCIPAL (CON CAPILLA OPCIONAL)
# ==========================================
with tab_agenda:
    f_sel = st.session_state["fecha_seleccionada"]
    f_sel_str = f_sel.strftime("%Y-%m-%d")

    try:
        eventos_gsheets = ws_eventos.get_all_records()
    except Exception:
        eventos_gsheets = []

    meses_nombres = {
        1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril", 5: "Mayo", 6: "Junio",
        7: "Julio", 8: "Agosto", 9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre"
    }

    st.markdown(f"### 🗓️ Resumen Mensual: **{meses_nombres[f_sel.month]} {f_sel.year}**")
    
    eventos_mes = []
    for ev in eventos_gsheets:
        f_ev_str = str(ev.get("fecha", ""))
        try:
            f_ev_dt = datetime.strptime(f_ev_str, "%Y-%m-%d").date()
            if f_ev_dt.year == f_sel.year and f_ev_dt.month == f_sel.month:
                eventos_mes.append((f_ev_dt, ev))
        except Exception:
            pass
            
    eventos_mes.sort(key=lambda x: x[0])

    with st.expander(f"📱 **Ver todas las tareas del mes en lista ({len(eventos_mes)})**", expanded=False):
        if not eventos_mes:
            st.info("No hay tareas programadas para este mes.")
        else:
            for f_dt, ev_data in eventos_mes:
                cat_mes = ev_data.get("categoria", "") or ev_data.get("color", "💚 Verde - Confirmado")
                est_mes = PALETA_COLORES.get(cat_mes, PALETA_COLORES["💚 Verde - Confirmado"])
                
                st.markdown(f"""
                    <div style="background-color: {est_mes['bg']}; border-left: 5px solid {est_mes['border']}; color: {est_mes['text']}; padding: 10px; border-radius: 8px; margin-bottom: 8px;">
                        <strong style="font-size: 1rem;">📅 {f_dt.strftime('%d/%m (%a)')} — {ev_data.get('title')}</strong><br>
                        ⏱️ {int(ev_data.get('inicio', 0)):02d}:00 - {int(ev_data.get('fin', 0)):02d}:00 hs
                        {f'<br>💬 {ev_data.get("nota")}' if ev_data.get("nota") else ''}
                    </div>
                """, unsafe_allow_html=True)

    st.divider()

    inicio_sem_actual = f_sel - timedelta(days=f_sel.weekday())
    fin_sem_actual = inicio_sem_actual + timedelta(days=6)
    
    eventos_semana = []
    for ev in eventos_gsheets:
        f_ev_str = str(ev.get("fecha", ""))
        try:
            f_ev_dt = datetime.strptime(f_ev_str, "%Y-%m-%d").date()
            if inicio_sem_actual <= f_ev_dt <= fin_sem_actual:
                eventos_semana.append((f_ev_dt, ev))
        except Exception:
            pass
            
    eventos_semana.sort(key=lambda x: x[0])

    if eventos_semana:
        with st.expander(f"🔔 **Avisos de esta Semana ({inicio_sem_actual.strftime('%d/%m')} al {fin_sem_actual.strftime('%d/%m')})**", expanded=True):
            for f_dt, ev_data in eventos_semana:
                cat_aviso = ev_data.get("categoria", "") or ev_data.get("color", "💚 Verde - Confirmado")
                estilo_aviso = PALETA_COLORES.get(cat_aviso, PALETA_COLORES["💚 Verde - Confirmado"])
                st.markdown(f"""
                    <div style="background-color: {estilo_aviso['bg']}; border-left: 4px solid {estilo_aviso['border']}; color: {estilo_aviso['text']}; padding: 8px; border-radius: 6px; margin-bottom: 6px;">
                        <strong>📅 {f_dt.strftime('%d/%m (%a)')}: {ev_data.get('title')}</strong><br>
                        ⏱️ {int(ev_data.get('inicio', 0)):02d}:00 - {int(ev_data.get('fin', 0)):02d}:00 hs
                    </div>
                """, unsafe_allow_html=True)

    fechas_con_tareas = {str(e.get("fecha")) for e in eventos_gsheets if e.get("fecha")}

    st.markdown(f"<h3 style='text-align: center; color: #0284c7; margin-bottom: 5px;'>📅 Semana del {f_sel.strftime('%d/%m/%Y')}</h3>", unsafe_allow_html=True)

    col_nav1, col_hoy, col_nav2 = st.columns([1, 1, 1])
    if col_nav1.button("◄ Sem.", use_container_width=True):
        st.session_state["fecha_seleccionada"] -= timedelta(days=7)
        st.rerun()
    if col_hoy.button("📍 Hoy", use_container_width=True):
        st.session_state["fecha_seleccionada"] = date.today()
        st.rerun()
    if col_nav2.button("Sem. ►", use_container_width=True):
        st.session_state["fecha_seleccionada"] += timedelta(days=7)
        st.rerun()

    st.markdown("<br>", unsafe_allow_html=True)

    inicio_semana = f_sel - timedelta(days=f_sel.weekday())
    dias_semana = [inicio_semana + timedelta(days=i) for i in range(7)]
    nombres_cortos = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]

    cols_semana = st.columns(7)
    for idx, d_f in enumerate(dias_semana):
        d_str = d_f.strftime("%Y-%m-%d")
        tiene_tarea = d_str in fechas_con_tareas
        etiqueta = f"{nombres_cortos[idx]}\n{d_f.day}" + (" •" if tiene_tarea else "")
        
        es_seleccionado = (d_f == f_sel)
        tipo_btn = "primary" if es_seleccionado else "secondary"
        
        if cols_semana[idx].button(etiqueta, key=f"btn_semana_{d_str}", type=tipo_btn, use_container_width=True):
            st.session_state["fecha_seleccionada"] = d_f
            st.rerun()

    st.divider()

    st.markdown(f"#### 📋 Tareas del {f_sel.strftime('%d/%m/%Y')}")
    evs_dia = [e for e in eventos_gsheets if str(e.get("fecha")) == f_sel_str]
    
    if not evs_dia:
        st.info("No hay tareas programadas para esta fecha.")
    else:
        for ev in evs_dia:
            cat_ev = ev.get("categoria", "") or ev.get("color", "💚 Verde - Confirmado")
            estilo = PALETA_COLORES.get(cat_ev, PALETA_COLORES["💚 Verde - Confirmado"])
            id_ev = str(ev.get("id", ""))
            
            st.markdown(f"""
                <div style="background-color: {estilo['bg']}; border-left: 5px solid {estilo['border']}; padding: 12px; border-radius: 8px; margin-bottom: 8px; color: {estilo['text']};">
                    <strong>{ev.get('title', 'Sin Título')}</strong><br>
                    ⏱️ {int(ev.get('inicio', 0)):02d}:00 - {int(ev.get('fin', 0)):02d}:00 hs
                    {f'<br>💬 {ev.get("nota")}' if ev.get("nota") else ''}
                </div>
            """, unsafe_allow_html=True)
            
            col_ev_edit, col_ev_del = st.columns([1, 1])
            with col_ev_edit:
                with st.popover("✏️ Editar", use_container_width=True):
                    st.markdown("**Editar Tarea**")
                    with st.form(key=f"form_edit_ev_{id_ev}"):
                        tit_actual = str(ev.get("title", ""))
                        cap_def = "(Ninguna / Tarea General)"
                        t_puro = tit_actual
                        if " - " in tit_actual:
                            partes = tit_actual.split(" - ", 1)
                            if partes[0] in todas_las_capillas:
                                cap_def = partes[0]
                                t_puro = partes[1]

                        new_f_tarea = st.date_input("Fecha:", value=f_sel, key=f"f_ed_{id_ev}")
                        idx_cap_def = OPCIONES_CAPILLA_FORM.index(cap_def) if cap_def in OPCIONES_CAPILLA_FORM else 0
                        new_cap_opc = st.selectbox("Capilla (Opcional):", options=OPCIONES_CAPILLA_FORM, index=idx_cap_def, key=f"cap_ed_{id_ev}")
                        new_tit_input = st.text_input("Título / Tarea:", value=t_puro, key=f"tit_ed_{id_ev}")
                        
                        idx_cat_def = list(PALETA_COLORES.keys()).index(cat_ev) if cat_ev in PALETA_COLORES else 0
                        new_cat_t = st.selectbox("Situación / Color:", options=list(PALETA_COLORES.keys()), index=idx_cat_def, key=f"cat_ed_{id_ev}")
                        new_nota_t = st.text_area("Detalle adicional", value=str(ev.get("nota", "")), height=68, key=f"nota_ed_{id_ev}")
                        
                        ce1, ce2 = st.columns(2)
                        new_h_i = ce1.number_input("Inicio", min_value=7, max_value=20, value=int(ev.get("inicio", 8)), key=f"hi_ed_{id_ev}")
                        new_h_f = ce2.number_input("Fin", min_value=8, max_value=21, value=int(ev.get("fin", 12)), key=f"hf_ed_{id_ev}")

                        if st.form_submit_button("💾 Guardar", type="primary", use_container_width=True):
                            if new_tit_input.strip():
                                titulo_final = f"{new_cap_opc} - {new_tit_input.strip()}" if new_cap_opc != "(Ninguna / Tarea General)" else new_tit_input.strip()
                            else:
                                titulo_final = new_cap_opc if new_cap_opc != "(Ninguna / Tarea General)" else "Tarea General"

                            cell = ws_eventos.find(id_ev)
                            if cell:
                                row_n = cell.row
                                ws_eventos.update_cell(row_n, 2, titulo_final)
                                ws_eventos.update_cell(row_n, 3, new_f_tarea.strftime("%Y-%m-%d"))
                                ws_eventos.update_cell(row_n, 4, int(new_h_i))
                                ws_eventos.update_cell(row_n, 5, int(new_h_f))
                                ws_eventos.update_cell(row_n, 6, new_nota_t.strip())
                                ws_eventos.update_cell(row_n, 7, new_cat_t)
                                st.session_state["fecha_seleccionada"] = new_f_tarea
                                st.success("¡Tarea actualizada!")
                                st.rerun()

            with col_ev_del:
                if st.button("🗑️ Borrar", key=f"del_ev_{id_ev}", use_container_width=True):
                    cell = ws_eventos.find(id_ev)
                    if cell:
                        ws_eventos.delete_rows(cell.row)
                    st.rerun()

    st.divider()

    st.markdown("#### ➕ Agregar Nueva Tarea")
    with st.form("form_add_evento_col", clear_on_submit=True):
        f_tarea = st.date_input("Fecha:", value=f_sel)
        cap_opcional = st.selectbox("Capilla (Opcional):", options=OPCIONES_CAPILLA_FORM)
        tit_tarea_input = st.text_input("Título / Tarea:", placeholder="Ej: Limpieza profunda")
        cat_t = st.selectbox("Situación / Color:", options=list(PALETA_COLORES.keys()))
        nota_t = st.text_area("Detalle adicional", placeholder="Notas u observaciones...", height=68)
        
        c1, c2 = st.columns(2)
        h_i = c1.number_input("Inicio", min_value=7, max_value=20, value=8)
        h_f = c2.number_input("Fin", min_value=8, max_value=21, value=12)
        
        if st.form_submit_button("Guardar en Agenda", type="primary", use_container_width=True):
            if tit_tarea_input.strip():
                titulo_completo = f"{cap_opcional} - {tit_tarea_input.strip()}" if cap_opcional != "(Ninguna / Tarea General)" else tit_tarea_input.strip()
            else:
                titulo_completo = cap_opcional if cap_opcional != "(Ninguna / Tarea General)" else "Tarea General"

            ws_eventos.append_row([
                str(uuid.uuid4()),
                titulo_completo,
                f_tarea.strftime("%Y-%m-%d"),
                int(h_i),
                int(h_f),
                nota_t.strip(),
                cat_t
            ])
            st.session_state["fecha_seleccionada"] = f_tarea
            st.success("¡Tarea guardada con éxito!")
            st.rerun()

# ==========================================
# 2. CHECKLIST DIGITAL Y DESCARGA DE PLANILLA WORD
# ==========================================
with tab_checklist:
    st.header("📝 Checklist Digital de Control")
    
    try:
        with open("planilla_base.docx", "rb") as archivo_word:
            st.download_button(
                label="📥 Descargar Planilla Base (Word)",
                data=archivo_word,
                file_name="Planilla_Base_Capillas.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                use_container_width=True
            )
    except Exception:
        pass

    st.markdown("<br>", unsafe_allow_html=True)
    
    col_c1, col_c2 = st.columns([1, 1])
    with col_c1:
        capilla_trabajo = st.selectbox("Seleccionar Capilla:", todas_las_capillas, key="chk_cap_sel")
    with col_c2:
        tipo_checklist = st.radio("Tipo de Inspección:", ["🧹 Limpieza", "🌿 Jardinería"], horizontal=True, key="chk_tipo_sel")

    st.markdown(f"### Revisión: **{capilla_trabajo}** ({f_sel.strftime('%d/%m/%Y')})")
    
    if "Limpieza" in tipo_checklist:
        for cat, items in PDF_CHECKLIST_ITEMS.items():
            with st.expander(cat, expanded=True):
                for item in items:
                    st.checkbox(item, key=f"chk_item_{capilla_trabajo}_{item}")
                    st.text_input(f"Observación ({item})", key=f"obs_item_{capilla_trabajo}_{item}", placeholder="Detalles u observaciones...")
                    st.markdown("<hr style='margin: 8px 0; border-top: 1px dashed #cbd5e1;'>", unsafe_allow_html=True)
    else:
        with st.expander("🌿 Jardinería y Exteriores", expanded=True):
            for item in CHECKLIST_JARDINERIA_DEFAULT:
                st.checkbox(item, key=f"chk_jard_{capilla_trabajo}_{item}")
                st.text_input(f"Observación ({item})", key=f"obs_jard_{capilla_trabajo}_{item}", placeholder="Detalles u observaciones...")
                st.markdown("<hr style='margin: 8px 0; border-top: 1px dashed #cbd5e1;'>", unsafe_allow_html=True)

# ==========================================
# 3. RESUMEN DE CAPILLAS Y CONTROL DE INSPECCIÓN FOTOGRÁFICA
# ==========================================
with tab_capillas:
    st.header("⛪ Resumen de Capillas y Control de Inspección Fotográfica")

    # 🔍 LUPITA DE BÚSQUEDA
    buscar_capilla = st.text_input(
        "🔍 Buscar Capilla (escribí para filtrar la vista de abajo):",
        placeholder="Escribí el nombre de la capilla (ej: Goya)...",
        key="lupita_capillas"
    ).strip().lower()

    MESES_NOMBRES = {
        "01": "Enero", "02": "Febrero", "03": "Marzo", "04": "Abril", "05": "Mayo", "06": "Junio",
        "07": "Julio", "08": "Agosto", "09": "Septiembre", "10": "Octubre", "11": "Noviembre", "12": "Diciembre"
    }
    ESTADOS_CAPILLA = ["📥 Pendiente", "⚙️ En Proceso", "📸 Inspeccionada", "✅ Finalizada"]
    ZONAS_FOTOS = [
        "0-FACHADA",
        "1-VEREDAS",
        "2-CANTERO DE PUNTO FOCAL",
        "3-LATERALES Y FONDO",
        "4-CERCO OLÍMPICO",
        "5-DRENAJES",
        "6-GESTIÓN DE RESIDUOS"
    ]

    if "aviso_guardado" in st.session_state:
        st.success(st.session_state.pop("aviso_guardado"))

    registros_capillas = []
    if ws_resumen:
        try:
            registros_capillas = ws_resumen.get_all_values()[1:]
        except Exception:
            registros_capillas = []
    else:
        st.warning("⚠️ La hoja 'resumen_capillas' no está conectada o no existe en Google Sheets.")

    if "limpiar_visita" in st.session_state:
        st.session_state[st.session_state.pop("limpiar_visita")] = ""

    estado_por_capilla = {}
    visitas_por_capilla = {}
    checklist_por_capilla = {}  # capilla -> control de fotos del mes que se está viendo (se arma más abajo)
    checklist_crudo = {}        # capilla -> lo que hay guardado en la hoja (todos los meses)
    for n_fila, fila in enumerate(registros_capillas, start=2):
        if not fila or not fila[0].strip():
            continue
        nombre_cap = fila[0].strip()
        if len(fila) > 1 and fila[1].strip():
            estado_por_capilla[nombre_cap] = fila[1].strip()
        if len(fila) > 2 and fila[2].strip():
            visitas_por_capilla.setdefault(nombre_cap, []).append((n_fila, fila[2].strip()))
        if len(fila) > 3 and fila[3].strip():
            try:
                import json
                checklist_crudo[nombre_cap] = json.loads(fila[3].strip())
            except Exception:
                pass

    # ==================================================================
    # RESUMEN DEL MES + MENSAJE PARA WHATSAPP
    # ==================================================================
    import re
    import json
    META_VISITAS_MES = 4
    MAX_PRIORIDAD = 3

    try:
        from zoneinfo import ZoneInfo
        hoy_ar = datetime.now(ZoneInfo("America/Argentina/Buenos_Aires")).date()
    except Exception:
        hoy_ar = date.today()

    st.markdown("### 📊 Visitas del mes")
    col_mes, col_anio = st.columns(2)
    mes_sel = col_mes.selectbox(
        "Mes:", options=list(range(1, 13)), index=hoy_ar.month - 1,
        format_func=lambda n: MESES_NOMBRES[f"{n:02d}"], key="res_mes"
    )
    anio_sel = int(col_anio.number_input("Año:", min_value=2024, max_value=2100, value=hoy_ar.year, step=1, key="res_anio"))
    nombre_mes = MESES_NOMBRES[f"{mes_sel:02d}"]

    # ------------------------------------------------------------------
    # REINICIO MENSUAL: las visitas y las tildes del "Detalle por capilla" son las del mes
    # elegido arriba (por defecto, el mes actual). Cuando empieza un mes nuevo aparecen en blanco.
    # Lo de los meses anteriores NO se borra: sigue en la hoja y se ve eligiendo ese mes.
    # ------------------------------------------------------------------
    clave_periodo = f"{anio_sel}-{mes_sel:02d}"

    def fecha_de_visita(texto_v):
        coincide_f = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", texto_v)
        if not coincide_f:
            return None
        try:
            return date(int(coincide_f.group(3)), int(coincide_f.group(2)), int(coincide_f.group(1)))
        except ValueError:
            return None

    checklist_hist = {}   # capilla -> {"2026-11": {zona: {"ok":..., "obs":...}}, "2026-12": {...}}
    for cap_n, crudo in checklist_crudo.items():
        if not isinstance(crudo, dict):
            continue
        if isinstance(crudo.get("meses"), dict):
            checklist_hist[cap_n] = crudo["meses"]
        else:
            # Formato anterior (sin mes): se asigna al mes de la última visita de esa capilla
            fechas_cap = [fecha_de_visita(t) for _, t in visitas_por_capilla.get(cap_n, [])]
            fechas_cap = [fv for fv in fechas_cap if fv]
            if fechas_cap:
                ultima = max(fechas_cap)
                checklist_hist[cap_n] = {f"{ultima.year}-{ultima.month:02d}": crudo}
    checklist_por_capilla = {cap_n: hist.get(clave_periodo, {}) for cap_n, hist in checklist_hist.items()}

    fechas_mes = {}
    for cap in todas_las_capillas:
        fechas_set = set()
        for _, texto_v in visitas_por_capilla.get(cap, []):
            coincide = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", texto_v)
            if not coincide:
                continue
            try:
                fecha_v = date(int(coincide.group(3)), int(coincide.group(2)), int(coincide.group(1)))
            except ValueError:
                continue
            if fecha_v.month == mes_sel and fecha_v.year == anio_sel:
                fechas_set.add(fecha_v)
        fechas_mes[cap] = sorted(fechas_set)

    total_visitas = sum(len(v) for v in fechas_mes.values())
    cant_completas = sum(1 for v in fechas_mes.values() if len(v) >= META_VISITAS_MES)
    cant_sin_visitas = sum(1 for v in fechas_mes.values() if len(v) == 0)
    met1, met2, met3 = st.columns(3)
    met1.metric(f"Visitas en {nombre_mes}", total_visitas)
    met2.metric(f"Capillas con {META_VISITAS_MES}+ visitas", f"{cant_completas} de {len(todas_las_capillas)}")
    met3.metric("Capillas sin ninguna visita", cant_sin_visitas)

    for zona_r, caps_r in ZONAS_CAPILLAS.items():
        filas_tabla = []
        for cap in caps_r:
            if buscar_capilla and buscar_capilla not in cap.lower():
                continue
            n_vis = len(fechas_mes[cap])
            filas_tabla.append({
                "Capilla": cap,
                "Visitas": n_vis,
                "Estado": "✅ Completa" if n_vis >= META_VISITAS_MES else f"⚠️ Faltan {META_VISITAS_MES - n_vis}",
                "Fechas": ", ".join(fv.strftime("%d/%m") for fv in fechas_mes[cap]) or "—",
            })
        if filas_tabla:
            st.markdown(f"**📍 {zona_r}**")
            st.dataframe(pd.DataFrame(filas_tabla), hide_index=True, use_container_width=True)

    with st.expander("📲 Mensaje para WhatsApp", expanded=True):
        zonas_msg = st.multiselect(
            "Zonas a incluir:", options=list(ZONAS_CAPILLAS.keys()),
            default=list(ZONAS_CAPILLAS.keys()), key="msg_zonas"
        )
        incluir_sin_visitas = st.checkbox("Incluir las capillas que no tuvieron visitas", value=True, key="msg_sin_visitas")

        lineas_msg = [f"Buenas tardes, comparto el informe semanal de las capillas visitadas ({nombre_mes}):", ""]
        for zona_m, caps_m in ZONAS_CAPILLAS.items():
            if zona_m not in zonas_msg:
                continue
            caps_msg = [cap for cap in caps_m if incluir_sin_visitas or fechas_mes[cap]]
            if not caps_msg:
                continue
            lineas_msg.append(f"📍 {zona_m}")
            for cap in caps_msg:
                # Fotos que faltan (con su observación) y observaciones de las zonas que sí tienen foto
                chk_info = checklist_por_capilla.get(cap, {})
                faltantes_cap = []
                observaciones_cap = []
                for zf in ZONAS_FOTOS:
                    # Quita el número inicial (ej: "0-FACHADA" -> "FACHADA" -> "Fachada")
                    nombre_limpio = zf.split("-", 1)[1].title() if "-" in zf else zf.title()
                    datos_zf = chk_info.get(zf, {})
                    obs_zf = " ".join(str(datos_zf.get("obs", "")).split())   # una sola línea, sin espacios de más
                    if not datos_zf.get("ok", False):
                        faltantes_cap.append(f"{nombre_limpio}: {obs_zf}" if obs_zf else nombre_limpio)
                    elif obs_zf:
                        observaciones_cap.append(f"{nombre_limpio}: {obs_zf}")

                if fechas_mes[cap]:
                    fechas_txt = ", ".join(fv.strftime("%d/%m") for fv in fechas_mes[cap])
                    lineas_msg.append(f"- {cap}: Visitada ({fechas_txt})")
                else:
                    lineas_msg.append(f"- {cap}: Sin visitas")

                # Cada ítem va en su propia línea, uno debajo del otro
                if faltantes_cap:
                    lineas_msg.append("  FALTAN FOTOS:")
                    for item_falta in faltantes_cap:
                        lineas_msg.append(f"  • {item_falta}")
                if observaciones_cap:
                    lineas_msg.append("  OBSERVACIONES:")
                    for item_obs in observaciones_cap:
                        lineas_msg.append(f"  • {item_obs}")

            pendientes = sorted(
                [cap for cap in caps_msg if len(fechas_mes[cap]) < META_VISITAS_MES],
                key=lambda cap: len(fechas_mes[cap])
            )[:MAX_PRIORIDAD]
            if pendientes:
                lineas_msg.append("⚠️ Prioridad para la próxima semana: " + ", ".join(pendientes))
            else:
                lineas_msg.append("✅ Todas las capillas alcanzaron el mínimo de visitas")
            lineas_msg.append("")
        lineas_msg.append(
            f"📌 Recordatorio: Se requiere un mínimo de {META_VISITAS_MES} visitas mensuales por capilla. "
            "(este mensaje es automático, cualquier duda o consulta no dude en enviarnos un mensaje)"
        )
        mensaje_whatsapp = "\n".join(lineas_msg)

        st.code(mensaje_whatsapp, language=None)
        st.caption("Tocá el ícono de copiar (arriba a la derecha del recuadro) y pegalo en WhatsApp.")

    st.divider()
    st.markdown(f"### 🗂️ Detalle por capilla — {nombre_mes} {anio_sel}")
    st.caption("Cada mes empieza en blanco (sin visitas ni tildes). Para ver o corregir un mes anterior, elegilo arriba en «Mes».")

    for zona, caps_zona in ZONAS_CAPILLAS.items():
        caps_filtradas = [c for c in caps_zona if not buscar_capilla or buscar_capilla in c.lower()]
        if not caps_filtradas:
            continue

        st.subheader(f"📍 {zona}")
        for c in caps_filtradas:
            estado_actual = estado_por_capilla.get(c, ESTADOS_CAPILLA[0])
            visitas_todas = visitas_por_capilla.get(c, [])
            visitas = []   # solo las visitas del mes elegido
            for n_f_v, texto_f in visitas_todas:
                fv_cap = fecha_de_visita(texto_f)
                if fv_cap and fv_cap.month == mes_sel and fv_cap.year == anio_sel:
                    visitas.append((n_f_v, texto_f))
            chk_guardado = checklist_por_capilla.get(c, {})
            cumplidas_cnt = sum(1 for zf in ZONAS_FOTOS if chk_guardado.get(zf, {}).get("ok", False))

            esta_expandida = True if buscar_capilla else False

            with st.expander(f"⛪ {c} — {estado_actual} ({len(visitas)} visita/s | Fotos: {cumplidas_cnt}/{len(ZONAS_FOTOS)})", expanded=esta_expandida):
                if visitas:
                    st.markdown("**Visitas registradas:**")
                    for n_fila, texto_v in visitas:
                        col_txt, col_borrar = st.columns([6, 1])
                        col_txt.write(f"• {texto_v}")
                        if col_borrar.button("🗑️", key=f"del_vis_{zona}_{c}_{n_fila}", help="Borrar esta visita", use_container_width=True):
                            if ws_resumen is None:
                                st.error("⚠️ La hoja 'resumen_capillas' no está conectada.")
                            else:
                                try:
                                    rows = ws_resumen.get_all_values()
                                    fila_actual = rows[n_fila - 1] if n_fila <= len(rows) else []
                                    sigue_igual = (
                                        len(fila_actual) > 2
                                        and fila_actual[0].strip() == c
                                        and fila_actual[2].strip() == texto_v
                                    )
                                    if not sigue_igual:
                                        st.error("⚠️ La hoja cambió mientras tanto. Recargá la página e intentá de nuevo.")
                                    else:
                                        filas_de_la_capilla = [r for r in rows[1:] if r and r[0].strip() == c]
                                        if len(filas_de_la_capilla) <= 1:
                                            ws_resumen.update_cell(n_fila, 3, "")
                                        else:
                                            ws_resumen.delete_rows(n_fila)
                                        st.session_state["aviso_guardado"] = f"🗑️ Visita borrada de {c}: {texto_v}"
                                except Exception as e:
                                    st.error(f"Error al borrar: {e}")
                                else:
                                    st.rerun()
                else:
                    st.caption(f"Sin visitas registradas en {nombre_mes} {anio_sel}.")

                opciones_estado = ESTADOS_CAPILLA + ([estado_actual] if estado_actual not in ESTADOS_CAPILLA else [])
                col_est, col_vis = st.columns(2)
                nuevo_estado = col_est.selectbox(
                    "Estado:", options=opciones_estado, index=opciones_estado.index(estado_actual),
                    key=f"est_cap_{zona}_{c}"
                )
                nueva_visita = col_vis.text_input(
                    "Nueva visita (DD/MM/AAAA):", key=f"vis_cap_{zona}_{c}", placeholder="Ej: 02/11/2026"
                )

                # --- CONTROL DE FOTOS POR ZONA ---
                st.markdown("---")
                st.markdown("**📸 Control de Fotos y Requisitos por Zona:**")
                nuevo_chk_data = {}
                faltantes_msg = []
                for zf in ZONAS_FOTOS:
                    col_cb, col_obs = st.columns([2, 3])
                    prev_ok = chk_guardado.get(zf, {}).get("ok", False)
                    prev_obs = chk_guardado.get(zf, {}).get("obs", "")
                    
                    # Nombre limpio para mostrar en la interfaz (sin número)
                    nombre_zona_ui = zf.split("-", 1)[1].title() if "-" in zf else zf.title()
                    
                    es_ok = col_cb.checkbox(nombre_zona_ui, value=prev_ok, key=f"chk_{clave_periodo}_{zona}_{c}_{zf}")
                    obs_txt = col_obs.text_input(
                        "Motivo / Falta:", value=prev_obs, label_visibility="collapsed",
                        placeholder="Observación (si falta o no cumple)", key=f"obs_{clave_periodo}_{zona}_{c}_{zf}"
                    )
                    nuevo_chk_data[zf] = {"ok": es_ok, "obs": obs_txt.strip()}
                    if not es_ok:
                        detalle_falta = f" ({obs_txt.strip()})" if obs_txt.strip() else " (falta foto / revisar)"
                        faltantes_msg.append(f"• {nombre_zona_ui}{detalle_falta}")

                if faltantes_msg:
                    with st.expander("📋 Mensaje listo para reclamar fotos faltantes", expanded=False):
                        texto_reclamo = (
                            f"Hola, de la capilla *{c}* están faltando o hay observaciones en las siguientes fotos:\n"
                            + "\n".join(faltantes_msg)
                            + "\nPor favor enviar cuando puedan. ¡Gracias!"
                        )
                        st.code(texto_reclamo, language=None)

                if st.button("💾 Guardar Cambios", key=f"btn_save_cap_{zona}_{c}", type="primary", use_container_width=True):
                    if ws_resumen is None:
                        st.error("⚠️ La hoja 'resumen_capillas' no está conectada o no existe en Google Sheets.")
                    else:
                        visita_txt = nueva_visita.strip()
                        fecha_ok = None
                        if visita_txt:
                            try:
                                fecha_ok = datetime.strptime(visita_txt, "%d/%m/%Y")
                            except ValueError:
                                fecha_ok = False

                        if fecha_ok is False:
                            st.error("❌ Escribí la fecha así: DD/MM/AAAA (ejemplo: 02/11/2026).")
                        else:
                            try:
                                hist_nuevo = dict(checklist_hist.get(c, {}))
                                hist_nuevo[clave_periodo] = nuevo_chk_data
                                chk_json = json.dumps({"meses": hist_nuevo}, ensure_ascii=False)
                                rows = ws_resumen.get_all_values()
                                cambios = []
                                for i, row in enumerate(rows[1:], start=2):
                                    if len(row) > 0 and row[0].strip() == c:
                                        cambios.append({"range": f"B{i}", "values": [[nuevo_estado]]})
                                        cambios.append({"range": f"D{i}", "values": [[chk_json]]})
                                if cambios:
                                    ws_resumen.batch_update(cambios)

                                if fecha_ok:
                                    fecha_txt = fecha_ok.strftime("%d/%m/%Y")
                                    visita_final = f"{fecha_txt} (por {st.session_state['usuario_actual']})"
                                    if visita_final in [t for _, t in visitas_todas]:
                                        st.session_state["aviso_guardado"] = f"ℹ️ La visita {visita_final} ya estaba registrada en {c}; no se duplicó."
                                    else:
                                        ws_resumen.append_row([c, nuevo_estado, visita_final, chk_json])
                                        mes_txt = MESES_NOMBRES[fecha_ok.strftime("%m")]
                                        st.session_state["aviso_guardado"] = f"✅ Visita del {fecha_txt} guardada en {c} (mes de {mes_txt})."
                                    st.session_state["limpiar_visita"] = f"vis_cap_{zona}_{c}"
                                else:
                                    if not cambios:
                                        ws_resumen.append_row([c, nuevo_estado, "", chk_json])
                                    st.session_state["aviso_guardado"] = f"✅ Datos y control fotográfico de {c} guardados."
                            except Exception as e:
                                st.error(f"Error detallado al guardar: {e}")
                            else:
                                st.rerun()
# ==========================================
# 4. RECORDATORIOS RÁPIDOS (100% NATIVO Y ESTABLE)
# ==========================================
with tab_recordatorios:
    st.header("📌 Recordatorios Rápidos")
    
    try:
        recs_gsheets = ws_recordatorios.get_all_records()
    except Exception:
        recs_gsheets = []

    COLORES_URGENCIA_LISTA = [
        "💓 Urgente / Importante",
        "💛 Normal",
        "💚 Poco Urgente / Rutinario"
    ]

    with st.form("form_add_rec", clear_on_submit=True):
        st.markdown("**Nuevo Recordatorio**")
        titulo_rec_input = st.text_input("Título principal:", placeholder="Ej: Compra de materiales, Tarea general...")
        nota_rec_input = st.text_area("Nota / Detalle adicional:", placeholder="Escribí los detalles acá...", height=70)
        prio_rec = st.selectbox("Nivel de Urgencia:", options=COLORES_URGENCIA_LISTA)
        
        if st.form_submit_button("📌 Guardar Recordatorio", type="primary", use_container_width=True):
            if titulo_rec_input.strip():
                ws_recordatorios.append_row([
                    str(uuid.uuid4()), 
                    titulo_rec_input.strip(), 
                    nota_rec_input.strip(), 
                    prio_rec, 
                    datetime.now().strftime("%Y-%m-%d %H:%M"),
                    st.session_state["usuario_actual"]
                ])
                st.success("¡Recordatorio guardado!")
                st.rerun()

    st.divider()

    if not recs_gsheets:
        st.info("No hay recordatorios pendientes.")
    else:
        def peso_prioridad(p):
            p_str = str(p)
            if "Urgente" in p_str:
                return 1
            elif "Normal" in p_str:
                return 2
            return 3

        recs_ordenados = sorted(
            recs_gsheets, 
            key=lambda x: (peso_prioridad(str(x.get('prioridad') or x.get('Prioridad', ''))), str(x.get('fecha') or x.get('Fecha', ''))), 
            reverse=False
        )

        for r in recs_ordenados:
            vals = list(r.values()) if isinstance(r, dict) else []
            id_rec = str(r.get('id') or r.get('ID') or (vals[0] if len(vals) > 0 else ''))
            titulo_rec = str(r.get('titulo') or r.get('Titulo') or r.get('texto') or (vals[1] if len(vals) > 1 else 'Sin título'))
            nota_rec = str(r.get('nota') or r.get('Nota') or r.get('observacion') or (vals[2] if len(vals) > 2 else ''))
            prio_val = str(r.get('prioridad') or r.get('Prioridad') or (vals[3] if len(vals) > 3 else '💛 Normal'))
            fecha_val = str(r.get('fecha') or r.get('Fecha') or (vals[4] if len(vals) > 4 else ''))
            autor_val = str(vals[5] if len(vals) > 5 else '')

            with st.container(border=True):
                st.subheader(f"📌 {titulo_rec}")
                if nota_rec:
                    st.write(nota_rec)
                
                info_pie = f"Prioridad: **{prio_val}**"
                if fecha_val:
                    info_pie += f" | 📅 {fecha_val}"
                if autor_val:
                    info_pie += f" | 👤 {autor_val}"
                st.caption(info_pie)

                col_ed_rec, col_del_rec = st.columns([1, 1])
                with col_ed_rec:
                    with st.popover("✏️ Editar", use_container_width=True):
                        st.markdown("**Editar Recordatorio**")
                        with st.form(key=f"form_edit_rec_{id_rec}"):
                            new_tit = st.text_input("Título:", value=titulo_rec, key=f"t_ed_{id_rec}")
                            new_nota = st.text_area("Nota:", value=nota_rec, key=f"n_ed_{id_rec}")
                            idx_p = COLORES_URGENCIA_LISTA.index(prio_val) if prio_val in COLORES_URGENCIA_LISTA else 1
                            new_prio = st.selectbox("Urgencia:", options=COLORES_URGENCIA_LISTA, index=idx_p, key=f"p_ed_{id_rec}")

                            if st.form_submit_button("💾 Guardar", type="primary", use_container_width=True):
                                cell = ws_recordatorios.find(id_rec)
                                if cell:
                                    row_n = cell.row
                                    ws_recordatorios.update_cell(row_n, 2, new_tit.strip())
                                    ws_recordatorios.update_cell(row_n, 3, new_nota.strip())
                                    ws_recordatorios.update_cell(row_n, 4, new_prio)
                                    st.success("¡Actualizado!")
                                    st.rerun()

                with col_del_rec:
                    if st.button("🗑️ Eliminar", key=f"del_rec_{id_rec}", use_container_width=True):
                        cell = ws_recordatorios.find(id_rec)
                        if cell:
                            ws_recordatorios.delete_rows(cell.row)
                        st.rerun()

# ==========================================
# 5. GMAIL
# ==========================================
with tab_gmail:
    st.header("✉️ Seguimiento de Correos y Gestiones (Gmail)")
    
    registros_gmail = []
    if ws_gmail:
        try:
            registros_gmail = ws_gmail.get_all_records()
        except Exception:
            registros_gmail = []

    ETAPAS_OPCIONES = [
        "Pendiente de aprobacion",
        "Aprobado",
        "Pendiente",
        "Pendiente respuesta",
        "Facturado",
        "No facturado"
    ]
    TRABAJO_OPCIONES = ["", "SI", "NO"]

    MESES_NOMBRES_DICT = {
        "01": "Enero", "02": "Febrero", "03": "Marzo", "04": "Abril", "05": "Mayo", "06": "Junio",
        "07": "Julio", "08": "Agosto", "09": "Septiembre", "10": "Octubre", "11": "Noviembre", "12": "Diciembre"
    }

    if registros_gmail:
        # Función para ordenar estrictamente por fecha cronológica (soporta / y -)
        def ordenar_registros_por_fecha(lista_regs):
            def extraer_fecha(row):
                for k, v in row.items():
                    if "fecha" in str(k).lower():
                        val_str = str(v).strip().replace("-", "/")
                        if val_str:
                            dt = pd.to_datetime(val_str, dayfirst=True, errors='coerce')
                            if pd.notnull(dt):
                                return dt
                return pd.Timestamp.max
            return sorted(lista_regs, key=extraer_fecha)

        registros_gmail_ordenados = ordenar_registros_por_fecha(registros_gmail)

        # --- SECCIÓN DE DESCARGA GENERAL CON FILTRO DE MESES ---
        st.markdown("### 📥 Descarga de Planilla General Personalizada")
        st.caption("Elegí los meses que querés incluir juntos en un mismo Excel:")

        meses_disponibles_lista = ["Noviembre", "Diciembre", "Octubre", "Septiembre", "Agosto", "Julio", "Junio", "Mayo", "Abril", "Marzo", "Febrero", "Enero", "Sin Fecha / Otros"]
        
        # Multiselect con Noviembre y Diciembre seleccionados por defecto
        meses_elegidos_gen = st.multiselect(
            "Meses para el Excel General:",
            options=meses_disponibles_lista,
            default=["Noviembre", "Diciembre"],
            key="multiselect_meses_gen"
        )

        # Agrupar registros por mes primero
        registros_por_mes = {}
        for row_g in registros_gmail_ordenados:
            fecha_str = ""
            for k, v in row_g.items():
                if "fecha" in str(k).lower():
                    fecha_str = str(v).strip()
                    break
            
            mes_key = "Sin Fecha / Otros"
            coincide_mes = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})", fecha_str)
            if coincide_mes:
                nro_mes = coincide_mes.group(2).zfill(2)
                if nro_mes in MESES_NOMBRES_DICT:
                    mes_key = MESES_NOMBRES_DICT[nro_mes]
            else:
                fecha_lower = fecha_str.lower()
                for num_m, nom_m in MESES_NOMBRES_DICT.items():
                    if nom_m.lower() in fecha_lower:
                        mes_key = nom_m
                        break
            
            registros_por_mes.setdefault(mes_key, []).append(row_g)

        # Filtrar solo los registros de los meses tildados en el multiselect
        registros_para_general = []
        for m_sel in meses_elegidos_gen:
            if m_sel in registros_por_mes:
                registros_para_general.extend(registros_por_mes[m_sel])

        # Ordenar el consolidado general resultante por fecha
        registros_para_general = ordenar_registros_por_fecha(registros_para_general)

        if registros_para_general:
            df_general = pd.DataFrame(registros_para_general)
            cols_del_gen = [c for c in ["id", "estado_financiero"] if c in df_general.columns]
            if cols_del_gen:
                df_general = df_general.drop(columns=cols_del_gen)

            buf_general = io.BytesIO()
            with pd.ExcelWriter(buf_general, engine="xlsxwriter") as writer:
                df_general.to_excel(writer, sheet_name="Gmail_Consolidado", index=False)

            st.download_button(
                label=f"📊 Descargar Excel Consolidado ({len(meses_elegidos_gen)} meses seleccionados)",
                data=buf_general.getvalue(),
                file_name=f"Reporte_Gmail_Consolidado_{datetime.now().strftime('%Y-%m-%d')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                type="primary"
            )
        else:
            st.warning("⚠️ No hay registros en los meses seleccionados para generar el Excel.")
        
        st.divider()

        # --- SECCIONES Y BOTONES DE DESCARGA POR CADA MES INDIVIDUAL ---
        st.markdown("### 📊 Descarga de Planillas por Mes Individual")
        
        for mes_nom in meses_disponibles_lista:
            lista_mes = registros_por_mes.get(mes_nom, [])
            if not lista_mes and mes_nom not in ["Noviembre", "Diciembre"]:
                continue
                
            with st.expander(f"📁 Planilla de {mes_nom} ({len(lista_mes)} registros)", expanded=(mes_nom in ["Noviembre", "Diciembre"])):
                if lista_mes:
                    df_m = pd.DataFrame(lista_mes)
                    cols_del = [c for c in ["id", "estado_financiero"] if c in df_m.columns]
                    if cols_del:
                        df_m = df_m.drop(columns=cols_del)
                    st.dataframe(df_m, use_container_width=True, hide_index=True)

                    sheet_name_seguro = f"Gmail_{mes_nom}".replace("/", "-").replace(" ", "_")[:31]

                    buf_m = io.BytesIO()
                    with pd.ExcelWriter(buf_m, engine="xlsxwriter") as writer:
                        df_m.to_excel(writer, sheet_name=sheet_name_seguro, index=False)

                    st.download_button(
                        label=f"📊 Descargar Planilla de {mes_nom} en Excel (.xlsx)",
                        data=buf_m.getvalue(),
                        file_name=f"Reporte_Gmail_{mes_nom.replace(' ', '_')}_{datetime.now().strftime('%Y-%m-%d')}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True,
                        type="secondary"
                    )
                else:
                    st.info(f"No hay registros para {mes_nom}.")

        st.divider()

        # --- GESTIÓN Y EDICIÓN ---
        st.markdown("#### ⚙️ Gestionar / Actualizar Registros (Organizados por Mes)")
        
        for mes_nombre, lista_regs in sorted(registros_por_mes.items()):
            if not lista_regs:
                continue

            with st.expander(f"📅 Gestión Mes: {mes_nombre} ({len(lista_regs)} registros)", expanded=(mes_nombre == "Diciembre")):
                for row_g in lista_regs:
                    real_idx = registros_gmail.index(row_g)
                    id_g = str(row_g.get("id", real_idx))
                    asunto_v = str(row_g.get("asunto", ""))
                    etapa_preview = str(row_g.get("etapa_proceso", "Sin etapa"))
                    ot_preview = str(row_g.get("nro_ot", ""))
                    
                    clave_fecha_real = "FECHA DE ENVIO DE PRESUPUESTO"
                    for k in row_g.keys():
                        if "fecha" in str(k).lower():
                            clave_fecha_real = k
                            break

                    titulo_exp = f"✉️ {asunto_v or 'Sin Asunto'} | OT: {ot_preview or 'S/N'} ({etapa_preview})"
                    
                    with st.expander(titulo_exp, expanded=False):
                        with st.form(key=f"form_edit_gmail_{id_g}_{real_idx}"):
                            e_asunto = st.text_input("Asunto:", value=asunto_v, key=f"asunto_g_{id_g}_{real_idx}")
                            
                            col_e0, col_e1 = st.columns(2)
                            e_nro_ot = col_e0.text_input("Nro OT:", value=ot_preview, key=f"ot_g_{id_g}_{real_idx}")
                            e_fecha_presup = col_e1.text_input("Fecha de Envío de Presupuesto:", value=str(row_g.get(clave_fecha_real, "")), key=f"fpres_g_{id_g}_{real_idx}")
                            
                            col_e2, col_e3 = st.columns(2)
                            val_trab_actual = str(row_g.get("TRABAJOS REALIZADOS", row_g.get("Trabajo realizado", ""))).strip().upper()
                            opciones_trab_edit = TRABAJO_OPCIONES + ([val_trab_actual] if val_trab_actual and val_trab_actual not in TRABAJO_OPCIONES else [])
                            idx_trab = opciones_trab_edit.index(val_trab_actual) if val_trab_actual in opciones_trab_edit else 0
                            e_trabajo = col_e2.selectbox("TRABAJOS REALIZADOS", options=opciones_trab_edit, index=idx_trab, key=f"trab_g_{id_g}_{real_idx}")
                            e_inversion = col_e3.text_input("Inversión:", value=str(row_g.get("INVERSION", "")), key=f"inv_g_{id_g}_{real_idx}")
                            
                            col_e4, col_e5 = st.columns(2)
                            e_valor_presup = col_e4.text_input("Valor del Presupuesto:", value=str(row_g.get("VALOR DEL PRESUPUESTO", "")), key=f"vpres_g_{id_g}_{real_idx}")
                            
                            val_etapa_actual = str(row_g.get("etapa_proceso", "Pendiente de aprobacion")).strip()
                            opciones_etapa_edit = ETAPAS_OPCIONES + ([val_etapa_actual] if val_etapa_actual and val_etapa_actual not in ETAPAS_OPCIONES else [])
                            idx_etapa = opciones_etapa_edit.index(val_etapa_actual) if val_etapa_actual in opciones_etapa_edit else 0
                            e_etapa = col_e5.selectbox("Etapa Proceso:", options=opciones_etapa_edit, index=idx_etapa, key=f"etapa_g_{id_g}_{real_idx}")

                            e_observaciones = st.text_area("OBSERVACIONES:", value=str(row_g.get("OBSERVACIONES", row_g.get("observaciones", ""))), key=f"obs_g_{id_g}_{real_idx}")

                            col_ge1, col_ge2 = st.columns(2)
                            if col_ge1.form_submit_button("💾 Guardar Cambios", type="primary", use_container_width=True):
                                if ws_gmail:
                                    try:
                                        rows_all = ws_gmail.get_all_values()
                                        fila_encontrada = False
                                        for i_r, rw in enumerate(rows_all[1:], start=2):
                                            if rw and len(rw) > 0 and rw[0].strip() == asunto_v.strip():
                                                ws_gmail.update_cell(i_r, 1, e_asunto.strip())
                                                ws_gmail.update_cell(i_r, 2, e_nro_ot.strip())
                                                ws_gmail.update_cell(i_r, 3, e_fecha_presup.strip())
                                                ws_gmail.update_cell(i_r, 4, e_trabajo.strip())
                                                ws_gmail.update_cell(i_r, 5, e_inversion.strip())
                                                ws_gmail.update_cell(i_r, 6, e_valor_presup.strip())
                                                ws_gmail.update_cell(i_r, 7, e_etapa.strip())
                                                ws_gmail.update_cell(i_r, 8, e_observaciones.strip())
                                                fila_encontrada = True
                                                break
                                        if fila_encontrada:
                                            st.success("¡Registro actualizado!")
                                            st.rerun()
                                    except Exception as err_upd:
                                        st.error(f"Error: {err_upd}")
                            
                            if col_ge2.form_submit_button("🗑️ Borrar Registro", use_container_width=True):
                                if ws_gmail:
                                    try:
                                        rows_all = ws_gmail.get_all_values()
                                        for i_r, rw in enumerate(rows_all[1:], start=2):
                                            if rw and len(rw) > 0 and rw[0].strip() == asunto_v.strip():
                                                ws_gmail.delete_rows(i_r)
                                                st.success("¡Borrado!")
                                                st.rerun()
                                    except Exception as err_del:
                                        st.error(f"Error: {err_del}")
    else:
        st.info("No hay registros en el seguimiento de Gmail.")

    st.divider()

    # --- FORMULARIO NUEVO REGISTRO ---
    st.markdown("#### ➕ Agregar Nuevo Registro de Gmail")
    with st.form("form_add_gmail_completo", clear_on_submit=True):
        nuevo_asunto = st.text_input("Asunto:")
        cg0, cg1 = st.columns(2)
        nuevo_nro_ot = cg0.text_input("Nro OT:")
        nueva_fecha_presup = cg1.text_input("Fecha de Envío de Presupuesto (ej: 02/12/2026):")
        
        cg2, cg3 = st.columns(2)
        nuevo_trabajo = cg2.selectbox("TRABAJOS REALIZADOS", options=["", "SI", "NO"], index=0)
        nueva_inversion = cg3.text_input("Inversión:")
        
        cg4, cg5 = st.columns(2)
        nuevo_valor_presup = cg4.text_input("Valor del Presupuesto:")
        nueva_etapa = cg5.selectbox("Etapa Proceso:", options=ETAPAS_OPCIONES, index=0)
        nuevo_observaciones = st.text_area("OBSERVACIONES:")

        if st.form_submit_button("Guardar Nuevo Registro", type="primary", use_container_width=True):
            if ws_gmail:
                ws_gmail.append_row([
                    nuevo_asunto.strip(),
                    nuevo_nro_ot.strip(),
                    nueva_fecha_presup.strip(),
                    nuevo_trabajo.strip(),
                    nueva_inversion.strip(),
                    nuevo_valor_presup.strip(),
                    nueva_etapa.strip(),
                    nuevo_observaciones.strip()
                ])
                st.success("¡Guardado con éxito!")
                st.rerun()
# ==========================================
# 5. GMAIL
# ==========================================
with tab_gmail:
    st.header("✉️ Seguimiento de Correos y Gestiones (Gmail)")
    
    registros_gmail = []
    if ws_gmail:
        try:
            registros_gmail = ws_gmail.get_all_records()
        except Exception:
            registros_gmail = []

    ETAPAS_OPCIONES = [
        "Pendiente de aprobacion",
        "Aprobado",
        "Pendiente",
        "Pendiente respuesta",
        "Facturado",
        "No facturado"
    ]
    TRABAJO_OPCIONES = ["", "SI", "NO"]

    MESES_NOMBRES_DICT = {
        "01": "Enero", "02": "Febrero", "03": "Marzo", "04": "Abril", "05": "Mayo", "06": "Junio",
        "07": "Julio", "08": "Agosto", "09": "Septiembre", "10": "Octubre", "11": "Noviembre", "12": "Diciembre"
    }

    if registros_gmail:
        def ordenar_registros_por_fecha(lista_regs):
            def extraer_fecha(row):
                for k, v in row.items():
                    if "fecha" in str(k).lower():
                        val_str = str(v).strip().replace("-", "/")
                        if val_str:
                            dt = pd.to_datetime(val_str, dayfirst=True, errors='coerce')
                            if pd.notnull(dt):
                                return dt
                return pd.Timestamp.max
            return sorted(lista_regs, key=extraer_fecha)

        registros_gmail_ordenados = ordenar_registros_por_fecha(registros_gmail)

        # --- SECCIÓN DE DESCARGA GENERAL CON FILTRO DE MESES ---
        st.markdown("### 📥 Descarga de Planilla General Personalizada")
        st.caption("Elegí los meses que querés incluir juntos en un mismo Excel:")

        meses_disponibles_lista = ["Noviembre", "Diciembre", "Octubre", "Septiembre", "Agosto", "Julio", "Junio", "Mayo", "Abril", "Marzo", "Febrero", "Enero", "Sin Fecha / Otros"]
        
        meses_elegidos_gen = st.multiselect(
            "Meses para el Excel General:",
            options=meses_disponibles_lista,
            default=["Noviembre", "Diciembre"],
            key="multiselect_meses_gen"
        )

        registros_por_mes = {}
        for row_g in registros_gmail_ordenados:
            fecha_str = ""
            for k, v in row_g.items():
                if "fecha" in str(k).lower():
                    fecha_str = str(v).strip()
                    break
            
            mes_key = "Sin Fecha / Otros"
            coincide_mes = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})", fecha_str)
            if coincide_mes:
                nro_mes = coincide_mes.group(2).zfill(2)
                if nro_mes in MESES_NOMBRES_DICT:
                    mes_key = MESES_NOMBRES_DICT[nro_mes]
            else:
                fecha_lower = fecha_str.lower()
                for num_m, nom_m in MESES_NOMBRES_DICT.items():
                    if nom_m.lower() in fecha_lower:
                        mes_key = nom_m
                        break
            
            registros_por_mes.setdefault(mes_key, []).append(row_g)

        registros_para_general = []
        for m_sel in meses_elegidos_gen:
            if m_sel in registros_por_mes:
                registros_para_general.extend(registros_por_mes[m_sel])

        registros_para_general = ordenar_registros_por_fecha(registros_para_general)

        if registros_para_general:
            df_general = pd.DataFrame(registros_para_general)
            cols_del_gen = [c for c in ["id", "estado_financiero"] if c in df_general.columns]
            if cols_del_gen:
                df_general = df_general.drop(columns=cols_del_gen)

            buf_general = io.BytesIO()
            with pd.ExcelWriter(buf_general, engine="xlsxwriter") as writer:
                df_general.to_excel(writer, sheet_name="Gmail_Consolidado", index=False)

            st.download_button(
                label=f"📊 Descargar Excel Consolidado ({len(meses_elegidos_gen)} meses seleccionados)",
                data=buf_general.getvalue(),
                file_name=f"Reporte_Gmail_Consolidado_{datetime.now().strftime('%Y-%m-%d')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                type="primary"
            )
        else:
            st.warning("⚠️ No hay registros en los meses seleccionados para generar el Excel.")
        
        st.divider()

        # --- SECCIONES Y BOTONES DE DESCARGA POR CADA MES INDIVIDUAL ---
        st.markdown("### 📊 Descarga de Planillas por Mes Individual")
        
        for mes_nom in meses_disponibles_lista:
            lista_mes = registros_por_mes.get(mes_nom, [])
            if not lista_mes and mes_nom not in ["Noviembre", "Diciembre"]:
                continue
                
            with st.expander(f"📁 Planilla de {mes_nom} ({len(lista_mes)} registros)", expanded=(mes_nom in ["Noviembre", "Diciembre"])):
                if lista_mes:
                    df_m = pd.DataFrame(lista_mes)
                    cols_del = [c for c in ["id", "estado_financiero"] if c in df_m.columns]
                    if cols_del:
                        df_m = df_m.drop(columns=cols_del)
                    st.dataframe(df_m, use_container_width=True, hide_index=True)

                    sheet_name_seguro = f"Gmail_{mes_nom}".replace("/", "-").replace(" ", "_")[:31]

                    buf_m = io.BytesIO()
                    with pd.ExcelWriter(buf_m, engine="xlsxwriter") as writer:
                        df_m.to_excel(writer, sheet_name=sheet_name_seguro, index=False)

                    st.download_button(
                        label=f"📊 Descargar Planilla de {mes_nom} en Excel (.xlsx)",
                        data=buf_m.getvalue(),
                        file_name=f"Reporte_Gmail_{mes_nom.replace(' ', '_')}_{datetime.now().strftime('%Y-%m-%d')}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True,
                        type="secondary",
                        key=f"dl_gmail_ind_{mes_nom}"
                    )
                else:
                    st.info(f"No hay registros para {mes_nom}.")

        st.divider()

        # --- GESTIÓN Y EDICIÓN (CON CLAVES 100% ÚNICAS) ---
        st.markdown("#### ⚙️ Gestionar / Actualizar Registros (Organizados por Mes)")
        
        for mes_nombre, lista_regs in sorted(registros_por_mes.items()):
            if not lista_regs:
                continue

            with st.expander(f"📅 Gestión Mes: {mes_nombre} ({len(lista_regs)} registros)", expanded=(mes_nombre == "Diciembre")):
                for idx_local, row_g in enumerate(lista_regs):
                    real_idx = registros_gmail.index(row_g)
                    id_g = str(row_g.get("id", real_idx))
                    clave_unica = f"{mes_nombre}_{idx_local}_{id_g}_{real_idx}"
                    
                    asunto_v = str(row_g.get("asunto", ""))
                    etapa_preview = str(row_g.get("etapa_proceso", "Sin etapa"))
                    ot_preview = str(row_g.get("nro_ot", ""))
                    
                    clave_fecha_real = "FECHA DE ENVIO DE PRESUPUESTO"
                    for k in row_g.keys():
                        if "fecha" in str(k).lower():
                            clave_fecha_real = k
                            break

                    titulo_exp = f"✉️ {asunto_v or 'Sin Asunto'} | OT: {ot_preview or 'S/N'} ({etapa_preview})"
                    
                    with st.expander(titulo_exp, expanded=False):
                        with st.form(key=f"form_edit_gmail_{clave_unica}"):
                            e_asunto = st.text_input("Asunto:", value=asunto_v, key=f"asunto_g_{clave_unica}")
                            
                            col_e0, col_e1 = st.columns(2)
                            e_nro_ot = col_e0.text_input("Nro OT:", value=ot_preview, key=f"ot_g_{clave_unica}")
                            e_fecha_presup = col_e1.text_input("Fecha de Envío de Presupuesto:", value=str(row_g.get(clave_fecha_real, "")), key=f"fpres_g_{clave_unica}")
                            
                            col_e2, col_e3 = st.columns(2)
                            val_trab_actual = str(row_g.get("TRABAJOS REALIZADOS", row_g.get("Trabajo realizado", ""))).strip().upper()
                            opciones_trab_edit = TRABAJO_OPCIONES + ([val_trab_actual] if val_trab_actual and val_trab_actual not in TRABAJO_OPCIONES else [])
                            idx_trab = opciones_trab_edit.index(val_trab_actual) if val_trab_actual in opciones_trab_edit else 0
                            e_trabajo = col_e2.selectbox("TRABAJOS REALIZADOS", options=opciones_trab_edit, index=idx_trab, key=f"trab_g_{clave_unica}")
                            e_inversion = col_e3.text_input("Inversión:", value=str(row_g.get("INVERSION", "")), key=f"inv_g_{clave_unica}")
                            
                            col_e4, col_e5 = st.columns(2)
                            e_valor_presup = col_e4.text_input("Valor del Presupuesto:", value=str(row_g.get("VALOR DEL PRESUPUESTO", "")), key=f"vpres_g_{clave_unica}")
                            
                            val_etapa_actual = str(row_g.get("etapa_proceso", "Pendiente de aprobacion")).strip()
                            opciones_etapa_edit = ETAPAS_OPCIONES + ([val_etapa_actual] if val_etapa_actual and val_etapa_actual not in ETAPAS_OPCIONES else [])
                            idx_etapa = opciones_etapa_edit.index(val_etapa_actual) if val_etapa_actual in opciones_etapa_edit else 0
                            e_etapa = col_e5.selectbox("Etapa Proceso:", options=opciones_etapa_edit, index=idx_etapa, key=f"etapa_g_{clave_unica}")

                            e_observaciones = st.text_area("OBSERVACIONES:", value=str(row_g.get("OBSERVACIONES", row_g.get("observaciones", ""))), key=f"obs_g_{clave_unica}")

                            col_ge1, col_ge2 = st.columns(2)
                            if col_ge1.form_submit_button("💾 Guardar Cambios", type="primary", use_container_width=True):
                                if ws_gmail:
                                    try:
                                        rows_all = ws_gmail.get_all_values()
                                        fila_encontrada = False
                                        for i_r, rw in enumerate(rows_all[1:], start=2):
                                            if rw and len(rw) > 0 and rw[0].strip() == asunto_v.strip():
                                                ws_gmail.update_cell(i_r, 1, e_asunto.strip())
                                                ws_gmail.update_cell(i_r, 2, e_nro_ot.strip())
                                                ws_gmail.update_cell(i_r, 3, e_fecha_presup.strip())
                                                ws_gmail.update_cell(i_r, 4, e_trabajo.strip())
                                                ws_gmail.update_cell(i_r, 5, e_inversion.strip())
                                                ws_gmail.update_cell(i_r, 6, e_valor_presup.strip())
                                                ws_gmail.update_cell(i_r, 7, e_etapa.strip())
                                                ws_gmail.update_cell(i_r, 8, e_observaciones.strip())
                                                fila_encontrada = True
                                                break
                                        if fila_encontrada:
                                            st.success("¡Registro actualizado!")
                                            st.rerun()
                                    except Exception as err_upd:
                                        st.error(f"Error: {err_upd}")
                            
                            if col_ge2.form_submit_button("🗑️ Borrar Registro", use_container_width=True):
                                if ws_gmail:
                                    try:
                                        rows_all = ws_gmail.get_all_values()
                                        for i_r, rw in enumerate(rows_all[1:], start=2):
                                            if rw and len(rw) > 0 and rw[0].strip() == asunto_v.strip():
                                                ws_gmail.delete_rows(i_r)
                                                st.success("¡Borrado!")
                                                st.rerun()
                                    except Exception as err_del:
                                        st.error(f"Error: {err_del}")
    else:
        st.info("No hay registros en el seguimiento de Gmail.")

    st.divider()

    # --- FORMULARIO NUEVO REGISTRO ---
    st.markdown("#### ➕ Agregar Nuevo Registro de Gmail")
    with st.form("form_add_gmail_completo", clear_on_submit=True):
        nuevo_asunto = st.text_input("Asunto:")
        cg0, cg1 = st.columns(2)
        nuevo_nro_ot = cg0.text_input("Nro OT:")
        nueva_fecha_presup = cg1.text_input("Fecha de Envío de Presupuesto (ej: 02/12/2026):")
        
        cg2, cg3 = st.columns(2)
        nuevo_trabajo = cg2.selectbox("TRABAJOS REALIZADOS", options=["", "SI", "NO"], index=0)
        nueva_inversion = cg3.text_input("Inversión:")
        
        cg4, cg5 = st.columns(2)
        nuevo_valor_presup = cg4.text_input("Valor del Presupuesto:")
        nueva_etapa = cg5.selectbox("Etapa Proceso:", options=ETAPAS_OPCIONES, index=0)
        nuevo_observaciones = st.text_area("OBSERVACIONES:")

        if st.form_submit_button("Guardar Nuevo Registro", type="primary", use_container_width=True):
            if ws_gmail:
                ws_gmail.append_row([
                    nuevo_asunto.strip(),
                    nuevo_nro_ot.strip(),
                    nueva_fecha_presup.strip(),
                    nuevo_trabajo.strip(),
                    nueva_inversion.strip(),
                    nuevo_valor_presup.strip(),
                    nueva_etapa.strip(),
                    nuevo_observaciones.strip()
                ])
                st.success("¡Guardado con éxito!")
                st.rerun()


# ==========================================
# 6. AGUA Y LUZ / CONTROL MENSUAL POR SERVICIO
# ==========================================
with tab_agua_luz:
    st.header("⚡💧 Control Mensual de Servicios — Capillas")
    
    CAPILLAS_LUZ_BASE = [
        "Capilla Costanera", "Capilla Armenia", "Capilla Laguna Seca", "Capilla Mendoza al sur", 
        "Capilla Itati", "Capilla Empedrado", "Capilla Alberdi", "Capilla Barrio 1", 
        "Capilla Barrio 2", "Capilla Barrio 3", "Capilla Barrio 4", "Capilla Guiraldes", 
        "Capilla La Leonesa", "Capilla General San Martin"
    ]

    CAPILLAS_AGUA_BASE = [
        "Capilla Costanera", "Capilla Armenia", "Capilla Laguna Seca", "Capilla Mendoza al sur", 
        "Capilla Itati", "Capilla Empedrado", "Capilla Bella Vista", "Capilla Goya", 
        "Capilla Esquina", "Capilla Alberdi", "Capilla Barrio 1", "Capilla Barrio 2", 
        "Capilla Barrio 3", "Capilla Barrio 4", "Capilla Guiraldes", "Capilla La Leonesa", 
        "Capilla General San Martin", "Capilla Puerto Tirol", "Capilla El Colorado"
    ]

    MESES_SERVICIOS = [
        "Diciembre", "Noviembre", "Octubre", "Septiembre", "Agosto", "Julio",
        "Junio", "Mayo", "Abril", "Marzo", "Febrero", "Enero"
    ]

    ws_agua = None
    ws_luz = None
    try:
        ws_luz = sheet.worksheet("medidores_luz")
    except Exception:
        ws_luz = None

    try:
        ws_agua = sheet.worksheet("medidores_agua")
    except Exception:
        ws_agua = None

    # --- LECTURA SEGURA DE LUZ (AGRUPADA POR MES + DATOS BASE POR CAPILLA) ---
    datos_luz_por_mes = {}
    base_info_luz = {}
    capillas_luz_sheets = []

    if ws_luz:
        try:
            filas_raw_luz = ws_luz.get_all_values()
            for rw in filas_raw_luz[1:]:
                if rw and len(rw) > 0 and rw[0].strip():
                    cap_val = rw[0].strip()
                    if cap_val not in capillas_luz_sheets:
                        capillas_luz_sheets.append(cap_val)
                    
                    usr_v = rw[1].strip() if len(rw) > 1 else ""
                    dir_v = rw[2].strip() if len(rw) > 2 else ""
                    med_v = rw[3].strip() if len(rw) > 3 else ""
                    pag_v = rw[4].strip() if len(rw) > 4 else ""
                    mail_v = rw[5].strip() if len(rw) > 5 else ""
                    obs_v = rw[6].strip() if len(rw) > 6 else ""
                    mes_v = rw[7].strip() if len(rw) > 7 and rw[7].strip() else "Noviembre"

                    if usr_v or dir_v or med_v:
                        base_info_luz[cap_val] = {
                            "usuario": usr_v or base_info_luz.get(cap_val, {}).get("usuario", ""),
                            "direccion": dir_v or base_info_luz.get(cap_val, {}).get("direccion", ""),
                            "nro_medidor": med_v or base_info_luz.get(cap_val, {}).get("nro_medidor", "")
                        }

                    datos_luz_por_mes.setdefault(mes_v, {})[cap_val] = {
                        "usuario": usr_v,
                        "direccion": dir_v,
                        "nro_medidor": med_v,
                        "pagado": pag_v,
                        "mail_enviado": mail_v,
                        "observaciones": obs_v
                    }
        except Exception as e_luz:
            st.warning(f"No se pudieron leer datos de Luz: {e_luz}")

    CAPILLAS_LUZ = list(dict.fromkeys(CAPILLAS_LUZ_BASE + capillas_luz_sheets))

    # --- LECTURA SEGURA DE AGUA (AGRUPADA POR MES + DATOS BASE POR CAPILLA) ---
    datos_agua_por_mes = {}
    base_info_agua = {}
    capillas_agua_sheets = []

    if ws_agua:
        try:
            filas_raw_agua = ws_agua.get_all_values()
            for rw in filas_raw_agua[1:]:
                if rw and len(rw) > 0 and rw[0].strip():
                    cap_val = rw[0].strip()
                    if cap_val not in capillas_agua_sheets:
                        capillas_agua_sheets.append(cap_val)
                    
                    usr_v = rw[1].strip() if len(rw) > 1 else ""
                    dir_v = rw[2].strip() if len(rw) > 2 else ""
                    sum_v = rw[3].strip() if len(rw) > 3 else ""
                    med_v = rw[4].strip() if len(rw) > 4 else ""
                    pag_v = rw[5].strip() if len(rw) > 5 else ""
                    mail_v = rw[6].strip() if len(rw) > 6 else ""
                    obs_v = rw[7].strip() if len(rw) > 7 else ""
                    mes_v = rw[8].strip() if len(rw) > 8 and rw[8].strip() else "Noviembre"

                    if usr_v or dir_v or sum_v or med_v:
                        base_info_agua[cap_val] = {
                            "usuario": usr_v or base_info_agua.get(cap_val, {}).get("usuario", ""),
                            "direccion": dir_v or base_info_agua.get(cap_val, {}).get("direccion", ""),
                            "nro_suministro": sum_v or base_info_agua.get(cap_val, {}).get("nro_suministro", ""),
                            "nro_medidor": med_v or base_info_agua.get(cap_val, {}).get("nro_medidor", "")
                        }

                    datos_agua_por_mes.setdefault(mes_v, {})[cap_val] = {
                        "usuario": usr_v,
                        "direccion": dir_v,
                        "nro_suministro": sum_v,
                        "nro_medidor": med_v,
                        "pagado": pag_v,
                        "mail_enviado": mail_v,
                        "observaciones": obs_v
                    }
        except Exception as e_agua:
            st.warning(f"No se pudieron leer datos de Agua: {e_agua}")

    CAPILLAS_AGUA = list(dict.fromkeys(CAPILLAS_AGUA_BASE + capillas_agua_sheets))

    # ==========================================
    # SECCIÓN 1: ⚡ SECTOR LUZ
    # ==========================================
    st.subheader("⚡ Sector Luz (Energía Eléctrica)")

    meses_luz_disponibles = list(dict.fromkeys(["Diciembre", "Noviembre"] + list(datos_luz_por_mes.keys())))
    meses_luz_gen = st.multiselect(
        "Seleccionar meses para Excel General de Luz:",
        options=meses_luz_disponibles,
        default=["Diciembre", "Noviembre"],
        key="multi_luz_gen"
    )

    filas_luz_gen = []
    for m_sel in meses_luz_gen:
        regs_m = datos_luz_por_mes.get(m_sel, {})
        for cap in CAPILLAS_LUZ:
            reg = regs_m.get(cap, {})
            base = base_info_luz.get(cap, {})
            filas_luz_gen.append({
                "Mes": m_sel,
                "Capilla": cap,
                "Usuario / Titular": reg.get("usuario") or base.get("usuario", ""),
                "Dirección": reg.get("direccion") or base.get("direccion", ""),
                "Nro Medidor": reg.get("nro_medidor") or base.get("nro_medidor", ""),
                "Monto Pagado ($)": reg.get("pagado", ""),
                "Mail Enviado": reg.get("mail_enviado", ""),
                "Observaciones": reg.get("observaciones", "")
            })

    if filas_luz_gen:
        df_luz_gen = pd.DataFrame(filas_luz_gen)
        buf_luz_gen = io.BytesIO()
        with pd.ExcelWriter(buf_luz_gen, engine="xlsxwriter") as writer:
            df_luz_gen.to_excel(writer, sheet_name="Luz_Consolidado", index=False)

        st.download_button(
            label=f"📊 Descargar Planilla GENERAL de Luz ({len(meses_luz_gen)} meses seleccionados)",
            data=buf_luz_gen.getvalue(),
            file_name=f"Reporte_Luz_Consolidado_{datetime.now().strftime('%Y-%m-%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            type="primary",
            key="btn_dl_luz_gen"
        )

    for mes_nom in meses_luz_disponibles:
        regs_mes_actual = datos_luz_por_mes.get(mes_nom, {})
        filas_luz_m = []
        for cap in CAPILLAS_LUZ:
            reg = regs_mes_actual.get(cap, {})
            base = base_info_luz.get(cap, {})
            filas_luz_m.append({
                "Capilla": cap,
                "Usuario / Titular": reg.get("usuario") or base.get("usuario", ""),
                "Dirección": reg.get("direccion") or base.get("direccion", ""),
                "Nro Medidor": reg.get("nro_medidor") or base.get("nro_medidor", ""),
                "Monto Pagado ($)": reg.get("pagado", ""),
                "Mail Enviado": reg.get("mail_enviado", ""),
                "Observaciones": reg.get("observaciones", "")
            })

        with st.expander(f"📁 Planilla de Luz — {mes_nom}", expanded=(mes_nom == "Diciembre")):
            df_lm = pd.DataFrame(filas_luz_m)
            st.dataframe(df_lm, use_container_width=True, hide_index=True)

            buf_lm = io.BytesIO()
            with pd.ExcelWriter(buf_lm, engine="xlsxwriter") as writer:
                df_lm.to_excel(writer, sheet_name=f"Luz_{mes_nom}"[:31], index=False)

            st.download_button(
                label=f"📊 Descargar Planilla de Luz - {mes_nom} (.xlsx)",
                data=buf_lm.getvalue(),
                file_name=f"Reporte_Luz_{mes_nom}_{datetime.now().strftime('%Y-%m-%d')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                key=f"dl_luz_{mes_nom}"
            )

    with st.expander("⚙️ Cargar Pago Mensual / Actualizar o Agregar Capilla (Luz)"):
        col_sel_l1, col_sel_l2 = st.columns(2)
        mes_luz_sel = col_sel_l1.selectbox("📅 Mes del Pago (Luz):", options=MESES_SERVICIOS, index=0, key="mes_luz_form")
        opciones_luz_sel = CAPILLAS_LUZ + ["➕ Agregar nueva capilla..."]
        cap_luz_sel = col_sel_l2.selectbox("Seleccionar Capilla (Luz):", options=opciones_luz_sel, key="ges_luz_cap")
        
        if cap_luz_sel == "➕ Agregar nueva capilla...":
            cap_luz_final = st.text_input("Nombre de la nueva Capilla (Luz):", placeholder="Ej: Capilla San Cayetano", key="nueva_cap_luz").strip()
            reg_actual_luz = {}
            base_l = {}
        else:
            cap_luz_final = cap_luz_sel
            reg_actual_luz = datos_luz_por_mes.get(mes_luz_sel, {}).get(cap_luz_final, {})
            base_l = base_info_luz.get(cap_luz_final, {})

        with st.form("form_gestion_luz"):
            col_lu1, col_lu2 = st.columns(2)
            usr_luz = col_lu1.text_input("Usuario / Titular (Luz):", value=str(reg_actual_luz.get("usuario") or base_l.get("usuario", "")))
            dir_luz = col_lu2.text_input("Dirección (Luz):", value=str(reg_actual_luz.get("direccion") or base_l.get("direccion", "")))

            med_luz = st.text_input("Nro de Medidor de Luz:", value=str(reg_actual_luz.get("nro_medidor") or base_l.get("nro_medidor", "")))
            
            col_l1, col_l2 = st.columns(2)
            pag_luz = col_l1.text_input(f"Monto Pagado en {mes_luz_sel} ($):", value=str(reg_actual_luz.get("pagado", "")))
            
            val_m_luz = str(reg_actual_luz.get("mail_enviado", "")).strip().upper()
            idx_ml = 1 if val_m_luz == "SI" else (2 if val_m_luz == "NO" else 0)
            mail_luz = col_l2.selectbox("Mail Enviado:", options=["", "SI", "NO"], index=idx_ml)

            obs_luz = st.text_area("Observaciones Luz:", value=str(reg_actual_luz.get("observaciones", "")))

            if st.form_submit_button(f"💾 Guardar Pago de Luz ({mes_luz_sel})", type="primary", use_container_width=True):
                if not cap_luz_final:
                    st.warning("⚠️ Por favor escribí el nombre de la nueva capilla antes de guardar.")
                elif ws_luz:
                    rows_l = ws_luz.get_all_values()
                    encontrado = False
                    for i_r, rw in enumerate(rows_l[1:], start=2):
                        mes_fila = rw[7].strip() if len(rw) > 7 and rw[7].strip() else "Noviembre"
                        if rw and rw[0].strip() == cap_luz_final and mes_fila == mes_luz_sel:
                            ws_luz.update_cell(i_r, 1, cap_luz_final)
                            ws_luz.update_cell(i_r, 2, usr_luz.strip())
                            ws_luz.update_cell(i_r, 3, dir_luz.strip())
                            ws_luz.update_cell(i_r, 4, med_luz.strip())
                            ws_luz.update_cell(i_r, 5, pag_luz.strip())
                            ws_luz.update_cell(i_r, 6, mail_luz)
                            ws_luz.update_cell(i_r, 7, obs_luz.strip())
                            ws_luz.update_cell(i_r, 8, mes_luz_sel)
                            encontrado = True
                            break
                    if not encontrado:
                        ws_luz.append_row([cap_luz_final, usr_luz.strip(), dir_luz.strip(), med_luz.strip(), pag_luz.strip(), mail_luz, obs_luz.strip(), mes_luz_sel])
                    st.success(f"¡Datos de Luz ({mes_luz_sel}) para {cap_luz_final} guardados!")
                    st.rerun()
                else:
                    st.error("⚠️ Creá la pestaña 'medidores_luz' con columnas: capilla | usuario | direccion | nro_medidor | pagado | mail_enviado | observaciones | mes")

    st.divider()

    # ==========================================
    # SECCIÓN 2: 💧 SECTOR AGUA
    # ==========================================
    st.subheader("💧 Sector Agua (Suministro de Agua)")

    meses_agua_disponibles = list(dict.fromkeys(["Diciembre", "Noviembre"] + list(datos_agua_por_mes.keys())))
    meses_agua_gen = st.multiselect(
        "Seleccionar meses para Excel General de Agua:",
        options=meses_agua_disponibles,
        default=["Diciembre", "Noviembre"],
        key="multi_agua_gen"
    )

    filas_agua_gen = []
    for m_sel in meses_agua_gen:
        regs_m = datos_agua_por_mes.get(m_sel, {})
        for cap in CAPILLAS_AGUA:
            reg = regs_m.get(cap, {})
            base = base_info_agua.get(cap, {})
            filas_agua_gen.append({
                "Mes": m_sel,
                "Capilla": cap,
                "Usuario / Titular": reg.get("usuario") or base.get("usuario", ""),
                "Dirección": reg.get("direccion") or base.get("direccion", ""),
                "Nro de Suministro": reg.get("nro_suministro") or base.get("nro_suministro", ""),
                "Nro Medidor": reg.get("nro_medidor") or base.get("nro_medidor", ""),
                "Monto Pagado ($)": reg.get("pagado", ""),
                "Mail Enviado": reg.get("mail_enviado", ""),
                "Observaciones": reg.get("observaciones", "")
            })

    if filas_agua_gen:
        df_agua_gen = pd.DataFrame(filas_agua_gen)
        buf_agua_gen = io.BytesIO()
        with pd.ExcelWriter(buf_agua_gen, engine="xlsxwriter") as writer:
            df_agua_gen.to_excel(writer, sheet_name="Agua_Consolidado", index=False)

        st.download_button(
            label=f"📊 Descargar Planilla GENERAL de Agua ({len(meses_agua_gen)} meses seleccionados)",
            data=buf_agua_gen.getvalue(),
            file_name=f"Reporte_Agua_Consolidado_{datetime.now().strftime('%Y-%m-%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            type="primary",
            key="btn_dl_agua_gen"
        )

    for mes_nom in meses_agua_disponibles:
        regs_mes_actual = datos_agua_por_mes.get(mes_nom, {})
        filas_agua_m = []
        for cap in CAPILLAS_AGUA:
            reg = regs_mes_actual.get(cap, {})
            base = base_info_agua.get(cap, {})
            filas_agua_m.append({
                "Capilla": cap,
                "Usuario / Titular": reg.get("usuario") or base.get("usuario", ""),
                "Dirección": reg.get("direccion") or base.get("direccion", ""),
                "Nro de Suministro": reg.get("nro_suministro") or base.get("nro_suministro", ""),
                "Nro Medidor": reg.get("nro_medidor") or base.get("nro_medidor", ""),
                "Monto Pagado ($)": reg.get("pagado", ""),
                "Mail Enviado": reg.get("mail_enviado", ""),
                "Observaciones": reg.get("observaciones", "")
            })

        with st.expander(f"📁 Planilla de Agua — {mes_nom}", expanded=(mes_nom == "Diciembre")):
            df_am = pd.DataFrame(filas_agua_m)
            st.dataframe(df_am, use_container_width=True, hide_index=True)

            buf_am = io.BytesIO()
            with pd.ExcelWriter(buf_am, engine="xlsxwriter") as writer:
                df_am.to_excel(writer, sheet_name=f"Agua_{mes_nom}"[:31], index=False)

            st.download_button(
                label=f"📊 Descargar Planilla de Agua - {mes_nom} (.xlsx)",
                data=buf_am.getvalue(),
                file_name=f"Reporte_Agua_{mes_nom}_{datetime.now().strftime('%Y-%m-%d')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                key=f"dl_agua_{mes_nom}"
            )

    with st.expander("⚙️ Cargar Pago Mensual / Actualizar o Agregar Capilla (Agua)"):
        col_sel_a1, col_sel_a2 = st.columns(2)
        mes_agua_sel = col_sel_a1.selectbox("📅 Mes del Pago (Agua):", options=MESES_SERVICIOS, index=0, key="mes_agua_form")
        opciones_agua_sel = CAPILLAS_AGUA + ["➕ Agregar nueva capilla..."]
        cap_agua_sel = col_sel_a2.selectbox("Seleccionar Capilla (Agua):", options=opciones_agua_sel, key="ges_agua_cap")
        
        if cap_agua_sel == "➕ Agregar nueva capilla...":
            cap_agua_final = st.text_input("Nombre de la nueva Capilla (Agua):", placeholder="Ej: Capilla San Cayetano", key="nueva_cap_agua").strip()
            reg_actual_agua = {}
            base_a = {}
        else:
            cap_agua_final = cap_agua_sel
            reg_actual_agua = datos_agua_por_mes.get(mes_agua_sel, {}).get(cap_agua_final, {})
            base_a = base_info_agua.get(cap_agua_final, {})

        with st.form("form_gestion_agua"):
            col_au1, col_au2 = st.columns(2)
            usr_agua = col_au1.text_input("Usuario / Titular (Agua):", value=str(reg_actual_agua.get("usuario") or base_a.get("usuario", "")))
            dir_agua = col_au2.text_input("Dirección (Agua):", value=str(reg_actual_agua.get("direccion") or base_a.get("direccion", "")))

            col_am1, col_am2 = st.columns(2)
            sum_agua = col_am1.text_input("Nro de Suministro (Agua):", value=str(reg_actual_agua.get("nro_suministro") or base_a.get("nro_suministro", "")))
            med_agua = col_am2.text_input("Nro de Medidor de Agua:", value=str(reg_actual_agua.get("nro_medidor") or base_a.get("nro_medidor", "")))
            
            col_a1, col_a2 = st.columns(2)
            pag_agua = col_a1.text_input(f"Monto Pagado en {mes_agua_sel} ($):", value=str(reg_actual_agua.get("pagado", "")))
            
            val_m_agua = str(reg_actual_agua.get("mail_enviado", "")).strip().upper()
            idx_ma = 1 if val_m_agua == "SI" else (2 if val_m_agua == "NO" else 0)
            mail_agua = col_a2.selectbox("Mail Enviado (Agua):", options=["", "SI", "NO"], index=idx_ma)

            obs_agua = st.text_area("Observaciones Agua:", value=str(reg_actual_agua.get("observaciones", "")))

            if st.form_submit_button(f"💾 Guardar Pago de Agua ({mes_agua_sel})", type="primary", use_container_width=True):
                if not cap_agua_final:
                    st.warning("⚠️ Por favor escribí el nombre de la nueva capilla antes de guardar.")
                elif ws_agua:
                    rows_a = ws_agua.get_all_values()
                    encontrado_a = False
                    for i_r, rw in enumerate(rows_a[1:], start=2):
                        mes_fila_a = rw[8].strip() if len(rw) > 8 and rw[8].strip() else "Noviembre"
                        if rw and rw[0].strip() == cap_agua_final and mes_fila_a == mes_agua_sel:
                            ws_agua.update_cell(i_r, 1, cap_agua_final)
                            ws_agua.update_cell(i_r, 2, usr_agua.strip())
                            ws_agua.update_cell(i_r, 3, dir_agua.strip())
                            ws_agua.update_cell(i_r, 4, sum_agua.strip())
                            ws_agua.update_cell(i_r, 5, med_agua.strip())
                            ws_agua.update_cell(i_r, 6, pag_agua.strip())
                            ws_agua.update_cell(i_r, 7, mail_agua)
                            ws_agua.update_cell(i_r, 8, obs_agua.strip())
                            ws_agua.update_cell(i_r, 9, mes_agua_sel)
                            encontrado_a = True
                            break
                    if not encontrado_a:
                        ws_agua.append_row([cap_agua_final, usr_agua.strip(), dir_agua.strip(), sum_agua.strip(), med_agua.strip(), pag_agua.strip(), mail_agua, obs_agua.strip(), mes_agua_sel])
                    st.success(f"¡Datos de Agua ({mes_agua_sel}) para {cap_agua_final} guardados!")
                    st.rerun()
                else:
                    st.error("⚠️ Creá la pestaña 'medidores_agua' con columnas: capilla | usuario | direccion | nro_suministro | nro_medidor | pagado | mail_enviado | observaciones | mes")
