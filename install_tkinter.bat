@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo    Vosk 离线语音输入 - GUI 依赖安装工具
echo ============================================
echo.
echo 本工具将检测并安装 tkinter（图形界面所需依赖）
echo.

set PYTHON=.\python-embed\python.exe
set PYTHON_DIR=.\python-embed
set INSTALL_DIR=.\python-embed\Lib

:: ── 第1步：检测现有 tkinter ──
echo [1/4] 检查 tkinter 是否已安装...
%PYTHON% -c "import tkinter; print('ok')" >nul 2>&1
if %errorlevel% equ 0 (
    echo ✅ tkinter 已就绪，无需额外安装。
    echo.
    echo 你可以直接运行 start_gui.bat 启动图形界面！
    pause
    exit /b 0
)
echo ❌ tkinter 未安装，正在准备安装...
echo.

:: ── 第2步：确认 Python 版本和架构 ──
echo [2/4] 检测 Python 版本信息...
for /f "tokens=2 delims= " %%v in ('%PYTHON% --version 2^>^&1') do set PYVER=%%v
echo    Python 版本: %PYVER%

%PYTHON% -c "import struct; print(8 * struct.calcsize('P'))" > "%TEMP%\pyarch.txt" 2>&1
set /p ARCH=<"%TEMP%\pyarch.txt"
echo    架构: %ARCH% 位
del "%TEMP%\pyarch.txt" 2>nul

:: ── 第3步：尝试从系统 Python 复制 tkinter ──
echo [3/4] 查找系统中已安装的 Python（含 tkinter）...

set FOUND=
for %%d in (
    "C:\Python38"
    "C:\Python39"
    "C:\Python310"
    "C:\Python311"
    "C:\Python312"
    "C:\Python313"
    "C:\Program Files\Python38"
    "C:\Program Files\Python39"
    "C:\Program Files\Python310"
    "C:\Program Files\Python311"
    "C:\Program Files\Python312"
    "C:\Program Files\Python313"
    "C:\Program Files (x86)\Python38"
    "C:\Program Files (x86)\Python39"
    "C:\Program Files (x86)\Python310"
    "C:\Program Files (x86)\Python311"
    "C:\Program Files (x86)\Python312"
    "C:\Program Files (x86)\Python313"
    "C:\Users\%USERNAME%\AppData\Local\Programs\Python\Python38"
    "C:\Users\%USERNAME%\AppData\Local\Programs\Python\Python39"
    "C:\Users\%USERNAME%\AppData\Local\Programs\Python\Python310"
    "C:\Users\%USERNAME%\AppData\Local\Programs\Python\Python311"
    "C:\Users\%USERNAME%\AppData\Local\Programs\Python\Python312"
    "C:\Users\%USERNAME%\AppData\Local\Programs\Python\Python313"
) do (
    if exist "%%~d\Lib\tkinter\__init__.py" (
        if exist "%%~d\DLLs\_tkinter.pyd" (
            echo    ✅ 找到: %%~d
            set FOUND=%%~d
            goto :copy_tkinter
        )
    )
)

:: 尝试从 PATH 中的 python 查找
for /f "delims=" %%p in ('where python 2^>nul') do (
    set PYEXE=%%p
    for /f "delims=" %%b in ("%%~dp0..") do set PYDIR=%%~dpb
    "%%p" -c "import tkinter; print('ok')" >nul 2>&1
    if !errorlevel! equ 0 (
        for %%i in ("%%p") do set BINDIR=%%~dpi
        :: Python 3.x 标准路径：..\Lib\tkinter\ 和 ..\DLLs\_tkinter.pyd
        for %%i in ("%%~dp0..") do set PYDIR=%%~fi
        if exist "!PYDIR!\Lib\tkinter\__init__.py" (
            if exist "!PYDIR!\DLLs\_tkinter.pyd" (
                echo    ✅ 找到: !PYDIR!
                set FOUND=!PYDIR!
                goto :copy_tkinter
            )
        )
    )
)

:: 未找到系统 Python，尝试 nuget 下载
echo    ⚠ 未在系统中找到带 tkinter 的 Python 安装。
echo.
echo [4/4] 正在从 Python NuGet 包下载 tkinter...
echo    下载地址: https://www.nuget.org/api/v2/package/python
echo.
echo    需要联网下载，大约 5-10 MB ...
echo    按任意键继续（或关闭窗口取消）
pause >nul

:: 确定 Python 版本号
%PYTHON% -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" > "%TEMP%\pyver_short.txt"
set /p PYVER_SHORT=<"%TEMP%\pyver_short.txt"
del "%TEMP%\pyver_short.txt" 2>nul

