#!/usr/bin/env python3
"""Dimension Converter — Intelligent image ratio converter with before/after preview"""

from flask import Flask, request, jsonify
from PIL import Image, ImageFilter
import io, base64, os, json, webbrowser, threading

app = Flask(__name__)

RATIOS = [
    {"id": "9:16", "w": 9,  "h": 16, "label": "9:16",  "desc": "Stories / TikTok / Reels"},
    {"id": "2:3",  "w": 2,  "h": 3,  "label": "2:3",   "desc": "Pinterest / Print"},
    {"id": "3:4",  "w": 3,  "h": 4,  "label": "3:4",   "desc": "Instagram Portrait"},
    {"id": "4:5",  "w": 4,  "h": 5,  "label": "4:5",   "desc": "Instagram Portrait+"},
    {"id": "1:1",  "w": 1,  "h": 1,  "label": "1:1",   "desc": "Cuadrado"},
    {"id": "5:4",  "w": 5,  "h": 4,  "label": "5:4",   "desc": "Print Clásico"},
    {"id": "4:3",  "w": 4,  "h": 3,  "label": "4:3",   "desc": "Landscape / Tablet"},
    {"id": "3:2",  "w": 3,  "h": 2,  "label": "3:2",   "desc": "DSLR Estándar"},
    {"id": "16:9", "w": 16, "h": 9,  "label": "16:9",  "desc": "YouTube / Widescreen"},
    {"id": "21:9", "w": 21, "h": 9,  "label": "21:9",  "desc": "Cinemático Ultra-wide"},
]

BLUR = 60


def convert(img, tw, th):
    img = img.convert("RGB")
    w, h = img.size
    target = tw / th
    current = w / h

    if abs(target - current) < 0.005:
        return img

    if target > current:
        # Agregar ancho (márgenes laterales)
        new_w = int(h * target)
        pad = (new_w - w) // 2
        if pad <= 0:
            return img

        # Tomar solo 3px del borde para extender solo el fondo, sin contenido
        edge = 3
        left = (img.crop((0, 0, edge, h))
                   .resize((pad, h), Image.LANCZOS)
                   .filter(ImageFilter.GaussianBlur(8)))
        right = (img.crop((w - edge, 0, w, h))
                    .resize((pad, h), Image.LANCZOS)
                    .filter(ImageFilter.GaussianBlur(8)))

        canvas = Image.new("RGB", (new_w, h))
        canvas.paste(left, (0, 0))
        canvas.paste(img, (pad, 0))
        canvas.paste(right, (pad + w, 0))

    else:
        # Agregar alto (márgenes arriba/abajo)
        new_h = int(w / target)
        pad = (new_h - h) // 2
        if pad <= 0:
            return img

        edge = 3
        top = (img.crop((0, 0, w, edge))
                  .resize((w, pad), Image.LANCZOS)
                  .filter(ImageFilter.GaussianBlur(8)))
        bottom = (img.crop((0, h - edge, w, h))
                     .resize((w, pad), Image.LANCZOS)
                     .filter(ImageFilter.GaussianBlur(8)))

        canvas = Image.new("RGB", (w, new_h))
        canvas.paste(top, (0, 0))
        canvas.paste(img, (0, pad))
        canvas.paste(bottom, (0, pad + h))

    return canvas


def img_to_b64(img, fmt="JPEG"):
    buf = io.BytesIO()
    img.save(buf, format=fmt, quality=85)
    return base64.b64encode(buf.getvalue()).decode()


