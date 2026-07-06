@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo   Vosk 离线语音输入 - 图形界面版
echo ============================================
echo.

:: 检查 tkinter 是否可用
.\python-embed\python.exe -c "import tkinter; print('ok')" >nul 2>&1
if %errorlevel% neq 0 (
    echo ⚠ 缺少图形界面依赖 (tkinter)
    echo.
    echo 请先运行 install_tkinter.bat 安装所需组件。
    echo 或按任意键强制启动（可能报错）...
    pause >nul
)

echo 正在启动图形界面...
start "" /B .\python-embed\python.exe dictation_gui.py

:: 如果是双击运行，等一会再退出，方便看消息
timeout /t 1 /nobreak >nul
