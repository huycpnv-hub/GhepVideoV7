[Setup]
AppId=GhepVideo
AppName=Huy Cap Studio
AppVersion=1.0
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\icon.ico
DefaultDirName={localappdata}\GhepVideo
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=out
OutputBaseFilename=GhepVideo-Setup
[InstallDelete]
Type: files; Name: "{userdesktop}\GhepVideo.lnk"
Type: files; Name: "{userprograms}\GhepVideo.lnk"
[Files]
Source: "dist\GhepVideo\*"; DestDir: "{app}"; Flags: recursesubdirs
Source: "icon.ico"; DestDir: "{app}"
[Icons]
Name: "{userdesktop}\Huy Cap Studio"; Filename: "{app}\GhepVideo.exe"; IconFilename: "{app}\icon.ico"
Name: "{userprograms}\Huy Cap Studio"; Filename: "{app}\GhepVideo.exe"; IconFilename: "{app}\icon.ico"