HTML = r"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Dimension Converter</title>
  <style>
    :root {
      --bg: #f5f4f2;
      --white: #ffffff;
      --border: #e4e2de;
      --border2: #d0cdc8;
      --accent: #1a1a1a;
      --accent-soft: #f0eeeb;
      --text: #1a1a1a;
      --muted: #9a9690;
      --muted2: #b8b4ae;
      --success: #2d7d52;
      --error: #c0392b;
      --blue: #2563eb;
    }
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body {
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, 'Inter', 'Segoe UI', sans-serif;
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      font-size: 14px;
    }

    /* HEADER */
    header {
      background: var(--white);
      border-bottom: 1px solid var(--border);
      padding: 0 32px;
      height: 56px;
      display: flex;
      align-items: center;
      gap: 10px;
      position: sticky; top: 0; z-index: 10;
    }
    .logo-mark {
      width: 28px; height: 28px;
      background: var(--accent);
      border-radius: 7px;
      display: flex; align-items: center; justify-content: center;
      color: white; font-size: 13px; font-weight: 700;
      letter-spacing: -0.5px;
    }
    header h1 {
      font-size: 14px; font-weight: 600;
      letter-spacing: -0.3px;
      color: var(--text);
    }
    .header-sep { width: 1px; height: 18px; background: var(--border); margin: 0 6px; }
    header .sub { font-size: 12px; color: var(--muted); }
    .header-right { margin-left: auto; display: flex; align-items: center; gap: 8px; }
    .pill {
      background: var(--accent-soft);
      border: 1px solid var(--border);
      border-radius: 20px;
      padding: 3px 10px;
      font-size: 11px;
      color: var(--muted);
      font-weight: 500;
    }

    /* LAYOUT */
    .layout { display: flex; flex: 1; min-height: 0; }

    /* SIDEBAR */
    .sidebar {
      width: 248px;
      min-width: 248px;
      background: var(--white);
      border-right: 1px solid var(--border);
      padding: 20px 16px;
      display: flex;
      flex-direction: column;
      gap: 24px;
      overflow-y: auto;
    }

    .sec-title {
      font-size: 10px;
      font-weight: 600;
      letter-spacing: 0.7px;
      text-transform: uppercase;
      color: var(--muted2);
      margin-bottom: 8px;
    }

    .ratio-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 5px;
    }
    .ratio-btn {
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 9px 10px;
      cursor: pointer;
      text-align: left;
      transition: all 0.12s;
      color: var(--text);
      position: relative;
    }
    .ratio-btn:hover {
      background: var(--accent-soft);
      border-color: var(--border2);
    }
    .ratio-btn.active {
      background: var(--accent);
      border-color: var(--accent);
      color: white;
    }
    .ratio-btn.active .rd { color: rgba(255,255,255,0.55); }
    .ratio-btn .rl { font-size: 13px; font-weight: 700; letter-spacing: -0.3px; }
    .ratio-btn .rd { font-size: 9px; color: var(--muted); margin-top: 2px; line-height: 1.3; }

    /* Visual ratio preview inside button */
    .ratio-thumb {
      position: absolute; top: 7px; right: 8px;
      border: 1.5px solid currentColor;
      opacity: 0.25;
      border-radius: 1px;
    }

    .divider { height: 1px; background: var(--border); }

    .info-card {
      background: var(--accent-soft);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px 14px;
      font-size: 12px;
      color: var(--muted);
      line-height: 1.6;
    }
    .info-card strong { color: var(--text); font-weight: 600; }

    /* MAIN CONTENT */
    .content {
      flex: 1;
      padding: 24px 28px;
      display: flex;
      flex-direction: column;
      gap: 16px;
      overflow-y: auto;
    }

    /* Upload zone */
    .upload-zone {
      background: var(--white);
      border: 1.5px dashed var(--border2);
      border-radius: 12px;
      padding: 40px 32px;
      text-align: center;
      cursor: pointer;
      transition: all 0.18s;
    }
    .upload-zone:hover, .upload-zone.drag {
      border-color: var(--accent);
      background: var(--accent-soft);
    }
    .upload-icon {
      width: 44px; height: 44px;
      background: var(--accent-soft);
      border: 1px solid var(--border);
      border-radius: 10px;
      display: flex; align-items: center; justify-content: center;
      font-size: 20px;
      margin: 0 auto 14px;
    }
    .upload-zone h3 { font-size: 14px; font-weight: 600; margin-bottom: 4px; }
    .upload-zone p { font-size: 12px; color: var(--muted); }
    .upload-btn {
      display: inline-block;
      margin-top: 14px;
      background: var(--accent);
      color: white;
      border-radius: 7px;
      padding: 7px 16px;
      font-size: 12px;
      font-weight: 600;
    }

    /* Comparison */
    .comp-outer {
      position: relative;
      display: none;
      border-radius: 12px;
      overflow: hidden;
      box-shadow: 0 1px 3px rgba(0,0,0,0.08), 0 4px 16px rgba(0,0,0,0.06);
    }
    .comp-outer.visible { display: block; }

    .comp-wrap {
      position: relative;
      cursor: ew-resize;
      background: #e8e6e2;
      line-height: 0;
    }
    .comp-wrap img {
      display: block; width: 100%;
      object-fit: contain;
      pointer-events: none;
      user-select: none;
      max-height: 560px;
    }
    .comp-after {
      position: absolute;
      top: 0; left: 0;
      width: 100%; height: 100%;
      clip-path: inset(0 50% 0 0);
    }
    .comp-after img { height: 100%; object-fit: contain; }

    .comp-divider {
      position: absolute;
      top: 0; left: 50%;
      width: 1px; height: 100%;
      background: white;
      transform: translateX(-50%);
      pointer-events: none;
      box-shadow: 0 0 0 0.5px rgba(0,0,0,0.15);
    }
    .comp-handle {
      position: absolute;
      top: 50%; left: 50%;
      transform: translate(-50%, -50%);
      width: 36px; height: 36px;
      background: white;
      border-radius: 50%;
      display: flex; align-items: center; justify-content: center;
      box-shadow: 0 2px 8px rgba(0,0,0,0.18), 0 0 0 1px rgba(0,0,0,0.06);
      pointer-events: none;
      color: #555;
    }
    .comp-handle svg { width: 16px; height: 16px; }

    .comp-tag {
      position: absolute;
      top: 10px;
      background: rgba(255,255,255,0.88);
      color: #333;
      padding: 3px 9px;
      border-radius: 20px;
      font-size: 10px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      backdrop-filter: blur(4px);
      border: 1px solid rgba(0,0,0,0.06);
      pointer-events: none;
    }
    .comp-tag.left { left: 10px; }
    .comp-tag.right { right: 10px; }

    /* Top bar over comparison */
    .comp-topbar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 8px 12px;
      background: var(--white);
      border-bottom: 1px solid var(--border);
    }
    .comp-topbar span { font-size: 11px; color: var(--muted); }
    .comp-topbar strong { color: var(--text); font-weight: 600; }
    .reset-btn {
      font-size: 11px; color: var(--muted);
      background: none; border: none; cursor: pointer;
      padding: 2px 6px;
      border-radius: 4px;
    }
    .reset-btn:hover { background: var(--accent-soft); color: var(--text); }

    /* Loading overlay */
    .loading-overlay {
      display: none;
      position: absolute; inset: 0;
      background: rgba(255,255,255,0.82);
      align-items: center; justify-content: center;
      gap: 8px;
      font-size: 13px; color: var(--muted);
      backdrop-filter: blur(2px);
    }
    .loading-overlay.visible { display: flex; }
    .spinner {
      width: 16px; height: 16px;
      border: 2px solid var(--border);
      border-top-color: var(--accent);
      border-radius: 50%;
      animation: spin 0.65s linear infinite;
    }
    @keyframes spin { to { transform: rotate(360deg); } }

    /* Folder card */
    .folder-card {
      background: var(--white);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px 20px;
    }
    .folder-card .sec-title { margin-bottom: 12px; }
    .row { display: flex; gap: 8px; }
    .mono-input {
      flex: 1;
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 9px 12px;
      color: var(--text);
      font-size: 11.5px;
      font-family: 'SF Mono', 'Fira Code', 'Menlo', monospace;
      transition: border-color 0.15s;
    }
    .mono-input:focus { outline: none; border-color: var(--accent); }
    .mono-input::placeholder { color: var(--muted2); }
    .btn-primary {
      background: var(--accent);
      color: white;
      border: none;
      border-radius: 8px;
      padding: 9px 18px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      white-space: nowrap;
      transition: opacity 0.15s;
      font-family: inherit;
    }
    .btn-primary:hover { opacity: 0.82; }
    .btn-primary:disabled { opacity: 0.3; cursor: not-allowed; }

    .status-msg {
      font-size: 11.5px;
      color: var(--muted);
      margin-top: 10px;
      line-height: 1.5;
    }
    .status-msg.ok { color: var(--success); }
    .status-msg.err { color: var(--error); }
    .status-msg code {
      font-family: 'SF Mono', monospace;
      font-size: 10.5px;
      background: var(--bg);
      padding: 1px 5px;
      border-radius: 3px;
    }
  </style>
