; Inno Setup Skript - baut SparkAuslesen-Setup.exe aus dist\SparkAuslesen.exe
[Setup]
AppName=Spark Auslesen
AppVersion=1.0.0
AppPublisher=Spark Auslesen
DefaultDirName={autopf}\Spark Auslesen
DefaultGroupName=Spark Auslesen
OutputDir=..\Output
OutputBaseFilename=SparkAuslesen-Setup
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
UninstallDisplayIcon={app}\SparkAuslesen.exe
WizardStyle=modern
SetupIconFile=..\assets\icon.ico

[Languages]
Name: "german"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktopicon"; Description: "Desktop-Verknüpfung erstellen"; GroupDescription: "Zusätzliche Symbole:"

[Files]
Source: "..\dist\SparkAuslesen.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Spark Auslesen"; Filename: "{app}\SparkAuslesen.exe"
Name: "{group}\Deinstallieren"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Spark Auslesen"; Filename: "{app}\SparkAuslesen.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SparkAuslesen.exe"; Description: "Spark Auslesen starten"; Flags: nowait postinstall skipifsilent
