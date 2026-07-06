import vosk
import sounddevice as sd
import json
import sys
import time
import ctypes
from ctypes import wintypes

class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD),
                ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]

class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD),
                ("ki", KEYBDINPUT)]

INPUT_KEYBOARD = 1
KEYEVENTF_UNICODE = 0x0004

def send_text(text):
    for char in text:
        ki = KEYBDINPUT(0, ord(char), KEYEVENTF_UNICODE, 0, None)
        inp_down = INPUT(INPUT_KEYBOARD, ki)
        ctypes.windll.user32.SendInput(1, ctypes.byref(inp_down), ctypes.sizeof(INPUT))
        ki.dwFlags = KEYEVENTF_UNICODE | 0x0002
        inp_up = INPUT(INPUT_KEYBOARD, ki)
        ctypes.windll.user32.SendInput(1, ctypes.byref(inp_up), ctypes.sizeof(INPUT))
        time.sleep(0.01)

model = vosk.Model("vosk-model-small-cn-0.22")
rec = vosk.KaldiRecognizer(model, 16000)

def callback(indata, frames, time, status):
    if status:
        print(status, file=sys.stderr)
    if rec.AcceptWaveform(bytes(indata)):
        result = json.loads(rec.Result())
        text = result.get("text", "")
        if text:
            print(f"识别: {text}")
            send_text(text)

print("=" * 40)
print("  Vosk 离线语音输入 (自动打字版)")
print("  将光标放在输入位置，说话即可")
print("  按 Ctrl+C 停止")
print("=" * 40)

with sd.RawInputStream(samplerate=16000, blocksize=4000,
                       dtype='int16', channels=1, callback=callback):
    try:
        while True:
            sd.sleep(1000)
    except KeyboardInterrupt:
        print("\n语音输入已停止。")