</head>
<body>

<header>
  <div class="logo-mark">DC</div>
  <h1>Dimension Converter</h1>
  <div class="header-sep"></div>
  <span class="sub">Conversión inteligente de proporciones</span>
  <div class="header-right">
    <span class="pill" id="selectedBadge">Sin selección</span>
  </div>
</header>

<div class="layout">

  <!-- SIDEBAR -->
  <div class="sidebar">
    <div>
      <div class="sec-title">Proporción destino</div>
      <div class="ratio-grid" id="ratioGrid"></div>
    </div>

    <div class="divider"></div>

    <div>
      <div class="sec-title">Info</div>
      <div class="info-card" id="infoCard">
        Elegí una proporción y subí una imagen para ver la conversión.
      </div>
    </div>
  </div>

  <!-- CONTENT -->
  <div class="content">

    <!-- Upload -->
    <div class="upload-zone" id="uploadZone">
      <div class="upload-icon">🖼️</div>
      <h3>Arrastrá una imagen acá</h3>
      <p>o hacé click para seleccionar desde tu computadora</p>
      <span class="upload-btn">Elegir archivo</span>
      <input type="file" id="fileInput" accept="image/*" style="display:none">
    </div>

    <!-- Before / After -->
    <div class="comp-outer" id="compOuter">
      <div class="comp-topbar">
        <span>Comparación — arrastrá el divisor · <strong id="ratioLabel">—</strong></span>
        <button class="reset-btn" id="resetBtn">↺ Reset</button>
      </div>
      <div style="position:relative;">
        <div class="comp-wrap" id="compWrap">
          <img id="imgBefore" src="" alt="antes" draggable="false">
          <div class="comp-after" id="compAfter">
            <img id="imgAfter" src="" alt="después" draggable="false">
          </div>
          <div class="comp-divider" id="compDivider">
            <div class="comp-handle">
              <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8">
                <path d="M5 4l-3 4 3 4M11 4l3 4-3 4"/>
              </svg>
            </div>
          </div>
          <div class="comp-tag left">Antes</div>
          <div class="comp-tag right">Después</div>
        </div>
        <div class="loading-overlay" id="loadingOverlay">
          <div class="spinner"></div> Convirtiendo…
        </div>
      </div>
    </div>

    <!-- Batch folder -->
    <div class="folder-card">
      <div class="sec-title">Convertir carpeta completa</div>
      <div class="row">
        <input type="text" class="mono-input" id="folderPath"
          placeholder="/Users/vos/Downloads/MiCarpeta">
        <button class="btn-primary" id="convertBtn" disabled>Convertir todo</button>
      </div>
      <div class="status-msg" id="folderStatus"></div>
    </div>

  </div>
