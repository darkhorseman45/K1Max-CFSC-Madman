#!/usr/bin/env python3
"""Alliance on-demand K1 Max camera server v1. Python 3.8 stdlib.
Retains the installed camera's bind, stream/snapshot API and ffmpeg command.
"""
import json
import os
import select
import signal
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs

VERSION = "alliance-on-demand-v1"
IDLE_SECONDS = 5.0
FRAME_TIMEOUT = 10.0
MAX_FRAME = 4000000
MAX_VIEWERS = 6
HOST = "0.0.0.0"
PORT = 8080
CMD = [
    "/usr/bin/ffmpeg",
    "-hide_banner", "-loglevel", "error", "-nostdin",
    "-f", "v4l2", "-input_format", "mjpeg",
    "-video_size", "640x480", "-framerate", "10",
    "-i", "/dev/video0",
    "-an", "-c:v", "copy",
    "-f", "mpjpeg", "pipe:1"
]
LOG = "/usr/data/fluidd/camera-ffmpeg.log"


class Capture:
    def __init__(self, command=CMD, log=LOG, idle=IDLE_SECONDS):
        self.command = list(command)
        self.log = log
        self.idle = idle
        self.cv = threading.Condition()
        self.clients = 0
        self.deadline = None
        self.proc = None
        self.frame = None
        self.frame_time = 0.0
        self.number = 0
        self.stopping = False
        self.starts = 0
        self.stops = 0
        self.error = ""
        self.worker = threading.Thread(target=self.loop, daemon=True)
        self.worker.start()

    def acquire(self):
        with self.cv:
            if self.stopping or self.clients >= MAX_VIEWERS:
                return False
            self.clients += 1
            self.deadline = None
            self.cv.notify_all()
            return True

    def release(self):
        with self.cv:
            self.clients -= 1
            if not self.clients:
                self.deadline = time.monotonic() + self.idle
            self.cv.notify_all()

    def status(self):
        with self.cv:
            active = self.proc is not None and self.proc.poll() is None
            return {
                "version": VERSION,
                "clients": self.clients,
                "capture_running": active,
                "ffmpeg_pid": self.proc.pid if active else None,
                "idle_stop_seconds": self.idle,
                "starts": self.starts,
                "stops": self.stops,
                "frames": self.number,
                "last_error": self.error
            }

    def get_frame(self, after=-1, timeout=FRAME_TIMEOUT):
        until = time.monotonic() + timeout
        with self.cv:
            while not self.stopping:
                now = time.monotonic()
                if (self.frame is not None and self.number > after and
                        now - self.frame_time < 2.0):
                    return self.number, self.frame
                remain = until - now
                if remain <= 0:
                    return None, None
                self.cv.wait(remain)
        return None, None

    def expired(self):
        with self.cv:
            return self.stopping or (self.clients == 0 and
                    (self.deadline is None or time.monotonic() >= self.deadline))

    def halt_process(self, p):
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                p.kill()
                try:
                    p.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    # Avoid starting a second process against a blocked V4L2 device.
                    with self.cv:
                        self.error = "FFmpeg did not exit; waiting for camera driver"
                    while p.poll() is None and not self.stopping:
                        time.sleep(0.5)
        if p.stdout is not None:
            p.stdout.close()

    def capture(self):
        p = None
        data = bytearray()
        last = time.monotonic()
        try:
            with open(self.log, "ab") as log:
                p = subprocess.Popen(self.command, stdout=subprocess.PIPE,
                                     stderr=log, bufsize=0)
                with self.cv:
                    self.proc = p
                    self.starts += 1
                    self.error = ""
                    self.cv.notify_all()
                print("Camera capture started: ffmpeg PID %d" % p.pid, flush=True)
                fd = p.stdout.fileno()
                while not self.expired():
                    if p.poll() is not None:
                        raise RuntimeError("FFmpeg exited (%s)" % p.returncode)
                    if time.monotonic() - last > FRAME_TIMEOUT:
                        raise RuntimeError("No camera frames received")
                    ready, _, _ = select.select([fd], [], [], 0.25)
                    if not ready:
                        continue
                    chunk = os.read(fd, 8192)
                    if not chunk:
                        raise RuntimeError("FFmpeg closed camera stream")
                    data.extend(chunk)
                    while True:
                        start = data.find(b"\xff\xd8")
                        if start < 0:
                            del data[:-1]
                            break
                        if start:
                            del data[:start]
                        end = data.find(b"\xff\xd9", 2)
                        if end < 0:
                            if len(data) > MAX_FRAME:
                                data.clear()
                            break
                        if end + 2 > MAX_FRAME:
                            del data[:end+2]
                            continue
                        frame = bytes(data[:end+2])
                        del data[:end+2]
                        last = time.monotonic()
                        with self.cv:
                            self.frame = frame
                            self.frame_time = last
                            self.number += 1
                            self.cv.notify_all()
        except (OSError, RuntimeError, ValueError) as exc:
            with self.cv:
                self.error = str(exc)
                self.cv.notify_all()
            print("Camera capture: %s" % exc, flush=True)
        finally:
            if p is not None:
                self.halt_process(p)
            with self.cv:
                self.proc = None
                self.frame = None
                self.frame_time = 0
                if p is not None:
                    self.stops += 1
                self.cv.notify_all()
            if p is not None:
                if p.poll() is None:
                    print("Camera capture process still blocked; check camera driver", flush=True)
                else:
                    print("Camera capture stopped; memory released", flush=True)

    def loop(self):
        while True:
            with self.cv:
                self.cv.wait_for(lambda: self.clients > 0 or self.stopping)
                if self.stopping:
                    return
            self.capture()
            with self.cv:
                if self.stopping:
                    return
                # Backoff only after a failed capture; never spawn multiple ffmpeg processes.
                if self.clients and self.error:
                    self.cv.wait(timeout=1.0)

    def close(self):
        with self.cv:
            self.stopping = True
            self.cv.notify_all()
        self.worker.join(timeout=6)


