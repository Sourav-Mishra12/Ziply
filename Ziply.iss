#define AppVersion "0.9.0"
[Setup]
AppId=Ziply.Desktop
AppName=Ziply
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\Ziply
DefaultGroupName=Ziply
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=release
OutputBaseFilename=Ziply-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\Ziply.exe
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
Name: "contextmenu"; Description: "Add Open with Ziply to folder right-click menus"; Flags: unchecked

[Files]
Source: "dist\Ziply\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Ziply"; Filename: "{app}\Ziply.exe"
Name: "{userdesktop}\Ziply"; Filename: "{app}\Ziply.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Classes\Directory\shell\Ziply.OpenFolder"; ValueType: string; ValueName: ""; ValueData: "Open with Ziply"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\Directory\shell\Ziply.OpenFolder"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Single"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\Directory\shell\Ziply.OpenFolder\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Ziply.exe"" ""%1"""; Tasks: contextmenu

[Run]
Filename: "{app}\Ziply.exe"; Description: "Launch Ziply"; Flags: nowait postinstall skipifsilent