</div>

<script>
  const RATIOS = RATIOS_JSON;
  let selected = null;
  let currentFile = null;

  // Render ratio buttons
  const grid = document.getElementById("ratioGrid");
  RATIOS.forEach(r => {
    const btn = document.createElement("button");
    btn.className = "ratio-btn";
    btn.dataset.id = r.id;

    // Tiny visual ratio indicator
    const maxDim = 16;
    const tw = r.w, th = r.h;
    let bw, bh;
    if (tw > th) { bw = maxDim; bh = Math.round(maxDim * th / tw); }
    else         { bh = maxDim; bw = Math.round(maxDim * tw / th); }
    if (bw < 4) bw = 4;
    if (bh < 4) bh = 4;

    btn.innerHTML = `
      <div class="rl">${r.label}</div>
      <div class="rd">${r.desc}</div>
      <div class="ratio-thumb" style="width:${bw}px;height:${bh}px"></div>`;
    btn.onclick = () => pickRatio(r, btn);
    grid.appendChild(btn);
  });

  function pickRatio(r, btn) {
    selected = r;
    document.querySelectorAll(".ratio-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById("selectedBadge").textContent = r.label;
    document.getElementById("ratioLabel").textContent = r.label + " — " + r.desc;
    document.getElementById("infoCard").innerHTML =
      `<strong>${r.label}</strong> · ${r.desc}<br>
       <span style="font-size:11px;color:var(--muted2);margin-top:2px;display:block">
         Los márgenes se generan extendiendo el color del borde con un suave difuminado.
       </span>`;
    document.getElementById("convertBtn").disabled = false;
    if (currentFile) loadPreview(currentFile);
  }

  // Upload
  const zone = document.getElementById("uploadZone");
  const fileInput = document.getElementById("fileInput");
  zone.onclick = e => { if (e.target !== fileInput) fileInput.click(); };
  fileInput.onchange = e => { if (e.target.files[0]) handleFile(e.target.files[0]); };
  zone.ondragover = e => { e.preventDefault(); zone.classList.add("drag"); };
  zone.ondragleave = () => zone.classList.remove("drag");
  zone.ondrop = e => {
    e.preventDefault();
    zone.classList.remove("drag");
    const f = e.dataTransfer.files[0];
    if (f && f.type.startsWith("image/")) handleFile(f);
  };

  function handleFile(file) {
    currentFile = file;
    if (selected) {
      loadPreview(file);
    } else {
      const reader = new FileReader();
      reader.onload = ev => {
        document.getElementById("imgBefore").src = ev.target.result;
        document.getElementById("imgAfter").src = ev.target.result;
        document.getElementById("compOuter").classList.add("visible");
        zone.style.display = "none";
      };
      reader.readAsDataURL(file);
    }
  }

  async function loadPreview(file) {
    const overlay = document.getElementById("loadingOverlay");
    overlay.classList.add("visible");
    document.getElementById("compOuter").classList.add("visible");
    zone.style.display = "none";

    const form = new FormData();
    form.append("image", file);
    form.append("tw", selected.w);
    form.append("th", selected.h);

    try {
      const res = await fetch("/preview", { method: "POST", body: form });
      const data = await res.json();
      document.getElementById("imgBefore").src = data.before;
      document.getElementById("imgAfter").src = data.after;
      resetDivider();
    } catch (e) {
      console.error(e);
    } finally {
      overlay.classList.remove("visible");
    }
  }

  // Comparison slider
  const wrap = document.getElementById("compWrap");
  const compAfter = document.getElementById("compAfter");
  const divider = document.getElementById("compDivider");
  let dragging = false;

  wrap.addEventListener("mousedown", e => { e.preventDefault(); dragging = true; });
  document.addEventListener("mouseup", () => dragging = false);
  document.addEventListener("mousemove", e => { if (dragging) moveDivider(e.clientX); });
  wrap.addEventListener("touchstart", e => { e.preventDefault(); dragging = true; }, { passive: false });
  document.addEventListener("touchend", () => dragging = false);
  document.addEventListener("touchmove", e => { if (dragging) moveDivider(e.touches[0].clientX); });

  function moveDivider(clientX) {
    const rect = wrap.getBoundingClientRect();
    const x = Math.max(0.01, Math.min(0.99, (clientX - rect.left) / rect.width));
    const pct = (x * 100).toFixed(2);
    compAfter.style.clipPath = `inset(0 ${(100 - x * 100).toFixed(2)}% 0 0)`;
    divider.style.left = pct + "%";
  }

  function resetDivider() {
    compAfter.style.clipPath = "inset(0 50% 0 0)";
    divider.style.left = "50%";
  }

  document.getElementById("resetBtn").onclick = resetDivider;

  // Folder conversion
  document.getElementById("convertBtn").onclick = async () => {
    const folder = document.getElementById("folderPath").value.trim();
    if (!folder || !selected) return;

    const btn = document.getElementById("convertBtn");
    const status = document.getElementById("folderStatus");
    btn.disabled = true;
    btn.textContent = "Procesando…";
    status.className = "status-msg";
    status.textContent = "Procesando imágenes…";

    try {
      const res = await fetch("/convert-folder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ folder, tw: selected.w, th: selected.h })
      });
      const data = await res.json();
      if (data.error) {
        status.className = "status-msg err";
        status.textContent = "Error: " + data.error;
      } else {
        status.className = "status-msg ok";
        status.innerHTML = `✓ ${data.processed.length} imágenes guardadas en <code>${data.output}</code>`;
      }
    } catch (e) {
      status.className = "status-msg err";
      status.textContent = "Error de conexión con el servidor";
    } finally {
      btn.disabled = false;
      btn.textContent = "Convertir todo";
    }
  };
