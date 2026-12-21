Alliance Electronics - On-demand K1 Max Camera v1
Serious Engineering. Questionable Mascots.

For Tony's existing rooted K1 Max CFS-C: the reviewed original camera
server starts a permanent FFmpeg process with /dev/video0, 640x480,
10 FPS MJPEG, copy mode and mpjpeg output. This update preserves its
FFmpeg command, port 8080, local network bind, /snapshot and /stream,
and legacy /?action=snapshot and /?action=stream URLs.

The lightweight Python server stays listening. It starts one capture
process only for actual stream/snapshot clients. The last disconnect
starts a five-second grace period and then capture stops. Six concurrent
camera clients are supported; all share the same capture. Snapshot health
requests can briefly wake capture; /status does not. A stalled client
has a bounded socket write timeout. An unexpected capture failure can
be retried when a viewer is waiting. The original JPEG parser approach is
retained; buffer size remains bounded.

NOTE: An app that keeps an open camera stream even while hidden still
counts as a viewer. Close the camera tile, browser tab or OrcaSlicer
if testing with no viewers. This does not force camera off with a
real active streaming client; do not assume closing a visible card
always disconnects it. At most six simultaneous camera clients are
accepted. No camera URL, bridge, startup script, Guppy, Klipper, CFS-C,
cutter, heating, motion or network setting is modified.

INSTALL ONLY WHEN IDLE, NOT PAUSED, HEATERS OFF AND COOLED.
Extract folder to /usr/data/ using WinSCP. For normal idle installation:
  cd /usr/data/Alliance-Camera-OnDemand
  python3 install-camera.py install
For confirmed Klipper disconnected by OOM, only AFTER physically
confirming no print or motion, heaters off and safe temperature:
  python3 install-camera.py install --recover
This checks the reviewed original source, stages the replacement
atomically with existing owner/mode, and preserves the exact old file at:
  /usr/data/fluidd/camera-server-v2.py.before-alliance-on-demand-v1
It does not stop any running service. Reboot the printer when safely
idle and cool. Existing startup uses the same path. Close camera streams
before reboot if testing minimum memory. If boot checks a snapshot,
capture may briefly start and then stops.

CHECK AFTER REBOOT:
  curl 'http://127.0.0.1:8080/status'
  curl 'http://127.0.0.1:7125/printer/objects/query?webhooks&print_stats'
  free -m
The camera status should say version alliance-on-demand-v1,
capture_running:false, clients:0 after all camera clients disconnect
and wait 5-10 seconds. Open a Fluidd camera: capture_running:true.
Close it: capture_running:false again. No need to change camera URLs.
If camera always remains running, check status clients and close
other dashboard tabs (including Orca's embedded browser).

RESTORE WHEN IDLE, HEATERS OFF:
  python3 install-camera.py restore
  reboot
If Klipper unavailable, but physically idle/cool:
  python3 install-camera.py restore --recover

TESTING / LIMITS:
Synthetic FFmpeg pipe and actual local HTTP server tests passed for
idle boot/status, snapshot, legacy URL, shared streams, last-disconnect
stop, reopen, and child cleanup. No physical camera test or proof yet
that this prevents all low-memory failures. Memory saving is chiefly the
FFmpeg process while idle (roughly 21 MiB RSS in the supplied OOM log);
Python HTTP server and webcam compatibility bridge remain active.
Camera monitoring during printing can still use the same RAM as before.
The printer's original lack of swap and kernel memory fragmentation are
not changed. Keep an eye on memory and observe the first test locally.
