@echo off
cd /d "%~dp0"
echo Sedang Menjalankan Sistem Prediksi...
echo.
echo Pastikan XAMPP sudah Start.
echo Jangan ditutup, cukup di-minimize saja.
echo.
".\venv\Scripts\python.exe" app.py
pause