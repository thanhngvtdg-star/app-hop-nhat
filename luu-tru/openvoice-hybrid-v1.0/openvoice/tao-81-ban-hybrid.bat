@echo off
cd /d %~dp0
echo === OpenVoice + DSP Hybrid - tao 81 ban bien the cho 1 mau giong hay nhat ===
echo.
set "PYTHON="
python --version >nul 2>nul && set "PYTHON=python"
if not defined PYTHON (
  py -3 --version >nul 2>nul && set "PYTHON=py -3"
)
if not defined PYTHON (
  echo Khong tim thay Python. Cai Python 3.10-3.12 tu python.org
  echo va nho tick o "Add python.exe to PATH" khi cai, roi chay lai file nay.
  pause
  exit /b 1
)
%PYTHON% --version
echo Cai dat thu vien (chi can lam 1 lan, lan sau chay lai se nhanh)...
%PYTHON% -m pip install --quiet --upgrade pip
%PYTHON% -m pip install --quiet "setuptools<81" pyworld soundfile numpy praat-parselmouth
if errorlevel 1 (echo Cai thu vien loi. Kiem tra mang roi chay lai. & pause & exit /b 1)
echo.
rem Neu keo file .wav tha truc tiep len file .bat thi dung luon file do.
if not "%~1"=="" (
  set "AUDIO=%~1"
  goto hoi_mau
)
:hoi_file
echo Keo file giong hay nhat (vd C:\OBS-AntiReplay\audio-doi-giong\da-doi\giong-v07.wav) vao cua so nay roi Enter (go bo roi Enter de thoat):
set "AUDIO="
set /p AUDIO=File:
if not defined AUDIO (echo Chua nhap gi ca. Keo file vao roi Enter. & goto hoi_file)
if /i "%AUDIO%"=="bo" exit /b 0
set AUDIO=%AUDIO:"=%
if not exist "%AUDIO%" (echo Khong thay file: %AUDIO% & echo Thu lai: keo file vao roi Enter. & goto hoi_file)
:hoi_mau
echo.
echo Ten mau de dat thu muc (vd v07 - lay theo so file giong-v07.wav, chi go chu va so, khong dau cach):
set "MAU="
set /p MAU=Ten mau:
if not defined MAU (echo Chua nhap ten mau. & goto hoi_mau)
echo.
echo Se tao 81 ban cho mau %MAU% vao:
echo   C:\OBS-AntiReplay-Hybrid\audio-doi-giong\da-bien-tau\%MAU%\
echo (uoc tinh ~40 phut cho file 30 phut chay 4 nhan; chay nen duoc, cu de cua so mo)
echo.
%PYTHON% doi_nhan_nha.py "%AUDIO%" --lam-nhieu-ban 81 --song-song 4 --kiem-tra --outdir "C:\OBS-AntiReplay-Hybrid\audio-doi-giong\da-bien-tau\%MAU%"
echo.
echo Xong. Kiem tra thu muc tren co du 81 file *_ban1.wav ... *_ban81.wav + danh-sach-ban.txt roi lam tiep mau khac (chay lai file .bat nay).
pause
