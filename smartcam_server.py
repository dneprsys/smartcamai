#!/usr/bin/env python3
"""
SmartCam Snapshot Server v2
Читает настройки из smartcam_config.json (рядом с файлом).
Требования: pip install opencv-python
"""

import cv2, threading, time, json, os, logging
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime

# ── Загрузка конфига ────────────────────────────────────────────
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'smartcam_config.json')

def load_config():
    if not os.path.exists(CONFIG_FILE):
        print(f"[WARN] Файл конфига не найден: {CONFIG_FILE}")
        print("[INFO] Используются настройки по умолчанию")
        return {}
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        cfg = json.load(f)
    print(f"[INFO] Конфиг загружен: {CONFIG_FILE}")
    return cfg

CFG = load_config()

RTSP_URL           = CFG.get('camera',{}).get('rtsp', 'rtsp://admin:admin@192.168.0.203:554/live/ch00_0')
HTTP_PORT          = CFG.get('server',{}).get('http_port', 8765)
SNAPSHOT_INTERVAL  = CFG.get('server',{}).get('snapshot_interval', 1.0)
JPEG_QUALITY       = CFG.get('server',{}).get('jpeg_quality', 80)
# ───────────────────────────────────────────────────────────────

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s')
log = logging.getLogger(__name__)


class CameraCapture:
    def __init__(self, rtsp_url):
        self.rtsp_url = rtsp_url
        self.frame_jpg = None
        self.lock = threading.Lock()
        self.running = False
        self.last_update = None
        self.frame_count = 0

    def start(self):
        self.running = True
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while self.running:
            try:
                cap = cv2.VideoCapture(self.rtsp_url)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                if not cap.isOpened():
                    log.warning("RTSP недоступен, повтор через 5 сек...")
                    time.sleep(5); continue
                log.info("✅ RTSP подключён!")
                while self.running:
                    ret, frame = cap.read()
                    if not ret:
                        log.warning("Потеря кадра, переподключение...")
                        break
                    _, buf = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
                    with self.lock:
                        self.frame_jpg = buf.tobytes()
                        self.last_update = datetime.now()
                        self.frame_count += 1
                    time.sleep(SNAPSHOT_INTERVAL)
                cap.release()
            except Exception as e:
                log.error(f"Ошибка захвата: {e}")
                time.sleep(5)

    def get(self):
        with self.lock:
            return self.frame_jpg, self.last_update, self.frame_count

camera = CameraCapture(RTSP_URL)

CORS = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET, OPTIONS',
    'Access-Control-Allow-Headers': '*',
}

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_): pass

    def send_cors(self, code, ctype):
        self.send_response(code)
        for k,v in CORS.items(): self.send_header(k,v)
        self.send_header('Content-Type', ctype)

    def do_OPTIONS(self):
        self.send_cors(200,'text/plain')
        self.end_headers()

    def do_GET(self):
        p = self.path.split('?')[0]

        if p in ('/', '/snapshot', '/snapshot.jpg'):
            jpg, updated, count = camera.get()
            if jpg is None:
                self.send_cors(503,'application/json')
                self.end_headers()
                self.wfile.write(b'{"error":"camera not ready, wait 5 sec"}')
                return
            self.send_cors(200,'image/jpeg')
            self.send_header('Content-Length', str(len(jpg)))
            self.send_header('Cache-Control', 'no-cache')
            self.send_header('X-Frames', str(count))
            self.end_headers()
            self.wfile.write(jpg)

        elif p == '/status':
            _, updated, count = camera.get()
            data = json.dumps({
                'ok': updated is not None,
                'frames': count,
                'last_update': updated.isoformat() if updated else None,
                'rtsp_host': RTSP_URL.split('@')[-1].split('/')[0],
                'port': HTTP_PORT,
            }).encode()
            self.send_cors(200,'application/json')
            self.end_headers()
            self.wfile.write(data)

        elif p == '/mjpeg':
            self.send_cors(200,'multipart/x-mixed-replace; boundary=frame')
            self.end_headers()
            try:
                while True:
                    jpg,_,_ = camera.get()
                    if jpg:
                        self.wfile.write(b'--frame\r\nContent-Type: image/jpeg\r\n\r\n')
                        self.wfile.write(jpg)
                        self.wfile.write(b'\r\n')
                    time.sleep(0.08)  # ~12 fps
            except (BrokenPipeError, ConnectionResetError): pass

        else:
            self.send_response(404); self.end_headers()

def main():
    cam_name = CFG.get('camera',{}).get('name','Камера 1')
    log.info("=" * 52)
    log.info(f"  SmartCam Snapshot Server  |  {cam_name}")
    log.info("=" * 52)
    log.info(f"  RTSP  : {RTSP_URL.split('@')[-1]}")
    log.info(f"  Порт  : {HTTP_PORT}")
    log.info(f"  Конфиг: {CONFIG_FILE}")
    log.info("")
    log.info("  Эндпоинты:")
    log.info(f"    http://localhost:{HTTP_PORT}/snapshot  — снимок JPEG")
    log.info(f"    http://localhost:{HTTP_PORT}/mjpeg     — живой поток")
    log.info(f"    http://localhost:{HTTP_PORT}/status    — статус JSON")
    log.info("")
    camera.start()
    log.info("  Ожидание первого кадра с камеры...")
    server = HTTPServer(('0.0.0.0', HTTP_PORT), Handler)
    log.info(f"✅ Сервер запущен! Нажми Ctrl+C для остановки")
    log.info("")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("Остановка...")
        camera.running = False

if __name__ == '__main__':
    main()
