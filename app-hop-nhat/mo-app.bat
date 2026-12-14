@echo off
cd /d "%~dp0"
echo === App hop nhat - chong phat lap + doi giong v1.7.1 (ban web du phong) ===
echo.
rem ffmpeg kem app (ban exe kem thu muc ffmpeg\) len dau PATH de
rem server + worker nhan, may moi khong can cai ffmpeg he thong.
if exist "%~dp0ffmpeg\ffmpeg.exe" (
  if exist "%~dp0ffmpeg\ffprobe.exe" (
    set "PATH=%~dp0ffmpeg;%PATH%"
    echo ffmpeg: KEM app ^(%~dp0ffmpeg^)
  ) else (
    echo CANH BAO: thu muc ffmpeg\ kem app thieu ffprobe.exe - giai nen lai tron goi exe.
  )
) else (
  where ffmpeg >nul 2>nul && echo ffmpeg: HE THONG tren PATH
  where ffmpeg >nul 2>nul || echo CANH BAO: khong co ffmpeg kem app lan tren PATH - cac khau tach/ghep tieng se loi.
)
set "PYTHON="
if exist "%~dp0python-nhung\python.exe" set PYTHON="%~dp0python-nhung\python.exe"
if not defined PYTHON (
  python --version >nul 2>nul && set "PYTHON=python"
)
if not defined PYTHON (
  py -3 --version >nul 2>nul && set "PYTHON=py -3"
)
if not defined PYTHON (
  echo Khong tim thay Python nhung ^(python-nhung\python.exe^) lan Python he thong.
  echo Giai nen lai tron goi exe, hoac cai Python 3.10-3.12 tu python.org
  echo va nho tick o "Add python.exe to PATH" khi cai, roi chay lai.
  pause
  exit /b 1
)
%PYTHON% --version
if errorlevel 1 (echo Python khong chay duoc. Giai nen lai tron goi exe roi chay lai. & pause & exit /b 1)
rem Bo pip khi thu vien da du (khoi dong nhanh); mo-app.bat --ep-cai de ep cai lai.
set "EP_CAI="
if /i "%~1"=="--ep-cai" set "EP_CAI=1"
if not defined EP_CAI (
  %PYTHON% -c "import importlib.metadata as m; pkgs=['faster-whisper','soundfile','numpy','omnivoice','pyworld','praat-parselmouth','librosa','eng-to-ipa','inflect','unidecode','pypinyin','cn2an','jieba','triton-windows','setuptools']; [m.version(p) for p in pkgs]; assert int(m.version('setuptools').split('.')[0])<81" >nul 2>nul
  if not errorlevel 1 (
    echo Thu vien da cai du - bo qua pip install ^(khoi dong nhanh^).
    goto :kiem_tra_gpu
  )
)
echo Cai dat thu vien (lan dau se lau, can mang)...
%PYTHON% -m pip install --quiet --upgrade pip
if errorlevel 1 (echo Nang cap pip loi. Kiem tra mang roi chay lai. & pause & exit /b 1)
%PYTHON% -m pip install --quiet faster-whisper soundfile numpy omnivoice
if errorlevel 1 (echo Cai thu vien loi. Kiem tra mang roi chay lai. & pause & exit /b 1)
%PYTHON% -m pip install --quiet "setuptools<81" pyworld praat-parselmouth
if errorlevel 1 (echo Cai thu vien loi. Kiem tra mang roi chay lai. & pause & exit /b 1)
%PYTHON% -m pip install --quiet librosa eng_to_ipa inflect unidecode pypinyin cn2an jieba
if errorlevel 1 (echo Cai thu vien loi. Kiem tra mang roi chay lai. & pause & exit /b 1)
echo Goi nho OpenVoice da san (repo + checkpoint chi tai khi bam nut Cai OpenVoice trong app).
%PYTHON% -m pip install --quiet triton-windows
if errorlevel 1 (echo Cai thu vien loi. Kiem tra mang roi chay lai. & pause & exit /b 1)
:kiem_tra_gpu
echo Kiem tra GPU...
where nvidia-smi >nul 2>nul
if errorlevel 1 (
  echo CANH BAO: khong thay card/driver NVIDIA ^(nvidia-smi^). App van chay
  echo duoc bang CPU nhung cham hon nhieu. Co card NVIDIA thi cai driver
  echo moi nhat tu nvidia.com roi chay lai de dung GPU.
) else (
  nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
)
%PYTHON% -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)" >nul 2>nul
if errorlevel 1 (
  where nvidia-smi >nul 2>nul
  if not errorlevel 1 (
    echo Chua co PyTorch ban GPU - dang cai ban CUDA, tai khoang 2,5GB, chi 1 lan...
    %PYTHON% -m pip install --force-reinstall torch torchaudio --index-url https://download.pytorch.org/whl/cu128
    if errorlevel 1 (echo Cai PyTorch CUDA loi. Kiem tra mang roi chay lai. & pause & exit /b 1)
  )
  %PYTHON% -c "import torch; print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'chua nhan GPU - chay CPU cham hon')"
) else (
  %PYTHON% -c "import torch; print('Da co GPU:', torch.cuda.get_device_name(0))"
)
echo.
echo Mo giao dien tai http://127.0.0.1:8765 (trinh duyet se tu mo)
echo Giu cua so nay mo trong luc dung. Dong cua so = tat giao dien.
echo Du lieu nam trong thu muc du-lieu\ canh file nay.
echo Loi tu dong ghi vao thu muc "test bug" - bao loi thi tai goi zip o cuoi giao dien gui Muse.
echo.
%PYTHON% "%~dp0app\giao-dien.py"
pause
