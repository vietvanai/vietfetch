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
Name: "connectChrome"; Description: "Chrome"; GroupDescription: "Register the VietFetch browser connector for this user"; Flags: unchecked
Name: "connectEdge"; Description: "Edge"; GroupDescription: "Register the VietFetch browser connector for this user"; Flags: unchecked
Name: "connectBrave"; Description: "Brave"; GroupDescription: "Register the VietFetch browser connector for this user"; Flags: unchecked
Name: "connectFirefox"; Description: "Firefox"; GroupDescription: "Register the VietFetch browser connector for this user"; Flags: unchecked
[Files]
Source: "..\..\dist\VietFetch\*"; DestDir: "{app}\VietFetch"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\..\dist\VietFetchHost\*"; DestDir: "{app}\VietFetchHost"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\..\dist\browser-integration\*"; DestDir: "{app}\browser-integration"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\..\dist\RELEASE_CHECKLIST.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\packaging\PREVIEW_NOTICE.txt"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\VietFetch Preview"; Filename: "{app}\VietFetch\VietFetch.exe"; WorkingDir: "{app}\VietFetch"
Name: "{autodesktop}\VietFetch Preview"; Filename: "{app}\VietFetch\VietFetch.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\VietFetchHost\VietFetchHost.exe"; Parameters: "--register-browser chrome --apply"; Tasks: connectChrome; Flags: runhidden waituntilterminated skipifsilent
Filename: "{app}\VietFetchHost\VietFetchHost.exe"; Parameters: "--register-browser edge --apply"; Tasks: connectEdge; Flags: runhidden waituntilterminated skipifsilent
Filename: "{app}\VietFetchHost\VietFetchHost.exe"; Parameters: "--register-browser brave --apply"; Tasks: connectBrave; Flags: runhidden waituntilterminated skipifsilent
Filename: "{app}\VietFetchHost\VietFetchHost.exe"; Parameters: "--register-browser firefox --apply"; Tasks: connectFirefox; Flags: runhidden waituntilterminated skipifsilent
[UninstallRun]
Filename: "{app}\VietFetchHost\VietFetchHost.exe"; Parameters: "--register-browser chrome --remove --apply"; Tasks: connectChrome; Flags: runhidden waituntilterminated skipifdoesntexist
Filename: "{app}\VietFetchHost\VietFetchHost.exe"; Parameters: "--register-browser edge --remove --apply"; Tasks: connectEdge; Flags: runhidden waituntilterminated skipifdoesntexist
Filename: "{app}\VietFetchHost\VietFetchHost.exe"; Parameters: "--register-browser brave --remove --apply"; Tasks: connectBrave; Flags: runhidden waituntilterminated skipifdoesntexist
Filename: "{app}\VietFetchHost\VietFetchHost.exe"; Parameters: "--register-browser firefox --remove --apply"; Tasks: connectFirefox; Flags: runhidden waituntilterminated skipifdoesntexist
[Run]
Filename: "{app}\VietFetch\VietFetch.exe"; Description: "Open VietFetch and finish browser setup"; Flags: postinstall nowait skipifsilent
