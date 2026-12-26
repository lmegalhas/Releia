; Instalador do Windows: iscc /DVersao=0.3.0 empacotar\instalador.iss
; Instala só para quem está usando, sem pedir senha de administrador. Desinstalar não apaga os livros.
[Setup]
AppId={{6E3B0B0C-6B7E-4F55-9D0B-0D5D6B1B7A41}
AppName=Releia
AppVersion={#Versao}
AppPublisher=Releia
DefaultDirName={localappdata}\Programs\Releia
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=releia.ico
UninstallDisplayIcon={app}\Releia.exe
ChangesAssociations=yes
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
OutputDir=..\dist
OutputBaseFilename=Releia-Instalador

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "atalho"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Releia\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{userprograms}\Releia"; Filename: "{app}\Releia.exe"
Name: "{userdesktop}\Releia"; Filename: "{app}\Releia.exe"; Tasks: atalho

[Registry]
; O projeto (.releia) abre com dois cliques. Nos outros livros, o Releia aparece em "Abrir com", sem tirar o programa que a pessoa já usa.
Root: HKCU; Subkey: "Software\Classes\Releia.Livro"; ValueType: string; ValueData: "Livro do Releia"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\Releia.Livro\DefaultIcon"; ValueType: string; ValueData: "{app}\Releia.exe,0"
Root: HKCU; Subkey: "Software\Classes\Releia.Livro\shell\open\command"; ValueType: string; ValueData: """{app}\Releia.exe"" ""%1"""
Root: HKCU; Subkey: "Software\Classes\.releia"; ValueType: string; ValueData: "Releia.Livro"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\.epub\OpenWithProgids"; ValueType: string; ValueName: "Releia.Livro"; ValueData: ""; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\.docx\OpenWithProgids"; ValueType: string; ValueName: "Releia.Livro"; ValueData: ""; Flags: uninsdeletevalue

[Run]
Filename: "{app}\Releia.exe"; Description: "{cm:LaunchProgram,Releia}"; Flags: nowait postinstall skipifsilent