class Camera(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        # A stalled or disconnected client must not keep camera capture open indefinitely.
        self.connection.settimeout(4.0)

    def log_message(self, *args):
        pass

    def do_GET(self):
        cap = self.server.capture
        parsed = urlsplit(self.path)
        action = parse_qs(parsed.query).get("action", [""])[0]

        if parsed.path == "/status":
            data = json.dumps(cap.status()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return
        if parsed.path == "/snapshot" or action == "snapshot":
            mode = "snapshot"
        elif parsed.path == "/stream" or action == "stream":
            mode = "stream"
        else:
            self.send_error(404)
            return

        if not cap.acquire():
            self.send_error(503, "Camera viewer limit reached")
            return
        try:
            number, frame = cap.get_frame()
            if frame is None:
                self.send_error(503, "No camera frames available")
                return

            self.send_response(200)
            if mode == "snapshot":
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(frame)))
            else:
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

            if mode == "snapshot":
                self.wfile.write(frame)
                return

            while frame is not None:
                header = (b"--frame\r\nContent-Type: image/jpeg\r\n"
                          + ("Content-Length: %d\r\n\r\n" % len(frame)).encode())
                self.wfile.write(header)
                self.wfile.write(frame)
                self.wfile.write(b"\r\n")
                self.wfile.flush()
                number, frame = cap.get_frame(after=number)

        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            cap.release()


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, capture):
        self.capture = capture
        super().__init__(address, Camera)


def main():
    cap = Capture()
    # SIGTERM needs to reach the main loop so ffmpeg doesn't become orphaned.
    def interrupt(_signum, _frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrupt)
    server = None
    try:
        server = Server((HOST, PORT), cap)
        print("Alliance on-demand camera server listening on %s:%d" % (HOST, PORT), flush=True)
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        if server is not None:
            server.server_close()
        cap.close()


if __name__ == "__main__":
    main()
