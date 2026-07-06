# -*- coding: utf-8 -*-
"""
Vosk 离线语音输入 - 图形界面版
基于 tkinter 的语音识别可视化界面，支持 Win7

使用前请先运行 install_tkinter.bat 安装界面依赖，
或确保系统 Python 已安装 tkinter。
"""

import tkinter as tk
from tkinter import ttk, scrolledtext
import threading
import queue
import json
import sys
import os
import math
import time
import ctypes
from ctypes import wintypes

# ── 全局配置 ─────────────────────────────────────────────
APP_TITLE = "Vosk 离线语音输入"
APP_GEOMETRY = "600x480"
MODEL_DIR = "vosk-model-small-cn-0.22"
SAMPLE_RATE = 16000
BLOCK_SIZE = 4000

# 状态颜色
COLOR_IDLE = "#666666"
COLOR_LISTENING = "#22aa22"
COLOR_STOPPING = "#cc8800"
COLOR_ERROR = "#cc3333"

# ── Win32 SendInput（从 dictation.py 复用） ──────────────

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
KEYEVENTF_KEYUP = 0x0002


def send_text(text):
    """通过 SendInput 将文本逐个字符发送到当前焦点窗口"""
    for char in text:
        ki = KEYBDINPUT(0, ord(char), KEYEVENTF_UNICODE, 0, None)
        inp_down = INPUT(INPUT_KEYBOARD, ki)
        ctypes.windll.user32.SendInput(1, ctypes.byref(inp_down), ctypes.sizeof(INPUT))
        ki.dwFlags = KEYEVENTF_UNICODE | KEYEVENTF_KEYUP
        inp_up = INPUT(INPUT_KEYBOARD, ki)
        ctypes.windll.user32.SendInput(1, ctypes.byref(inp_up), ctypes.sizeof(INPUT))
        time.sleep(0.01)


# ── 音频处理线程 ─────────────────────────────────────────

class AudioProcessor(threading.Thread):
    """后台音频捕获 + Vosk 识别线程"""

    def __init__(self, model_dir, callback, vu_callback):
        super().__init__(daemon=True)
        self.model_dir = model_dir
        self.callback = callback          # 识别到文本时调用
        self.vu_callback = vu_callback    # 音量回调
        self._stop_event = threading.Event()
        self._model = None
        self._rec = None
        self._stream = None
        self.error = None

    def stop(self):
        self._stop_event.set()

    def run(self):
        try:
            import vosk
            import sounddevice as sd

            # 加载模型
            model_path = self.model_dir
            if not os.path.isabs(model_path):
                model_path = os.path.join(os.path.dirname(__file__), model_path)

            if not os.path.exists(os.path.join(model_path, "am", "final.mdl")):
                self.callback("[错误] 找不到语音模型文件，请检查模型目录")
                return

            self._model = vosk.Model(model_path)
            self._rec = vosk.KaldiRecognizer(self._model, SAMPLE_RATE)

            # 打开麦克风流
            def audio_callback(indata, frames, time_info, status):
                if status:
                    print(f"音频状态: {status}", file=sys.stderr)
                if self._stop_event.is_set():
                    raise sd.CallbackStop

                # 计算音量（RMS）
                try:
                    samples = indata.flatten()
                    rms = math.sqrt(sum(s * s for s in samples) / max(len(samples), 1))
                    db = min(100, max(0, (rms * 200)))
                    self.vu_callback(db)
                except Exception:
                    pass

                # 语音识别
                if self._rec.AcceptWaveform(bytes(indata)):
                    result = json.loads(self._rec.Result())
                    text = result.get("text", "").strip()
                    if text:
                        self.callback(text)
                else:
                    # 获取部分识别结果（实时显示）
                    partial = json.loads(self._rec.PartialResult())
                    partial_text = partial.get("partial", "").strip()
                    if partial_text:
                        self.callback(partial_text, partial=True)

            self._stream = sd.RawInputStream(
                samplerate=SAMPLE_RATE,
                blocksize=BLOCK_SIZE,
                dtype='int16',
                channels=1,
                callback=audio_callback
            )
            self._stream.start()

            # 保持线程运行直到收到停止信号
            while not self._stop_event.is_set():
                sd.sleep(200)

        except ImportError as e:
            module_name = str(e).split("'")[1] if "'" in str(e) else str(e)
            self.error = f"缺少模块: {module_name}\n请在 Win7 上运行 install_tkinter.bat 检查环境"
            self.callback(f"[错误] {self.error}")
        except Exception as e:
            self.error = str(e)
            self.callback(f"[错误] {e}")
        finally:
            self._cleanup()

    def _cleanup(self):
        """清理资源"""
        try:
            if self._stream:
                self._stream.stop()
                self._stream.close()
        except Exception:
            pass


