@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==========================================
echo    Vosk 离线语音输入 - 环境检测工具
echo ==========================================
echo.
echo [1/5] 检查 Python 解释器...
.\python-embed\python.exe --version
if %errorlevel% neq 0 (
    echo ❌ Python 解释器异常，请检查 python-embed 文件夹。
    pause
    exit /b 1
) else (
    echo ✅ Python 正常
)
echo.
echo [2/5] 检查 VC++ 运行库...
.\python-embed\python.exe -c "import ctypes; ctypes.CDLL('vcruntime140.dll')" >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ 缺少必要的 VC++ 运行库，正在为您安装...
    if exist "vcredist_x64.exe" (
        echo 正在静默安装 VC++ 运行库，请稍候...
        vcredist_x64.exe /quiet /norestart
        echo 安装完成，请重新运行 check_env.bat 验证。
    ) else (
        echo 找不到 vcredist_x64.exe，请确保安装程序与本工具在同一文件夹。
    )
    pause
    exit /b 1
) else (
    echo ✅ VC++ 运行库正常
)
echo.
echo [3/5] 检查 Vosk 模型文件...
if exist "vosk-model-small-cn-0.22\am\final.mdl" (
    echo ✅ 模型文件存在
) else (
    echo ❌ 模型文件夹不完整，请重新解压。
    pause
    exit /b 1
)
echo.
echo [4/5] 检查核心依赖库 (vosk)...
.\python-embed\python.exe -c "import vosk; print('vosk version:', vosk.__version__)"
if %errorlevel% neq 0 (
    echo ❌ vosk 模块导入失败，请检查是否已安装 VC++ 运行库。
    echo    可运行本目录下的 vcredist_x64.exe 后重试。
    pause
    exit /b 1
) else (
    echo ✅ vosk 模块正常
)
echo.
echo [5/5] 检查麦克风设备...
.\python-embed\python.exe -c "import sounddevice as sd; devs = sd.query_devices(); print('发现', len(devs), '个音频设备'); input_devs = [d['name'] for d in devs if d['max_input_channels'] > 0]; print('输入设备:', input_devs if input_devs else '无')"
if %errorlevel% neq 0 (
    echo ❌ 无法枚举音频设备，请检查麦克风驱动。
    pause
    exit /b 1
) else (
    echo ✅ 麦克风设备检查通过
)
echo.
echo ==========================================
echo   环境检测全部通过，可以开始语音听写！
echo ==========================================
pause