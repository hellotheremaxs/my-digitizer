"""NE111 single-page plot digitizer. Run with uv run streamlit run app.py."""
import colorsys
import csv
import hashlib
import html
import io
import math

import pandas as pd
import streamlit as st
from PIL import Image, ImageDraw, ImageOps, ImageFont
from streamlit_image_coordinates import streamlit_image_coordinates

PALETTE = ["#147669", "#b05228", "#6b50ad", "#276ca7", "#ac3972", "#65700f"]
STEPS = ["Click the axes’ intersection (O).", "Click a known tick on the x-axis (X).",
         "Click a known tick on the y-axis (Y)."]


def axis_value(value, scale):
    if not math.isfinite(value) or (scale == "Log" and value <= 0):
        raise ValueError("Use finite coordinates and positive values on logarithmic axes.")
    return math.log10(value) if scale == "Log" else value


class Calibration:
    """Resolve displacement along the two measured image-axis directions."""
    def __init__(self, refs, values, scales):
        (self.ox, self.oy), x_tick, y_tick = refs
        self.ax, self.ay = x_tick[0] - self.ox, x_tick[1] - self.oy
        self.bx, self.by = y_tick[0] - self.ox, y_tick[1] - self.oy
        self.det = self.ax * self.by - self.ay * self.bx
        if abs(self.det) <= 0.01 * math.hypot(self.ax, self.ay) * math.hypot(self.bx, self.by):
            raise ValueError("Reference clicks overlap or nearly form a straight line. Recalibrate.")
        self.scales = scales
        self.start, self.span = [], []
        for (first, last), scale in zip(values, scales):
            a, b = axis_value(first, scale), axis_value(last, scale)
            if a == b:
                raise ValueError("Each reference tick needs a different value from its intersection.")
            self.start.append(a)
            self.span.append(b - a)

    def data(self, point):
        dx, dy = point[0] - self.ox, point[1] - self.oy
        fractions = ((dx * self.by - dy * self.bx) / self.det,
                     (self.ax * dy - self.ay * dx) / self.det)
        values = []
        for start, span, fraction, scale in zip(self.start, self.span, fractions, self.scales):
            v = start + fraction * span
            v = 10 ** v if scale == "Log" else v
            axis_value(v, scale)
            values.append(v)
        return values

    def pixel(self, values):
        u, v = [(axis_value(n, scale) - start) / span for n, scale, start, span in
                zip(values, self.scales, self.start, self.span)]
        return (self.ox + u * self.ax + v * self.bx, self.oy + u * self.ay + v * self.by)


def practice():
    image = Image.new("RGB", (760, 460), "white")
    d = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=17)
    for i in range(0, 11, 2):
        x, y = 80 + 60*i, 380 - 30*i
        d.line((x, 80, x, 380), fill="#dadee1")
        d.line((80, y, 680, y), fill="#dadee1")
        d.text((x, 397), str(i), anchor="mm", font=font, fill="black")
        d.text((58, y), str(i), anchor="mm", font=font, fill="black")
    d.line([(80, 80), (80, 380), (680, 380)], fill="#37474f", width=2)
    d.text((80, 32), "Distance (m)", fill="black", font=font)
    d.text((380, 421), "Time (s)", anchor="mt", fill="black", font=font)
    for series, color in [([(2, 2), (4, 4), (6, 6), (8, 8)], "#3376ad"),
                          ([(2, 6), (4, 6), (6, 4), (8, 2)], "#c65a36")]:
        pts = [(80+60*x, 380-30*y) for x,y in series]
        d.line(pts, fill=color, width=2)
        for x,y in pts:
            d.ellipse((x-5,y-5,x+5,y+5), fill=color)
    return image


@st.cache_data(show_spinner=False)
def decode(raw):
    with Image.open(io.BytesIO(raw)) as img:
        if img.width * img.height > 30_000_000:
            raise ValueError("Use an image of 30 megapixels or less.")
        layer = ImageOps.exif_transpose(img).convert("RGBA")
        base = Image.new("RGB", layer.size, "white")
        base.paste(layer, mask=layer.getchannel("A"))
        return base