if "%ARCH%"=="64" (
    set NUGET_PKG=pythonx64
) else (
    set NUGET_PKG=pythonx86
)

set NUGET_URL=https://www.nuget.org/api/v2/package/%NUGET_PKG%/%PYVER_SHORT%.10.0

echo    正在下载 %NUGET_PKG% %PYVER_SHORT%.10.0 ...
echo    下载链接: %NUGET_URL%
echo    请稍候...

:: 使用 PowerShell 下载（Win7 默认有 PowerShell）
powershell -Command "& {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12;
    $wc = New-Object System.Net.WebClient;
    try {
        $wc.DownloadFile('%NUGET_URL%', '%TEMP%\python_nuget.zip');
        Write-Host '下载完成！';
    } catch {
        Write-Host '下载失败: ' + $_.Exception.Message;
        exit 1;
    }
}" >nul 2>&1

if %errorlevel% neq 0 (
    echo ❌ 下载失败，可能是网络问题。
    echo.
    echo 建议手动安装：
    echo 1. 从 https://www.python.org/downloads/windows/ 下载
    echo    Python %PYVER_SHORT% 完整安装包（确保选中安装 tkinter）
    echo 2. 或从另一台电脑复制 tkinter 文件夹和 _tkinter.pyd 到：
    echo    %INSTALL_DIR%\tkinter\
    echo    %PYTHON_DIR%\DLLs\_tkinter.pyd
    echo    %PYTHON_DIR%\tcl\
    echo    %PYTHON_DIR%\DLLs\tcl86t.dll
    echo    %PYTHON_DIR%\DLLs\tk86t.dll
    pause
    exit /b 1
)

:: 解压并提取 tkinter 相关文件
echo    正在解压 tkinter 组件...
powershell -Command "& {
    Add-Type -AssemblyName System.IO.Compression.FileSystem;
    $zip = [System.IO.Compression.ZipFile]::OpenRead('%TEMP%\python_nuget.zip');
    $entries = $zip.Entries | Where-Object {
        $_.FullName -like 'tools/Lib/tkinter/*' -or
        $_.FullName -like 'tools/DLLs/_tkinter*' -or
        $_.FullName -like 'tools/tcl/*' -or
        $_.FullName -like 'tools/DLLs/tcl8*' -or
        $_.FullName -like 'tools/DLLs/tk8*'
    };
    $count = 0;
    foreach ($entry in $entries) {
        $path = $entry.FullName -replace '^tools/', '';
        $target = [System.IO.Path]::Combine('%INSTALL_DIR%', $path);
        $dir = [System.IO.Path]::GetDirectoryName($target);
        if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null };
        [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $target, $true);
        $count++;
    }
    $zip.Dispose();
    Write-Host ('提取完成，共 ' + $count + ' 个文件');
}"

del "%TEMP%\python_nuget.zip" 2>nul

:: 复制 tcl/tk DLL 到适当位置
if not exist "%PYTHON_DIR%\tcl\" (
    for /d %%d in ("%INSTALL_DIR%\tcl*") do (
        if exist "%%d" (
            move "%%d" "%PYTHON_DIR%\tcl\" >nul 2>&1
        )
    )
)
if not exist "%PYTHON_DIR%\DLLs\" mkdir "%PYTHON_DIR%\DLLs\" >nul 2>&1

:: ── 第4步：验证安装 ──
echo.
echo [4/4] 验证安装结果...
%PYTHON% -c "import tkinter; print('ok')" >nul 2>&1
if %errorlevel% equ 0 (
    echo ✅ tkinter 安装成功！🎉
    echo.
    echo 现在你可以运行 start_gui.bat 启动图形界面了。
) else (
    echo ❌ tkinter 仍然不可用，可能需要手动安装。
    echo.
    echo 请尝试以下方法：
    echo 方法1：安装完整版 Python（下载时勾选 tcl/tk 支持）
    echo 方法2：从完整 Python 安装目录复制以下内容：
    echo   - Lib\tkinter\         → %INSTALL_DIR%\tkinter\
    echo   - DLLs\_tkinter.pyd    → %PYTHON_DIR%\DLLs\_tkinter.pyd
    echo   - DLLs\tcl86t.dll      → %PYTHON_DIR%\DLLs\
    echo   - DLLs\tk86t.dll       → %PYTHON_DIR%\DLLs\
    echo   - tcl\                → %PYTHON_DIR%\tcl\
)
echo.
pause