</script>
</body>
</html>
"""


@app.route("/")
def index():
    html = HTML.replace("RATIOS_JSON", json.dumps(RATIOS))
    return html


@app.route("/preview", methods=["POST"])
def preview():
    file = request.files["image"]
    tw = int(request.form["tw"])
    th = int(request.form["th"])

    img = Image.open(file.stream)

    # Escalar para preview (max 900px de ancho)
    max_w = 900
    if img.width > max_w:
        ratio = max_w / img.width
        img = img.resize((max_w, int(img.height * ratio)), Image.LANCZOS)

    img = img.convert("RGB")
    result = convert(img, tw, th)

    return jsonify({
        "before": "data:image/jpeg;base64," + img_to_b64(img),
        "after":  "data:image/jpeg;base64," + img_to_b64(result),
    })


@app.route("/convert-folder", methods=["POST"])
def convert_folder():
    data = request.get_json()
    folder = data.get("folder", "").strip()
    tw = int(data["tw"])
    th = int(data["th"])

    if not os.path.isdir(folder):
        return jsonify({"error": "Carpeta no encontrada"}), 400

    output_dir = os.path.join(folder, f"output_{tw}x{th}")
    os.makedirs(output_dir, exist_ok=True)

    processed = []
    for filename in sorted(os.listdir(folder)):
        if not filename.lower().endswith((".jpg", ".jpeg", ".png")):
            continue
        try:
            img = Image.open(os.path.join(folder, filename))
            result = convert(img, tw, th)
            ext = os.path.splitext(filename)[1].lower()
            fmt = "PNG" if ext == ".png" else "JPEG"
            result.save(os.path.join(output_dir, filename), fmt, quality=95)
            processed.append(filename)
        except Exception as e:
            print(f"Error con {filename}: {e}")

    return jsonify({"processed": processed, "output": output_dir})


if __name__ == "__main__":
    def open_browser():
        import time
        time.sleep(0.8)
        webbrowser.open("http://localhost:5050")

    threading.Thread(target=open_browser, daemon=True).start()
    print("✓ Dimension Converter corriendo en http://localhost:5050")
    app.run(port=5050, debug=False)
