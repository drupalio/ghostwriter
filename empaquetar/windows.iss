; El instalador de Windows: se instala solo para quien lo abre, sin pedir permisos de administrador. Lo llama construir.sh.
[Setup]
AppId={{6E0B5C1D-3B0F-4B57-9E53-2A5C8E6A7D21}
AppName=Ghostwriter
AppVersion={#Version}
AppPublisher=Ghostwriter
AppPublisherURL=https://github.com/drupalio/ghostwriter
DefaultDirName={autopf}\Ghostwriter
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
CloseApplications=force
SetupIconFile=..\icono.ico
UninstallDisplayIcon={app}\Ghostwriter.exe
WizardStyle=modern
OutputDir=salida
OutputBaseFilename=Ghostwriter-windows

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "escritorio"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
; lo de la versión anterior: si no, se quedarían mezcladas
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "salida\app\Ghostwriter\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Ghostwriter"; Filename: "{app}\Ghostwriter.exe"
Name: "{autodesktop}\Ghostwriter"; Filename: "{app}\Ghostwriter.exe"; Tasks: escritorio

[Run]
Filename: "{app}\Ghostwriter.exe"; Description: "{cm:LaunchProgram,Ghostwriter}"; Flags: nowait postinstall skipifsilent
