; Druckreif - Installer (Inno Setup 6)
;
; Fuer das eigene Benutzerkonto, ohne Administratorrechte:
;   Programm   %LOCALAPPDATA%\Programs\Druckreif
;   Werke      bleiben, wo sie sind (C:\Druckreif\daten oder Dokumente\Druckreif)
; Deinstallieren entfernt nur das Programm, nie Werke oder Einstellungen.
;
; Bauen (aus dem Repository-Wurzelordner):
;   iscc /DStand=<commit> /DVersion=<x.y.z.w> windows\druckreif.iss

#ifndef Stand
  #define Stand "lokal"
#endif
#ifndef Version
  #define Version "0.0.0.0"
#endif

[Setup]
AppId={{2479222B-F62D-483C-A1E3-8635B4BA146C}
AppName=Druckreif
AppVersion={#Version}
AppVerName=Druckreif ({#Stand})
AppPublisher=Druckreif
AppPublisherURL=https://github.com/FlorianBottermann-Noga/Druckreif
AppComments=Buchsatz für eigene Texte – Druck-PDF, E-Book, Lese-Webseite
LicenseFile=..\LICENSE
VersionInfoVersion={#Version}
VersionInfoProductName=Druckreif
VersionInfoDescription=Druckreif Installer
DefaultDirName={localappdata}\Programs\Druckreif
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
DisableWelcomePage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir=..\build\installer
OutputBaseFilename=Druckreif-Setup
SetupIconFile=..\statisch\druckreif.ico
UninstallDisplayIcon={app}\Druckreif.exe
UninstallDisplayName=Druckreif
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=force
CloseApplicationsFilter=*.exe,*.dll,*.pyd
RestartApplications=no
ShowLanguageDialog=no

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Messages]
de.WelcomeLabel2=Druckreif wird für dein Benutzerkonto eingerichtet, ohne Administratorrechte.%n%nHast du Druckreif schon, wird es erneuert; deine Werke bleiben unangetastet. Auf dem Desktop liegt danach „Druckreif“.

[InstallDelete]
; Alte Programmdateien vollstaendig ersetzen - keine Reste frueherer Staende.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Druckreif\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userdesktop}\Druckreif"; Filename: "{app}\Druckreif.exe"; WorkingDir: "{app}"; Comment: "Druckreif öffnen"
Name: "{userprograms}\Druckreif"; Filename: "{app}\Druckreif.exe"; WorkingDir: "{app}"; Comment: "Druckreif öffnen"

[Run]
Filename: "{app}\Druckreif.exe"; Description: "Druckreif jetzt öffnen"; Flags: nowait postinstall skipifsilent
; Stille Aktualisierung aus dem Programm heraus: danach von selbst wieder starten.
Filename: "{app}\Druckreif.exe"; Flags: nowait; Check: WizardSilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/IM Druckreif.exe /F"; Flags: runhidden; RunOnceId: "DruckreifBeenden"
