; Inno Setup: Setup for RomCleanupWorkbench.exe (Merkliste 114). Built by build_windows.ps1, which gives
; /DAppVersion=... and has built the folder dist\RomCleanupWorkbench with PyInstaller before.
; Installs for the user alone, without administrator rights, to %LOCALAPPDATA%\Programs.

#ifndef AppVersion
  #define AppVersion "0.0"
#endif

[Setup]
AppId={{0F86490E-C424-4C98-A1CE-C32185869311}
AppName=Rom Cleanup Workbench
AppVersion={#AppVersion}
AppPublisher=arved9926
AppPublisherURL=https://github.com/arved9926/rom-cleanup-workbench
AppSupportURL=https://github.com/arved9926/rom-cleanup-workbench/issues
DefaultDirName={autopf}\Rom Cleanup Workbench
DefaultGroupName=Rom Cleanup Workbench
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=Output
OutputBaseFilename=RomCleanupWorkbench-{#AppVersion}-Setup
UninstallDisplayName=Rom Cleanup Workbench
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\RomCleanupWorkbench.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=auto

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl"

[CustomMessages]
en.Tutorial=Rom Cleanup Workbench - Tutorial
de.Tutorial=Rom Cleanup Workbench - Tutorial
it.Tutorial=Rom Cleanup Workbench - Tutorial
es.Tutorial=Rom Cleanup Workbench - Tutorial
fr.Tutorial=Rom Cleanup Workbench - Tutoriel
ja.Tutorial=Rom Cleanup Workbench - チュートリアル

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\RomCleanupWorkbench\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Rom Cleanup Workbench"; Filename: "{app}\RomCleanupWorkbench.exe"
; the practice collection of the tutorial, made on the first start (Merkliste 135)
Name: "{group}\{cm:Tutorial}"; Filename: "{app}\RomCleanupWorkbench.exe"; Parameters: "--tutorial"
Name: "{group}\{cm:UninstallProgram,Rom Cleanup Workbench}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Rom Cleanup Workbench"; Filename: "{app}\RomCleanupWorkbench.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\RomCleanupWorkbench.exe"; Description: "{cm:LaunchProgram,Rom Cleanup Workbench}"; Flags: nowait postinstall skipifsilent

; The settings in %APPDATA%\Rom Cleanup Workbench and every game repository stay when uninstalling.
