
import os, subprocess, sys
PACKAGES = ["numpy", "onnxruntime", "opencv-python", "soundfile", "sounddevice"]
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", *PACKAGES])
import collections, queue, threading, time, urllib.request, zipfile
import cv2, numpy as np, onnxruntime, soundfile
MODEL_URL = "https://codingal.s3.ap-south-1.amazonaws.com/media/blackops/lesson-plan-assets/M6_model_silero_vad-3183.zip"   # the shared Module 6 model download (1.9 MB), set once it is on S3
HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, "models", "silero_vad", "silero_vad.onnx")
if not os.path.exists(MODEL):                       # first run only: download the model once, then work offline
    zipfile.ZipFile(urllib.request.urlretrieve(MODEL_URL)[0]).extractall(os.path.join(HERE, "models"))
RATE, FRAME = 16000, 512                            # 16,000 numbers a second; one frame = 512 numbers = 32 ms
START, STOP, HOLD = 0.5, 0.35, 6                    # speech starts above 50%, stops below 35%, held for 6 frames (0.2 s)
FILE = sys.argv[sys.argv.index("--file") + 1] if "--file" in sys.argv else None
TEST = "--test" in sys.argv
options = onnxruntime.SessionOptions()
options.intra_op_num_threads = 1                    # the model is tiny: one core is plenty
vad = onnxruntime.InferenceSession(MODEL, options)
state = {"memory": np.zeros((2, 1, 128), np.float32), "before": np.zeros(64, np.float32), "speaking": False, "hold": 0,
         "kept": [], "pieces": 0, "frames": 0, "chances": collections.deque([0.0] * 150, maxlen=150), "saved": "", "running": True}

def sounds(path):                                   # the microphone, or a recording (--file): one frame at a time
    if path:
        audio, rate = soundfile.read(path, dtype="float32", always_2d=True)
        audio = np.interp(np.arange(0, len(audio), rate / RATE), np.arange(len(audio)), audio.mean(1)).astype(np.float32)
        for i in range(0, len(audio) - FRAME + 1, FRAME):
            yield audio[i:i + FRAME]
            time.sleep(0 if TEST else FRAME / RATE)
        return
    import sounddevice
    heard = queue.Queue()
    with sounddevice.InputStream(samplerate=RATE, channels=1, blocksize=FRAME, callback=lambda data, *rest: heard.put(data[:, 0].copy())):
        while state["running"]:
            yield heard.get()                       # the next 32 ms from the microphone (one arrives every 32 ms)

def speech_chance(frame):                           # the AI part: 32 ms of sound in, the chance that it is speech out
    x = np.concatenate([state["before"], frame])[None]   # the model also sees the last 64 numbers of the frame before
    state["before"] = frame[-64:]
    chance, state["memory"] = vad.run(None, {"input": x, "state": state["memory"], "sr": np.array(RATE, np.int64)})
    return float(chance[0][0])
def decide(chance, was_speaking):                   # turns the chance into a yes or no for this frame
    voice = chance > START or (was_speaking and chance > STOP)
    state["hold"] = HOLD if voice else state["hold"] - 1
    return state["hold"] > 0
def listen():                                       # runs in the background: keeps only the frames with speech
    just_before = collections.deque(maxlen=HOLD)    # the last 0.2 s, so the first sound of a word is not cut off
    try:
        for frame in sounds(FILE):
            was_speaking, chance = state["speaking"], speech_chance(frame)
            state["speaking"] = decide(chance, was_speaking)
            if state["speaking"]:
                state["kept"] += ([] if was_speaking else list(just_before)) + [frame]
            state["pieces"] += state["speaking"] and not was_speaking
            just_before.append(frame)
            state["chances"].append(chance)
            state["frames"] += 1
            if TEST and state["frames"] % 16 == 0:
                print("%5.1f s  chance %.2f  %-9s  kept %4.1f s" % (state["frames"] * FRAME / RATE, max(list(state["chances"])[-16:]),
                      "RECORDING" if state["speaking"] else "waiting", len(state["kept"]) * FRAME / RATE))
    finally:
        state["running"] = False

def report(write=False):                            # how much was heard, kept and removed; write=True also saves the file
    if write and state["kept"]:
        soundfile.write(os.path.join(HERE, "smart_recording.wav"), np.concatenate(state["kept"]), RATE)
        state["saved"] = "Saved smart_recording.wav"
    listened, kept = state["frames"] * FRAME / RATE, len(state["kept"]) * FRAME / RATE
    return "Listened %.1f s   kept %.1f s in %d pieces   removed %.1f s of silence" % (listened, kept, state["pieces"], listened - kept)

if TEST:
    listen()
    print(report(write=True), state["saved"])
    sys.exit()
worker = threading.Thread(target=listen, daemon=True)
worker.start()
FONT, WHITE = cv2.FONT_HERSHEY_SIMPLEX, (255, 255, 255)
while state["running"]:
    view = np.full((420, 760, 3), 30, np.uint8)
    cv2.circle(view, (55, 100), 28, (40, 40, 220) if state["speaking"] else (90, 90, 90), -1)
    cv2.putText(view, "Recording..." if state["speaking"] else "Waiting for a voice", (100, 112), FONT, 1.0, WHITE, 2)
    for level, colour in ((START, (60, 60, 230)), (STOP, (0, 165, 255))):
        cv2.line(view, (20, 320 - int(160 * level)), (740, 320 - int(160 * level)), colour, 1)
    points = np.array([(20 + i * 720 // 150, 320 - int(160 * c)) for i, c in enumerate(state["chances"])], np.int32)
    cv2.polylines(view, [points], False, (0, 220, 0), 2)
    cv2.putText(view, "Speech chance, last 4.8 s (red line START, orange line STOP)      s save   q save and quit", (20, 150), FONT, 0.5, WHITE, 1)
    cv2.putText(view, report(), (20, 365), FONT, 0.55, WHITE, 1)
    cv2.putText(view, state["saved"], (20, 400), FONT, 0.6, (0, 255, 255), 1)
    cv2.imshow("Smart Recorder", view)
    key = cv2.waitKey(33) & 255
    if key == ord("s"):
        report(write=True)
    if key in (ord("q"), 27) or cv2.getWindowProperty("Smart Recorder", cv2.WND_PROP_VISIBLE) < 1:
        break
state["running"] = False
worker.join(timeout=2)
print(report(write=True), state["saved"])
cv2.destroyAllWindows()
