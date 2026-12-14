@echo off
chcp 65001 >nul
cd /d %~dp0
echo === Doi nhan nha / van tay am thanh - ban thu ===
echo.
python --version 2>nul || (echo Khong tim thay Python. Cai Python 3.10-3.12 tu python.org roi chay lai file nay. & pause & exit /b 1)
echo Cai dat thu vien (chi can lam 1 lan, lan sau chay lai se nhanh)...
python -m pip install --quiet --upgrade pip
python -m pip install --quiet "setuptools<81" pyworld soundfile numpy praat-parselmouth
if errorlevel 1 (echo Cai thu vien loi. Kiem tra mang roi chay lai. & pause & exit /b 1)
echo.
rem Neu keo file video/.wav tha truc tiep len file .bat thi dung luon file do.
if not "%~1"=="" (
  set "AUDIO=%~1"
  goto chay
)
:hoi_file
echo Keo file video (.mp4/.mov/.mkv) hoac .wav vao cua so nay roi Enter (go bo roi Enter de thoat):
set "AUDIO="
set /p AUDIO=File:
if not defined AUDIO (echo Chua nhap gi ca. Keo file vao roi Enter. & goto hoi_file)
if /i "%AUDIO%"=="bo" exit /b 0
set AUDIO=%AUDIO:"=%
if not exist "%AUDIO%" (echo Khong thay file: %AUDIO% & echo Thu lai: keo file vao roi Enter. & goto hoi_file)
:chay
echo.
python doi_nhan_nha.py "%AUDIO%" --kiem-tra
echo.
pause
