@echo off
cd /d %~dp0
echo === OmniVoice khop khau hinh - chay thu tren doan mau 56 giay ===
echo.
set "PYTHON="
python --version >nul 2>nul && set "PYTHON=python"
if not defined PYTHON (
  py -3 --version >nul 2>nul && set "PYTHON=py -3"
)
if not defined PYTHON (
  echo Khong tim thay Python. Cai Python 3.10-3.12 tu python.org
  echo va nho tick o "Add python.exe to PATH" khi cai, roi chay lai.
  pause
  exit /b 1
)
%PYTHON% --version
echo Cai dat thu vien (lan dau se lau, can mang)...
%PYTHON% -m pip install --quiet --upgrade pip
%PYTHON% -m pip install --quiet faster-whisper soundfile numpy omnivoice
%PYTHON% -m pip install --quiet triton-windows
if errorlevel 1 (echo Cai thu vien loi. Kiem tra mang roi chay lai. & pause & exit /b 1)
echo Kiem tra GPU...
%PYTHON% -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)" >nul 2>nul
if errorlevel 1 (
  echo Chua co PyTorch ban GPU - dang cai ban CUDA, tai khoang 2,5GB, chi 1 lan...
  %PYTHON% -m pip install --force-reinstall torch torchaudio --index-url https://download.pytorch.org/whl/cu128
  if errorlevel 1 (echo Cai PyTorch CUDA loi. Kiem tra mang roi chay lai. & pause & exit /b 1)
  %PYTHON% -c "import torch; print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'van chua nhan GPU')"
) else (
  %PYTHON% -c "import torch; print('Da co GPU:', torch.cuda.get_device_name(0))"
)
echo.
echo === Buoc 2: OmniVoice doc 14 cum mau (lan dau tu tai model ve) ===
%PYTHON% doc-omnivoice.py --thumuc mau-56s
if errorlevel 1 (echo Buoc doc loi. Xem thong bao o tren. & pause & exit /b 1)
echo.
echo === Buoc 3: ghep khop timeline goc ===
%PYTHON% ghep-khop.py --thumuc mau-56s
echo.
echo Xong: file mau-56s\audio-khop.wav
echo Mux file nay vao video goc de xem khop khau hinh va nghe chat giong.
echo (Muon clone giong rieng: python doc-omnivoice.py --thumuc mau-56s --ref-wav giong-mau.wav --ref-text "loi thoai cua mau")
pause
