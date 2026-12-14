; Thanh.ngvt OpenVoice — script cai dat Inno Setup
; File nay viet bang UTF-8 (co BOM) vi co tieng Viet co dau.
; Build bang GitHub Actions: ISCC.exe setup-openvoice.iss
#define AppVersion "1.3.16"

[Setup]
AppName=Thanh.ngvt OpenVoice
AppVersion={#AppVersion}
AppVerName=Thanh.ngvt OpenVoice v{#AppVersion}
AppPublisher=Nguyễn Văn Thành — WinEcom
DefaultDirName={autopf}\Thanh.ngvt OpenVoice
DefaultGroupName=Thanh.ngvt OpenVoice
OutputBaseFilename=Thanh.ngvt-OpenVoice-Setup-v{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=no
UninstallDisplayName=Thanh.ngvt OpenVoice
SetupIconFile=thanh-ngvt.ico

[Languages]
Name: "vietnamese"; MessagesFile: "..\languages\Vietnamese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\Thanh.ngvt-OpenVoice.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\worker-doi-giong-openvoice.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\worker-version.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\VERSION.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\HUONG-DAN-openvoice.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\obs-doi-video-mux-khi-het-video.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\mux-giong-vao-video.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\HUONG-DAN-mux.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\TikTok Chong Phat Lap + Doi Giong (Mux).json"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\chong-phat-lap.shader"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\overlay.html"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\grain.html"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\interstitial.html"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\bang-dieu-khien.html"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Thanh.ngvt OpenVoice"; Filename: "{app}\Thanh.ngvt-OpenVoice.exe"
Name: "{autodesktop}\Thanh.ngvt OpenVoice"; Filename: "{app}\Thanh.ngvt-OpenVoice.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Thanh.ngvt-OpenVoice.exe"; Description: "{cm:LaunchProgram,Thanh.ngvt OpenVoice}"; Flags: nowait postinstall skipifsilent unchecked
