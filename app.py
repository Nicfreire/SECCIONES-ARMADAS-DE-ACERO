import streamlit as st
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
import csv, io

# ==========================================================
# CONFIG
# ==========================================================
st.set_page_config(
    page_title="SECCIONES ARMADAS + TUBULARES",
    page_icon="📐",
    layout="wide",
)

# ==========================================================
# LIGHT UI CSS
# ==========================================================
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Quicksand:wght@400;600;700&display=swap');

html, body, [class*="css"]  { font-family: 'Quicksand', sans-serif !important; }
.block-container { padding-top: 1.1rem; padding-bottom: 2rem; max-width: 1200px; }

.hero{
  border-radius:18px; padding:18px; background: #ffffff; color:#0f172a;
  border: 1px solid rgba(15,23,42,0.10);
  box-shadow: 0 12px 28px rgba(0,0,0,0.08);
  margin-bottom: 16px;
}
.hero h1{ font-size:28px; margin:0; font-weight:800; letter-spacing:-0.02em; }
.hero p{ margin:6px 0 0 0; opacity:0.75; }

.card{
  border-radius:16px; padding:14px; background:#ffffff;
  border:1px solid rgba(15,23,42,0.10);
  box-shadow:0 10px 22px rgba(0,0,0,0.06);
  margin-bottom: 12px;
}
.card h3{ margin:0 0 8px 0; font-size:16px; }
.muted{ color:rgba(15,23,42,0.65); font-size:13px; }
.small{ font-size:12px; color:rgba(15,23,42,0.65); }