# ── 主界面 ───────────────────────────────────────────────

class VoiceInputApp(tk.Tk):
    """语音输入图形界面"""

    def __init__(self):
        super().__init__()

        self.title(APP_TITLE)
        self.geometry(APP_GEOMETRY)
        self.minsize(480, 360)
        self.resizable(True, True)

        # 窗口居中
        self.update_idletasks()
        w = self.winfo_width()
        h = self.winfo_height()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.geometry(f"+{x}+{y}")

        # 状态变量
        self.is_listening = False
        self.auto_type = tk.BooleanVar(value=True)
        self.last_final_text = ""
        self.vu_level = tk.DoubleVar(value=0)

        # 通信队列（线程→GUI）
        self.text_queue = queue.Queue()
        self.vu_queue = queue.Queue()

        # 音频处理器
        self.processor = None

        # 构建 UI
        self._build_ui()

        # 启动轮询队列
        self._poll_queues()

        # 窗口关闭事件
        self.protocol("WM_DELETE_WINDOW", self._on_closing)

    # ── UI 构建 ───────────────────────────────────────

    def _build_ui(self):
        """构建界面布局"""

        # 使用 ttk 主题（Win7 原生风格）
        style = ttk.Style()
        style.theme_use("vista" if "vista" in style.theme_names() else "default")

        # 主容器
        main_frame = ttk.Frame(self, padding=12)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # ── 标题 ──
        title_label = ttk.Label(
            main_frame,
            text="🎙️ 离线语音输入",
            font=("Segoe UI", 14, "bold")
        )
        title_label.pack(anchor=tk.W, pady=(0, 8))

        # ── 文本显示区 ──
        text_frame = ttk.LabelFrame(main_frame, text="识别结果", padding=4)
        text_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        self.text_display = scrolledtext.ScrolledText(
            text_frame,
            wrap=tk.WORD,
            font=("Microsoft YaHei", 11),
            state=tk.DISABLED,
            relief=tk.FLAT,
            borderwidth=1,
            bg="#f8f8f8",
        )
        self.text_display.pack(fill=tk.BOTH, expand=True)

        # ── 状态和音量条 ──
        status_frame = ttk.Frame(main_frame)
        status_frame.pack(fill=tk.X, pady=(0, 8))

        # 状态指示器
        self.status_canvas = tk.Canvas(
            status_frame,
            width=16,
            height=16,
            highlightthickness=0,
            relief=tk.FLAT,
            bg=self.cget("bg") or "#f0f0f0"
        )
        self.status_canvas.pack(side=tk.LEFT, padx=(0, 6))
        self._draw_status_dot(COLOR_IDLE)

        self.status_label = ttk.Label(status_frame, text="就绪", font=("Segoe UI", 9))
        self.status_label.pack(side=tk.LEFT, padx=(0, 16))

        # 音量条
        vol_label = ttk.Label(status_frame, text="音量:", font=("Segoe UI", 9))
        vol_label.pack(side=tk.LEFT, padx=(0, 4))

        self.vu_bar = ttk.Progressbar(
            status_frame,
            length=120,
            mode="determinate",
            maximum=100,
            value=0
        )
        self.vu_bar.pack(side=tk.LEFT)

        # ── 控制按钮区域 ──
        control_frame = ttk.Frame(main_frame)
        control_frame.pack(fill=tk.X)

        # 开始/停止按钮
        self.btn_start = ttk.Button(
            control_frame,
            text="🎤 开始识别",
            command=self._toggle_recognition,
            width=14,
        )
        self.btn_start.pack(side=tk.LEFT, padx=(0, 8))

        # 自动打字复选框
        self.chk_autotype = ttk.Checkbutton(
            control_frame,
            text="自动打字到当前窗口",
            variable=self.auto_type,
        )
        self.chk_autotype.pack(side=tk.LEFT, padx=(8, 0))

        # 清空按钮
        self.btn_clear = ttk.Button(
            control_frame,
            text="清空",
            command=self._clear_text,
            width=6,
        )
        self.btn_clear.pack(side=tk.RIGHT)

    def _draw_status_dot(self, color):
        """绘制状态圆点"""
        self.status_canvas.delete("dot")
        r = 6
        x, y = 8, 8
        self.status_canvas.create_oval(
            x - r, y - r, x + r, y + r,
            fill=color,
            outline="",
            tags="dot"
        )

    # ── 按钮事件 ─────────────────────────────────────

    def _toggle_recognition(self):
        if self.is_listening:
            self._stop_recognition()
        else:
            self._start_recognition()

    def _start_recognition(self):
        """开始语音识别"""
        if self.is_listening:
            return

        self.is_listening = True
        self.btn_start.config(text="⏹ 停止识别")
        self._set_status("正在初始化...", COLOR_STOPPING)

        # 清空上一次的文本
        self.last_final_text = ""
        self._clear_text()

        # 启动后台线程
        self.processor = AudioProcessor(
            model_dir=MODEL_DIR,
            callback=self._on_text_received,
            vu_callback=self._on_vu_level
        )
        self.processor.start()

        self._set_status("正在聆听...", COLOR_LISTENING)
        self._draw_status_dot(COLOR_LISTENING)

    def _stop_recognition(self):
        """停止语音识别"""
        if not self.is_listening:
            return

        self._set_status("正在停止...", COLOR_STOPPING)
        self.is_listening = False

        if self.processor:
            self.processor.stop()
            self.processor = None

        self.btn_start.config(text="🎤 开始识别")
        self._set_status("已停止", COLOR_IDLE)
        self._draw_status_dot(COLOR_IDLE)
        self.vu_bar["value"] = 0

    def _clear_text(self):
        """清空文本显示区"""
        self.text_display.config(state=tk.NORMAL)
        self.text_display.delete(1.0, tk.END)
        self.text_display.config(state=tk.DISABLED)
        self.last_final_text = ""

    # ── UI 更新（线程安全） ──────────────────────────

    def _on_text_received(self, text, partial=False):
        """从识别线程收到文本（任何线程调用）"""
        self.text_queue.put((text, partial))

    def _on_vu_level(self, level):
        """从音频线程收到音量值（任何线程调用）"""
        self.vu_queue.put(level)

    def _poll_queues(self):
        """轮询队列，更新 UI（主线程定时调用）"""
        # 处理文本队列
        try:
            while True:
                text, partial = self.text_queue.get_nowait()

                if text.startswith("[错误]") or text.startswith("[警告]"):
                    # 错误/警告消息
                    self.text_display.config(state=tk.NORMAL)
                    self.text_display.insert(tk.END, text + "\n")
                    self.text_display.see(tk.END)
                    self.text_display.config(state=tk.DISABLED)
                    if text.startswith("[错误]"):
                        self._set_status("出错", COLOR_ERROR)
                        self._draw_status_dot(COLOR_ERROR)
                        self.btn_start.config(text="🎤 开始识别")
                        self.is_listening = False
                    continue

                if partial:
                    # 部分识别（实时显示）
                    self.text_display.config(state=tk.NORMAL)
                    # 删除上一行部分结果
                    last_line_start = self.text_display.index("end-2l")
                    last_line_end = self.text_display.index("end-1c")
                    self.text_display.delete(last_line_start, last_line_end)
                    self.text_display.insert(tk.END, text + "\n")
                    self.text_display.see(tk.END)
                    self.text_display.config(state=tk.DISABLED)
                else:
                    # 完整识别结果
                    self.text_display.config(state=tk.NORMAL)
                    # 删除最后一行（如果有部分结果）
                    lines = self.text_display.get(1.0, tk.END).strip().split("\n")
                    if lines and lines[-1] and not lines[-1].startswith("[") and self.text_display.index("end-2l") != "1.0":
                        try:
                            last_line_start = self.text_display.index("end-2l")
                            last_line_end = self.text_display.index("end-1c")
                            last_line = self.text_display.get(last_line_start, last_line_end).strip()
                            # 仅当最后一行看起来是部分结果（一般较短）时才覆盖
                            if len(last_line) < 50:
                                self.text_display.delete(last_line_start, last_line_end)
                        except tk.TclError:
                            pass

                    self.text_display.insert(tk.END, text + "\n")
                    self.text_display.see(tk.END)
                    self.text_display.config(state=tk.DISABLED)
                    self.last_final_text = text

                    # 自动打字
                    if self.auto_type.get():
                        try:
                            send_text(text + " ")
                        except Exception as e:
                            print(f"打字出错: {e}", file=sys.stderr)

        except queue.Empty:
            pass

        # 处理音量队列
        try:
            while True:
                level = self.vu_queue.get_nowait()
                self.vu_bar["value"] = level
        except queue.Empty:
            pass

        # 继续轮询
        self.after(50, self._poll_queues)

    def _set_status(self, msg, color=None):
        """更新状态文字"""
        self.status_label.config(text=msg)
        if color:
            self._draw_status_dot(color)

    # ── 窗口关闭 ─────────────────────────────────────

    def _on_closing(self):
        """关闭窗口时清理"""
        if self.is_listening:
            self._stop_recognition()
        self.destroy()


# ── 启动入口 ─────────────────────────────────────────────

def main():
    app = VoiceInputApp()
    try:
        app.mainloop()
    except KeyboardInterrupt:
        app._on_closing()


if __name__ == "__main__":
    main()
