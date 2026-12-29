# Sound Detective: STARTER (Codingal AI Expert, Module 6 Lesson 1)
# How to run: keep this file in its folder, next to the "models" folder and test_sounds.wav. Then, in a terminal in that folder:
#     python sound_detective.py                          listens to your microphone
#     python sound_detective.py --file test_sounds.wav   plays the test recording instead (no microphone needed)
#     add --test to either one: no window, it prints what the AI hears every half second
# Lines marked (given) are done for you. Your job is TODO 1 to TODO 3, inside name_sounds(). Do them in order.
# The starter runs before you write anything: a dark window that says "Not sure...".
# Stop: press q in the window (or close it). Errors appear in this terminal.
import os, subprocess, sys

# (given) A. Installs every package this program needs, then loads them. Needs internet only the first time.
PACKAGES = ["numpy", "onnxruntime", "opencv-python", "soundfile", "sounddevice"]
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", *PACKAGES])

import csv, queue, threading, time
import cv2
import numpy as np
import onnxruntime
import soundfile

# (given) B. Settings: where the model is, 16,000 numbers a second, how sure is "sure", and the --file/--test options.
HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, "models", "yamnet")      # yamnet.onnx and its 521 sound names, shipped next to this file
RATE, STEP = 16000, 8000                            # 16,000 numbers a second; a new half second (8,000 numbers) each time
SURE = 0.3                                          # the best guess must score at least this to be named
FILE = sys.argv[sys.argv.index("--file") + 1] if "--file" in sys.argv else None
TEST = "--test" in sys.argv                         # --test: no window, print what the AI hears

# (given) C. Loads YAMNet (the AI model) and its 521 sound names. The AI uses half the computer's cores.
options = onnxruntime.SessionOptions()
options.intra_op_num_threads = max(1, (os.cpu_count() or 2) // 2)   # the AI uses half the cores
options.add_session_config_entry("session.intra_op.allow_spinning", "0")
options.log_severity_level = 3
yamnet = onnxruntime.InferenceSession(os.path.join(MODEL, "yamnet.onnx"), options)
with open(os.path.join(MODEL, "yamnet_class_map.csv")) as file:
    LABELS = [row[2] for row in csv.reader(file)][1:]   # the 521 sound names, in the model's order
state = {"top": [], "verdict": "Not sure...", "picture": np.full((150, 64), -6.9), "running": True}


# (given) D. Gives the sound half a second (8,000 numbers) at a time, from the microphone or from a recording.
def sounds(path):                                   # the microphone, or a recording (--file): half a second at a time
    if path:
        audio, rate = soundfile.read(path, dtype="float32", always_2d=True)
        audio = np.interp(np.arange(0, len(audio), rate / RATE), np.arange(len(audio)), audio.mean(1)).astype(np.float32)
        for i in range(0, len(audio) - STEP + 1, STEP):
            yield audio[i:i + STEP]
            time.sleep(0 if TEST else STEP / RATE)
        return
    import sounddevice
    heard = queue.Queue()
    with sounddevice.InputStream(samplerate=RATE, channels=1, blocksize=STEP, callback=lambda data, *rest: heard.put(data[:, 0].copy())):
        while state["running"]:
            try:
                yield heard.get(timeout=1)
            except queue.Empty:
                pass


def name_sounds(recent): # the AI part: 1.5 s of sound in, names and scores out
    scores, embeddings, picture = yamnet.run(None, {"waveform": recent}) # 521 scores per 0.48 s slice, and the spectrogram
    average = scores.mean(axis=0) # one score per sound: the mean over the slices
    top = [(LABELS[i], float(average[i])) for i in np.argsort(average)[::-1][:3]] # the 3 best, best first
    verdict = top[0][0] if top[0][1] >= SURE else "Not sure..." # name it only when the AI is sure enough
    return top, verdict, picture[:150]


# (given) E. Runs in the background: keeps the last 1.5 s of sound, calls name_sounds() every half second
#    and saves the answer for the window. With --test it prints the answer instead.
def listen():                                       # runs in the background: the window never waits for the AI
    recent, clock = np.zeros(RATE + STEP, np.float32), 0.0   # the last 1.5 seconds, and how long we have listened
    try:
        for step in sounds(FILE):
            recent, clock = np.concatenate([recent[len(step):], step]), clock + STEP / RATE
            state["top"], state["verdict"], state["picture"] = name_sounds(recent)
            if TEST:
                print("%5.1f s  loudest %4.1f  %-16s" % (clock, state["picture"].max(), state["verdict"][:16]),
                      " | ".join("%s %.2f" % pair for pair in state["top"]))
            if not state["running"]:
                break
    finally:
        state["running"] = False                    # the recording ended or failed: close the window too


# (given) F. --test runs the listener and stops. Otherwise the listener starts in the background and
#    the window below is redrawn about 30 times a second: spectrogram, headline, 3 bars and the SURE line.
if TEST:
    listen()
    sys.exit()
worker = threading.Thread(target=listen, daemon=True)
worker.start()
FONT, WHITE = cv2.FONT_HERSHEY_SIMPLEX, (255, 255, 255)
while state["running"]:
    view = np.full((480, 760, 3), 30, np.uint8)
    picture = cv2.normalize(state["picture"].T[::-1], None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    view[60:300, 20:740] = cv2.resize(cv2.applyColorMap(picture, cv2.COLORMAP_INFERNO), (720, 240), interpolation=cv2.INTER_NEAREST)
    sure = state["verdict"] != "Not sure..."
    cv2.putText(view, state["verdict"], (20, 42), FONT, 1.0, (0, 220, 0) if sure else (0, 165, 255), 2)
    cv2.putText(view, "q quit   s save", (610, 40), FONT, 0.5, WHITE, 1)
    cv2.putText(view, "What the AI sees: the last 1.5 s of sound (low notes at the bottom)", (20, 325), FONT, 0.55, WHITE, 1)
    for row, (label, score) in enumerate(state["top"]):     # the 3 best guesses, with how sure the AI is
        y = 370 + row * 38
        cv2.rectangle(view, (300, y - 20), (300 + int(440 * score), y + 4), (0, 200, 0) if row == 0 else (0, 140, 255), -1)
        cv2.putText(view, "%s  %.0f%%" % (label[:22], score * 100), (20, y), FONT, 0.65, WHITE, 2 if row == 0 else 1)
    cv2.line(view, (300 + int(440 * SURE), 340), (300 + int(440 * SURE), 460), WHITE, 1)   # the SURE line
    cv2.imshow("Sound Detective", view)
    key = cv2.waitKey(33) & 255
    if key == ord("s"):
        cv2.imwrite(os.path.join(HERE, "sound_detective.png"), view)
    if key in (ord("q"), 27) or cv2.getWindowProperty("Sound Detective", cv2.WND_PROP_VISIBLE) < 1:
        break
state["running"] = False                            # tell the listener to stop, and wait for it
worker.join(timeout=2)
cv2.destroyAllWindows()