table.pretty{
  width:100%; border-collapse: collapse; border-radius: 12px; overflow: hidden;
  border: 1px solid rgba(15,23,42,0.10);
}
table.pretty thead tr{ background: #f1f5f9; }
table.pretty th, table.pretty td{
  padding: 10px 12px;
  border-bottom: 1px solid rgba(15,23,42,0.08);
  text-align: left; font-size: 13px;
}
table.pretty tbody tr:hover{ background: #f8fafc; }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
  <h1>📐 Calculadora de Secciones Armadas + Tubulares</h1>
  <p>Área, centroide, inercias, radios de giro y módulo elástico.</p>
</div>
""", unsafe_allow_html=True)

# ==========================================================
# HELPERS
# ==========================================================
def rect_props(b, h):
    """Propiedades de un rectángulo respecto a su propio centroide."""
    b = float(b); h = float(h)
    A = b * h
    Ix = b * h**3 / 12.0
    Iy = h * b**3 / 12.0
    return A, Ix, Iy

def combine_rects(rects):
    """
    Combina rectángulos por ejes paralelos.
    rects: lista de dicts con {b,h,x,y} donde (x,y) es el centro del rectángulo.
    """
    if not rects:
        return np.nan, np.nan, np.nan, np.nan, np.nan

    A_list = []
    x_list = []
    y_list = []
    Ix_c_list = []
    Iy_c_list = []

    for r in rects:
        A, Ix_c, Iy_c = rect_props(r["b"], r["h"])
        A_list.append(A)
        x_list.append(float(r["x"]))
        y_list.append(float(r["y"]))
        Ix_c_list.append(Ix_c)
        Iy_c_list.append(Iy_c)

    A_tot = float(np.sum(A_list))
    if A_tot <= 0:
        return np.nan, np.nan, np.nan, np.nan, np.nan

    xbar = float(np.sum(np.array(A_list)*np.array(x_list)) / A_tot)
    ybar = float(np.sum(np.array(A_list)*np.array(y_list)) / A_tot)

    Ix = 0.0
    Iy = 0.0
    for A, x, y, Ix_c, Iy_c in zip(A_list, x_list, y_list, Ix_c_list, Iy_c_list):
        Ix += Ix_c + A*(y - ybar)**2
        Iy += Iy_c + A*(x - xbar)**2

    # Blindaje: por redondeos, nunca negativo
    Ix = float(max(Ix, 0.0))
    Iy = float(max(Iy, 0.0))
    return A_tot, xbar, ybar, Ix, Iy

def bounds_from_rects(rects):
    """Saca (xmin,xmax,ymin,ymax) reales desde los rectángulos."""
    xs = []
    ys = []
    for r in rects:
        b = float(r["b"]); h = float(r["h"])
        x = float(r["x"]); y = float(r["y"])
        xs += [x - b/2, x + b/2]
        ys += [y - h/2, y + h/2]
    return float(min(xs)), float(max(xs)), float(min(ys)), float(max(ys))

def section_modulus(Ix, Iy, xbar, ybar, bounds):
    """
    Sx = Ix/cy, Sy = Iy/cx
    cx = distancia a fibra extrema en x, cy en y, desde el centroide.
    """
    xmin, xmax, ymin, ymax = bounds
    cx = max(abs(xmax - xbar), abs(xbar - xmin))
    cy = max(abs(ymax - ybar), abs(ybar - ymin))
    Sx = Ix/cy if cy > 0 else np.nan
    Sy = Iy/cx if cx > 0 else np.nan
    return float(Sx), float(Sy), float(cx), float(cy)

# ==========================================================
# HTML TABLE
# ==========================================================
def render_table_html(rows):
    def fnum(v):
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return "—"
        try:
            return f"{float(v):,.6f}"
        except Exception:
            return str(v)

    html = """<table class="pretty">
    <thead><tr><th>Propiedad</th><th>Valor</th><th>Unidades</th></tr></thead><tbody>
    """
    for r in rows:
        html += f"<tr><td><b>{r['Propiedad']}</b></td><td>{fnum(r['Valor'])}</td><td>{r['Unidades']}</td></tr>"
    html += "</tbody></table>"
    st.markdown(html, unsafe_allow_html=True)

def make_csv_bytes(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=["Propiedad", "Valor", "Unidades"])
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")

# ==========================================================
# PLOTS
# ==========================================================
def plot_rects(rects, xbar, ybar, title, center_on_centroid=True):
    dx = -xbar if center_on_centroid else 0.0
    dy = -ybar if center_on_centroid else 0.0

    fig, ax = plt.subplots()
    for r in rects:
        x0 = (r["x"] - r["b"]/2) + dx
        y0 = (r["y"] - r["h"]/2) + dy
        ax.add_patch(Rectangle((x0, y0), r["b"], r["h"], fill=True, alpha=0.18))
        ax.add_patch(Rectangle((x0, y0), r["b"], r["h"], fill=False, linewidth=2))

    ax.scatter([xbar + dx], [ybar + dy], s=60)
    ax.axvline(xbar + dx, linestyle="--", linewidth=1)
    ax.axhline(ybar + dy, linestyle="--", linewidth=1)
    ax.set_aspect("equal", adjustable="datalim")
    ax.set_title(title)
    ax.grid(True, alpha=0.25)
    ax.set_xlabel("x (u)")
    ax.set_ylabel("y (u)")
    return fig

def plot_hss(B, H, t, title):
    fig, ax = plt.subplots()
    ax.add_patch(Rectangle((-B/2, -H/2), B, H, fill=True, alpha=0.12))
    ax.add_patch(Rectangle((-B/2, -H/2), B, H, fill=False, linewidth=2))
    ax.add_patch(Rectangle((-(B-2*t)/2, -(H-2*t)/2), B-2*t, H-2*t, fill=False, linewidth=2))
    ax.scatter([0], [0], s=60)
    ax.axvline(0, linestyle="--", linewidth=1)
    ax.axhline(0, linestyle="--", linewidth=1)
    ax.set_aspect("equal", adjustable="datalim")
    ax.set_title(title)
    ax.grid(True, alpha=0.25)
    ax.set_xlabel("x (u)")
    ax.set_ylabel("y (u)")
    return fig

def plot_chs(D, t, title):
    fig, ax = plt.subplots()
    R = D/2
    r = (D - 2*t)/2
    ax.add_patch(Circle((0, 0), R, fill=False, linewidth=2))
    ax.add_patch(Circle((0, 0), r, fill=False, linewidth=2))
    ax.scatter([0], [0], s=60)
    ax.axvline(0, linestyle="--", linewidth=1)
    ax.axhline(0, linestyle="--", linewidth=1)
    ax.set_aspect("equal", adjustable="datalim")
    ax.set_title(title)
    ax.grid(True, alpha=0.25)
    ax.set_xlabel("x (u)")
    ax.set_ylabel("y (u)")
    return fig

# ==========================================================
# SIDEBAR
# ==========================================================
with st.sidebar:
    st.header("Controles")
    unidades = st.selectbox("Unidades de entrada", ["cm", "mm", "m"], index=0)
    shape = st.selectbox("Sección", ["I armada", "C armada", "T armada", "HSS rectangular/cuadrada", "CHS circular"])
    st.markdown("---")
    center_plot = st.toggle("Centrar dibujo en el centroide", value=True)
    st.caption("Salida: A(u²), I(u⁴), S(u³).")

tab_in, tab_out, tab_plot = st.tabs(["Inputs", "Resultados", "Dibujo"])

# ==========================================================
# DEFAULTS
# ==========================================================
A = xbar = ybar = Ix = Iy = np.nan
Sx = Sy = rx = ry = np.nan
cx = cy = np.nan
fig = None
bounds = None
title = ""
extras_I = {}

# ==========================================================
# INPUTS
# ==========================================================
with tab_in:
    st.markdown('<div class="card"><h3>Dimensiones</h3><div class="muted">Ingresa medidas.</div></div>',
                unsafe_allow_html=True)

    rects = None

    if shape in ["I armada", "C armada", "T armada"]:
        c1, c2 = st.columns(2)
        with c1:
            bf = st.number_input("bf — ancho del ala", min_value=0.001, value=20.0)
            tf = st.number_input("tf — espesor del ala", min_value=0.001, value=1.0)
        with c2:
            hw = st.number_input("hw — altura clara del alma", min_value=0.001, value=35.0)
            tw = st.number_input("tw — espesor del alma", min_value=0.001, value=1.0)

        # Validaciones (evita geometrías imposibles)
        if tw > bf:
            st.error("tw no puede ser mayor que bf.")
        elif tf <= 0 or bf <= 0 or hw <= 0 or tw <= 0:
            st.error("Todas las dimensiones deben ser > 0.")
        else:
            if shape == "I armada":
                title = "Sección I armada"
                rects = [
                    {"b": bf, "h": tf, "x": 0.0, "y": (hw/2 + tf/2)},     # ala sup
                    {"b": bf, "h": tf, "x": 0.0, "y": -(hw/2 + tf/2)},    # ala inf
                    {"b": tw, "h": hw, "x": 0.0, "y": 0.0},              # alma
                ]

                A, xbar, ybar, Ix, Iy = combine_rects(rects)
                bounds = bounds_from_rects(rects)
                fig = plot_rects(rects, xbar, ybar, title, center_on_centroid=center_plot)

            elif shape == "T armada":
                title = "Sección T armada"
                rects = [
                    {"b": bf, "h": tf, "x": 0.0, "y": (hw/2 + tf/2)},     # ala arriba
                    {"b": tw, "h": hw, "x": 0.0, "y": 0.0},              # alma
                ]

                A, xbar, ybar, Ix, Iy = combine_rects(rects)
                bounds = bounds_from_rects(rects)  # <-- aquí estaba el bug típico
                fig = plot_rects(rects, xbar, ybar, title, center_on_centroid=center_plot)

            elif shape == "C armada":
                title = "Sección C armada"
                # Web pegada al lado izquierdo del ala:
                x_web = -(bf/2) + (tw/2)
                rects = [
                    {"b": bf, "h": tf, "x": 0.0, "y": (hw/2 + tf/2)},     # ala sup
                    {"b": bf, "h": tf, "x": 0.0, "y": -(hw/2 + tf/2)},    # ala inf
                    {"b": tw, "h": hw, "x": x_web, "y": 0.0},            # alma
                ]

                A, xbar, ybar, Ix, Iy = combine_rects(rects)
                bounds = bounds_from_rects(rects)  # <-- bounds real
                fig = plot_rects(rects, xbar, ybar, title, center_on_centroid=center_plot)

    elif shape == "HSS rectangular/cuadrada":
        title = "HSS rectangular/cuadrada"
        c1, c2, c3 = st.columns(3)
        with c1:
            B = st.number_input("B — ancho exterior", min_value=0.001, value=20.0)
        with c2:
            H = st.number_input("H — alto exterior", min_value=0.001, value=35.0)
        with c3:
            t = st.number_input("t — espesor", min_value=0.001, value=1.0)

        Bi = B - 2*t
        Hi = H - 2*t

        if Bi <= 0 or Hi <= 0:
            st.error("Espesor inválido: debe cumplirse (B-2t)>0 y (H-2t)>0.")
        else:
            A = B*H - Bi*Hi
            Ix = (B*H**3 - Bi*Hi**3) / 12.0
            Iy = (H*B**3 - Hi*Bi**3) / 12.0
            xbar = ybar = 0.0
            bounds = (-B/2, B/2, -H/2, H/2)
            # Blindaje
            Ix = float(max(Ix, 0.0))
            Iy = float(max(Iy, 0.0))
            fig = plot_hss(B, H, t, title)

    elif shape == "CHS circular":
        title = "CHS circular (tubo)"
        c1, c2 = st.columns(2)
        with c1:
            D = st.number_input("D — diámetro exterior", min_value=0.001, value=30.0)
        with c2:
            t = st.number_input("t — espesor", min_value=0.001, value=1.0)

        d_in = D - 2*t

        if d_in <= 0:
            st.error("Espesor inválido: debe cumplirse (D-2t)>0.")
        else:
            A = (np.pi/4.0) * (D**2 - d_in**2)
            Ix = (np.pi/64.0) * (D**4 - d_in**4)
            Iy = Ix
            xbar = ybar = 0.0
            bounds = (-D/2, D/2, -D/2, D/2)
            Ix = float(max(Ix, 0.0))
            Iy = float(max(Iy, 0.0))
            fig = plot_chs(D, t, title)

    st.markdown(f'<div class="card"><div class="small">Unidad activa: <b>{unidades}</b></div></div>',
                unsafe_allow_html=True)

# ==========================================================
# RESULTS
# ==========================================================
with tab_out:
    if bounds is None or np.isnan(A) or np.isnan(Ix) or np.isnan(Iy):
        st.markdown('<div class="card"><h3>Sin resultados</h3><div class="muted">Completa inputs válidos en Inputs.</div></div>',
                    unsafe_allow_html=True)
    else:
        # Blindaje por si algo raro pasa:
        if A <= 0 or Ix < 0 or Iy < 0:
            st.error("Algo salió raro con la geometría (A<=0 o I<0). Revisa dimensiones.")
            st.stop()

        Sx, Sy, cx, cy = section_modulus(Ix, Iy, xbar, ybar, bounds)
        rx = np.sqrt(Ix/A) if A > 0 else np.nan
        ry = np.sqrt(Iy/A) if A > 0 else np.nan

        st.markdown('<div class="card"><h3>Resultados principales</h3></div>', unsafe_allow_html=True)

        r1 = st.columns(3)
        r1[0].metric("Área A (u²)", f"{A:,.4f}")
        r1[1].metric("Centroide x̄ (u)", f"{xbar:,.4f}")
        r1[2].metric("Centroide ȳ (u)", f"{ybar:,.4f}")

        r2 = st.columns(3)
        r2[0].metric("Ix (u⁴)", f"{Ix:,.4f}")
        r2[1].metric("Iy (u⁴)", f"{Iy:,.4f}")
        r2[2].metric("rx / ry (u)", f"{rx:,.4f} / {ry:,.4f}")

        r3 = st.columns(3)
        r3[0].metric("Sx (u³)", f"{Sx:,.4f}")
        r3[1].metric("Sy (u³)", f"{Sy:,.4f}")
        r3[2].metric("cx / cy (u)", f"{cx:,.4f} / {cy:,.4f}")

        st.caption("Definiciones: Sx = Ix/cy, Sy = Iy/cx (c = distancia del centroide a la fibra extrema real).")

        rows = [
            {"Propiedad": "A",  "Valor": A,    "Unidades": "u²"},
            {"Propiedad": "x̄", "Valor": xbar, "Unidades": "u"},
            {"Propiedad": "ȳ", "Valor": ybar, "Unidades": "u"},
            {"Propiedad": "Ix", "Valor": Ix,  "Unidades": "u⁴"},
            {"Propiedad": "Iy", "Valor": Iy,  "Unidades": "u⁴"},
            {"Propiedad": "rx", "Valor": rx,  "Unidades": "u"},
            {"Propiedad": "ry", "Valor": ry,  "Unidades": "u"},
            {"Propiedad": "Sx", "Valor": Sx,  "Unidades": "u³"},
            {"Propiedad": "Sy", "Valor": Sy,  "Unidades": "u³"},
            {"Propiedad": "cx", "Valor": cx,  "Unidades": "u"},
            {"Propiedad": "cy", "Valor": cy,  "Unidades": "u"},
        ]

        st.markdown('<div class="card"><h3>Tabla completa</h3><div class="muted">Tabla HTML para evitar problemas del entorno.</div></div>',
                    unsafe_allow_html=True)

        render_table_html(rows)

        csv_bytes = make_csv_bytes(rows)
        st.download_button(
            "Descargar resultados (CSV)",
            data=csv_bytes,
            file_name="propiedades_seccion.csv",
            mime="text/csv",
        )

# ==========================================================
# PLOT TAB
# ==========================================================
with tab_plot:
    if fig is None:
        st.markdown('<div class="card"><h3>📐 Dibujo</h3><div class="muted">Completa inputs válidos para ver el dibujo.</div></div>',
                    unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="card"><h3>📐 {title}</h3><div class="muted">Centroide (punto) y ejes centroidales (líneas punteadas).</div></div>',
                    unsafe_allow_html=True)
        st.pyplot(fig)