import os, sqlite3, struct, zlib
from flask import Flask, Response, jsonify, redirect, render_template_string, request, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("TODO_SECRET", "todo_pwa_secret")
DB_PATH = os.environ.get("TODO_DB", "todo.db")


def png_icon(size: int) -> bytes:
    raw = bytearray()
    for y in range(size):
        raw.append(0)
        for x in range(size):
            edge = x < 6 or x >= size - 6 or y < 6 or y >= size - 6
            raw.extend((234, 179, 8) if edge else (15, 35, 62))
    def chunk(tag, data):
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack("!IIBBBBB", size, size, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b"")


ICON_192, ICON_512 = png_icon(192), png_icon(512)


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, done INTEGER DEFAULT 0)")
    conn.commit()
    return conn


HTML = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#0f233e"><link rel="manifest" href="/manifest.json">
<link rel="icon" href="/icon-192.png"><title>To-Do PWA</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/css/bootstrap.min.css" rel="stylesheet">
<style>body{background:#071324;color:#f8fafc;padding:20px}.box{max-width:540px;margin:auto;background:#0f233e;border:2px solid #eab308;border-radius:14px;padding:20px}</style>
</head><body><div class="box">
<div class="d-flex justify-content-between align-items-center mb-3">
  <h4 class="mb-0 text-warning">To-Do List</h4>
  <button id="installBtn" class="btn btn-sm btn-warning fw-bold d-none">Install APK</button>
</div>
<form method="post" action="/add" class="d-flex gap-2 mb-3">
  <input name="title" class="form-control" placeholder="New task..." required>
  <button class="btn btn-warning fw-bold">Add</button>
</form>
<ul class="list-group">
{% for t in tasks %}
  <li class="list-group-item bg-dark text-light border-secondary d-flex justify-content-between align-items-center">
    <a href="/toggle/{{ t['id'] }}" class="text-decoration-none text-light flex-grow-1 {% if t['done'] %}text-decoration-line-through text-secondary{% endif %}">
      {{ "✓ " if t['done'] else "○ " }}{{ t['title'] }}
    </a>
    <a href="/delete/{{ t['id'] }}" class="btn btn-sm btn-outline-danger ms-2">×</a>
  </li>
{% else %}
  <li class="list-group-item bg-dark text-secondary border-secondary text-center">No tasks yet.</li>
{% endfor %}
</ul></div>
<script>
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js", {scope: "/"});
let dp; const btn = document.getElementById("installBtn");
window.addEventListener("beforeinstallprompt", e => { e.preventDefault(); dp = e; btn.classList.remove("d-none"); });
btn.addEventListener("click", async () => { if (!dp) return; dp.prompt(); await dp.userChoice; dp = null; btn.classList.add("d-none"); });
</script></body></html>"""


@app.get("/manifest.json")
def manifest():
    return jsonify({
        "name": "Simple To-Do", "short_name": "To-Do", "start_url": "/", "scope": "/",
        "display": "standalone", "background_color": "#071324", "theme_color": "#0f233e",
        "icons": [
            {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any maskable"},
            {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
        ],
    }), 200, {"Content-Type": "application/manifest+json"}


@app.get("/sw.js")
def sw():
    code = "const C='todo-v1';self.addEventListener('install',e=>e.waitUntil(caches.open(C).then(c=>c.addAll(['/','/manifest.json','/icon-192.png','/icon-512.png']))));self.addEventListener('fetch',e=>{if(e.request.method==='GET')e.respondWith(fetch(e.request).catch(()=>caches.match(e.request)))});"
    return Response(code, mimetype="application/javascript", headers={"Service-Worker-Allowed": "/"})


@app.get("/icon-192.png")
def i192(): return Response(ICON_192, mimetype="image/png")


@app.get("/icon-512.png")
def i512(): return Response(ICON_512, mimetype="image/png")


@app.get("/")
def index():
    conn = db()
    tasks = conn.execute("SELECT * FROM tasks ORDER BY id DESC").fetchall()
    conn.close()
    return render_template_string(HTML, tasks=tasks)


@app.post("/add")
def add():
    title = (request.form.get("title") or "").strip()
    if title:
        conn = db()
        conn.execute("INSERT INTO tasks (title) VALUES (?)", (title,))
        conn.commit()
        conn.close()
    return redirect(url_for("index"))


@app.get("/toggle/<int:tid>")
def toggle(tid):
    conn = db()
    conn.execute("UPDATE tasks SET done = 1 - done WHERE id = ?", (tid,))
    conn.commit()
    conn.close()
    return redirect(url_for("index"))


@app.get("/delete/<int:tid>")
def delete(tid):
    conn = db()
    conn.execute("DELETE FROM tasks WHERE id = ?", (tid,))
    conn.commit()
    conn.close()
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5003, debug=False)