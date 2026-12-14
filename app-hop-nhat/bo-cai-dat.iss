; App Hop Nhat - bo cai dat Inno Setup (bam cai la dung, nhu
; Thanh.ngvt-Setup cu). Build bang GitHub Actions:
;   ISCC.exe /DAppVersion=<version> bo-cai-dat.iss
; Cai toan bo thu muc build-dist/app-hop-nhat (App-Hop-Nhat.exe,
; app/, obs/, python-nhung/, ffmpeg/, test bug/, tai lieu) vao
; {localappdata}\App-Hop-Nhat - khong can quyen admin va thu muc
; cai ghi duoc de app tao du-lieu/ (giong, pool, state) ngay trong
; do. Go cai dat chi xoa file da cai; du-lieu/ va thu vien da cai
; vao python-nhung luc chay KHONG bi xoa (Inno khong theo doi cac
; file tao ra sau khi cai).
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\build-dist\app-hop-nhat"
#endif

[Setup]
AppId={{739EBCC5-A727-4FB2-ABDA-FDB9CC5DFD6E}
AppName=App Hop Nhat
AppVersion={#AppVersion}
AppVerName=App Hop Nhat v{#AppVersion}
AppPublisher=Nguyen Van Thanh - WinEcom
DefaultDirName={localappdata}\App-Hop-Nhat
DefaultGroupName=App Hop Nhat
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..
OutputBaseFilename=App-Hop-Nhat-Setup-v{#AppVersion}
SetupIconFile=thanh-ngvt.ico
UninstallDisplayIcon={app}\App-Hop-Nhat.exe
UninstallDisplayName=App Hop Nhat v{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "vietnamese"; MessagesFile: "..\languages\Vietnamese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Dirs]
Name: "{app}\du-lieu"
Name: "{app}\test bug"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\App Hop Nhat"; Filename: "{app}\App-Hop-Nhat.exe"; WorkingDir: "{app}"; IconFilename: "{app}\thanh-ngvt.ico"
Name: "{autodesktop}\App Hop Nhat"; Filename: "{app}\App-Hop-Nhat.exe"; WorkingDir: "{app}"; IconFilename: "{app}\thanh-ngvt.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\App-Hop-Nhat.exe"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,App Hop Nhat}"; Flags: nowait postinstall skipifsilent
