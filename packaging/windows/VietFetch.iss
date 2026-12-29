#define AppName "VietFetch"
#ifndef AppVersion
#error AppVersion is required. Build via tools/package_native.py
#endif
[Setup]
AppId={{D789AE55-2CF4-49CB-8C3B-5A3DA385D788}
AppName={#AppName} Preview
AppVersion={#AppVersion}
AppPublisher=VietFetch
DefaultDirName={localappdata}\Programs\VietFetch
DefaultGroupName=VietFetch
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
UninstallDisplayIcon={app}\VietFetch\VietFetch.exe
SetupIconFile=..\..\flowdown\assets\VietFetch.ico
OutputDir=..\..\release-out
OutputBaseFilename=VietFetch-{#AppVersion}-preview-windows-x64-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
CloseApplications=yes
RestartApplications=no
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
[Files]
Source: "..\..\dist\VietFetch\*"; DestDir: "{app}\VietFetch"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\..\dist\VietFetchHost\*"; DestDir: "{app}\VietFetchHost"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\..\dist\browser-integration\*"; DestDir: "{app}\browser-integration"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\..\dist\RELEASE_CHECKLIST.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\packaging\PREVIEW_NOTICE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\NOTICE.md"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\VietFetch Preview"; Filename: "{app}\VietFetch\VietFetch.exe"; WorkingDir: "{app}\VietFetch"
Name: "{autodesktop}\VietFetch Preview"; Filename: "{app}\VietFetch\VietFetch.exe"; Tasks: desktopicon
; No auto-launch, browser registration, elevation, or deletion of the legacy data folder.
