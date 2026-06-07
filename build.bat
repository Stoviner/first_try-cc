@echo off
chcp 65001 >nul
echo ========================================
echo   🍅 番茄钟 - 打包为 .exe
echo ========================================
echo.

:: Clean old build
if exist "dist" rmdir /s /q "dist"
if exist "build" rmdir /s /q "build"
if exist "*.spec" del /q "*.spec"

echo [1/2] 正在打包...
pyinstaller --onefile --windowed --name "Pomodoro" pomodoro.py

if %ERRORLEVEL% NEQ 0 (
    echo 打包失败！
    pause
    exit /b 1
)

echo.
echo [2/2] 打包完成！
echo.
echo 输出文件: dist\Pomodoro.exe
echo.
pause