def series_name(i):
    return {"name": f"Dataset {i}", "points": [], "color": PALETTE[i-1] if i <= len(PALETTE)
            else "#%02x%02x%02x" % tuple(round(255*c) for c in colorsys.hsv_to_rgb(i*.618034 % 1,.74,.66))}


def csv_table(groups, cal, labels):
    rows = [[v for g in groups for v in (g["name"], "")], list(labels)*len(groups)]
    for i in range(max(len(g["points"]) for g in groups)):
        row = []
        for g in groups:
            row.extend([format(v, ".12g") for v in cal.data(g["points"][i])]
                       if i < len(g["points"]) else ["", ""])
        rows.append(row)
    out = io.StringIO(newline="")
    csv.writer(out).writerows(rows)
    return out.getvalue()


def main():
    st.set_page_config(page_title="Plot Digitizer", layout="wide")
    st.title("Plot Digitizer")
    st.caption("Calibrate two axes, trace each series, and export the coordinates.")
    s = st.session_state
    with st.sidebar:
        st.header("Source image")
        file = st.file_uploader("Upload a graph", type=["png","jpg","jpeg","gif","tif","tiff"],
                                help="Uses the first frame or page. Changing the source starts a new tracing.")
        raw = file.getvalue() if file else None
        source = hashlib.sha256(raw).hexdigest() if file else "practice"
        try:
            img = decode(raw) if file else practice()
        except (OSError, ValueError, Image.DecompressionBombError) as err:
            st.error(f"Could not open image. {err}")
            st.stop()
        if s.get("source") != source:
            for key in list(s):
                if key.startswith("cfg_"):
                    del s[key]
            s.update(source=source, refs=[], groups={1:series_name(1)}, serial=1, active=1,
                     last_click=None, revision=s.get("revision",0)+1)
        st.caption(file.name if file else "Practice graph loaded · two sample series")
        st.header("Axis calibration")
        values, scales, labels = [], [], []
        for axis, default in [("X","Time (s)"), ("Y","Distance (m)")]:
            with st.expander(f"{axis}-axis settings", expanded=True):
                label = st.text_input(f"{axis} label", default if not file else axis.lower(),key=f"cfg_{axis}label")
                labels.append(label.strip() or axis.lower())
                scale = st.radio(f"{axis} scale", ["Linear","Log"], horizontal=True,key=f"cfg_{axis}scale")
                scales.append(scale)
                l,r = st.columns(2)
                a = l.number_input("At O", value=0., key=f"cfg_{axis}o")
                b = r.number_input(f"At {axis}", value=10., key=f"cfg_{axis}tick")
                values.append((a,b))
        if st.button("Recalibrate image", help="Retains data markers and asks for three new references."):
            s.refs = []
            s.revision += 1
        if 0 < len(s.refs) < 3 and st.button("Undo reference click"):
            s.refs.pop()
            st.rerun()

    cal = None
    if len(s.refs) == 3:
        try:
            cal = Calibration(s.refs, values, scales)
            for g in s.groups.values():
                for point in g["points"]:
                    cal.data(point)
        except (ValueError, OverflowError) as err:
            cal = None
            st.error(f"Check calibration settings. {err}")

    if s.get("next_active") in s.groups:
        s.active = s.pop("next_active")
    active = st.selectbox("Active dataset", list(s.groups), key="active",
                          format_func=lambda i: s.groups[i]["name"])
    g = s.groups[active]
    with st.expander("Manage datasets"):
        with st.form(f"names_{active}_{s.revision}"):
            name = st.text_input("Dataset name", value=g["name"])
            rename, add = st.columns(2)
            rename_hit = rename.form_submit_button("Rename active dataset")
            add_hit = add.form_submit_button("Add as new dataset")
            if rename_hit or add_hit:
                name = name.strip()
                if not name or any(v["name"] == name for k,v in s.groups.items() if add_hit or k != active):
                    st.warning("Enter a unique, nonempty dataset name.")
                else:
                    if add_hit:
                        s.serial += 1
                        s.groups[s.serial] = series_name(s.serial)
                        s.groups[s.serial]["name"] = name
                        s.next_active = s.serial
                    else:
                        g["name"] = name
                    s.revision += 1
                    st.rerun()
        if st.button("Delete active dataset"):
            del s.groups[active]
            if not s.groups:
                s.serial += 1
                s.groups[s.serial] = series_name(s.serial)
            s.next_active = next(iter(s.groups))
            s.revision += 1
            st.rerun()

    if len(s.refs) < 3:
        st.info(f"Calibration · {len(s.refs)+1} of 3 — {STEPS[len(s.refs)]}")
    elif cal:
        st.success(f"Click points for {g['name']} · {len(g['points'])} captured")
    w,h = img.size
    zoom = st.select_slider("Zoom", options=[1,2,4,8], format_func=lambda n:f"{n}×",key="cfg_zoom")
    cw,ch = max(1,w//zoom),max(1,h//zoom)
    left,top = 0,0
    if zoom > 1:
        a,b = st.columns(2)
        left = round((w-cw)*a.slider("Horizontal position (%)",0,100,50,key="cfg_panx")/100)
        top = round((h-ch)*b.slider("Vertical position (%)",0,100,50,key="cfg_pany")/100)
    view = img.crop((left,top,left+cw,top+ch))
    factor = min(1400/cw, 800/ch)
    dw,dh = max(1,round(cw*factor)),max(1,round(ch*factor))
    view = view.resize((dw,dh), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(view)
    def screen(point):
        return (point[0]-left)*dw/cw,(point[1]-top)*dh/ch
    for dataset in s.groups.values():
        for point in dataset["points"]:
            x,y = screen(point)
            draw.ellipse((x-6,y-6,x+6,y+6), outline="white", width=3)
            draw.ellipse((x-5,y-5,x+5,y+5), outline=dataset["color"], width=3)
    for tag,point in zip("OXY",s.refs):
        x,y = screen(point)
        draw.line((x-7,y,x+7,y), fill="black", width=2)
        draw.line((x,y-7,x,y+7), fill="black", width=2)
        draw.text((x+7,y-18),tag,fill="black",stroke_width=2,stroke_fill="white")
    click = streamlit_image_coordinates(view, use_column_width="always",key="plot_"+source,
                                        cursor="crosshair",png_compression_level=4)
    if click and click != s.last_click:
        s.last_click = click.copy()
        point = (left+click["x"]*cw/click["width"], top+click["y"]*ch/click["height"])
        if len(s.refs) < 3:
            s.refs.append(point)
        elif cal:
            try:
                cal.data(point)
                g["points"].append(point)
            except (OverflowError, ValueError):
                st.warning("This point exceeds the numeric range. Check the axis settings.")
                st.stop()
        s.revision += 1
        st.rerun()
    if st.button("Undo last point", disabled=not g["points"]):
        g["points"].pop()
        s.revision += 1
        st.rerun()
    if not cal:
        return
    st.subheader("Digitized data")
    st.caption("Edit a coordinate and press Enter to move its marker. Each table uses the axis labels shown below.")
    st.text(f"X = {labels[0]}    ·    Y = {labels[1]}")
    for i,group in s.groups.items():
        st.markdown(f"<strong><span style='color:{group['color']}'>●</span> {html.escape(group['name'])}</strong>", unsafe_allow_html=True)
        original = pd.DataFrame([cal.data(p) for p in group["points"]], columns=["X","Y"], dtype=float)
        if original.empty:
            st.caption("No points yet.")
            continue
        edited = st.data_editor(original, hide_index=True, key=f"grid_{i}_{s.revision}_{values}_{scales}",
                                column_config={axis:st.column_config.NumberColumn(label=f"{axis} · {label}",
                                required=True,format="%.8g") for axis,label in zip(["X","Y"],labels)})
        if not edited.equals(original):
            try:
                pts = [cal.pixel(row) for row in edited.itertuples(index=False,name=None)]
                if any(not (0 <= x < w and 0 <= y < h) for x,y in pts):
                    raise ValueError("A coordinate falls outside the image.")
                group["points"] = pts
                s.revision += 1
                st.rerun()
            except (ValueError,OverflowError) as err:
                st.error(f"Edit was not applied. {err}")
    export = csv_table(list(s.groups.values()), cal, labels)
    with st.expander("Preview CSV layout"):
        st.code(export, language="text")
    st.download_button("Download CSV",export,
                       file_name="digitized-data.csv",mime="text/csv",
                       disabled=not any(group["points"] for group in s.groups.values()))


if __name__ == "__main__":
    main()
