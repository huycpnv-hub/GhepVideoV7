[Setup]
AppName=GhepVideo
AppVersion=1.0
SetupIconFile=icon.ico
DefaultDirName={localappdata}\GhepVideo
PrivilegesRequired=lowest
OutputDir=out
OutputBaseFilename=GhepVideo-Setup
[Files]
Source: "dist\GhepVideo\*"; DestDir: "{app}"; Flags: recursesubdirs
[Icons]
Name: "{userdesktop}\GhepVideo"; Filename: "{app}\GhepVideo.exe"
Name: "{userprograms}\GhepVideo"; Filename: "{app}\GhepVideo.exe"
