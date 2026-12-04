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
Name: "githubcheck"; Description: "Meine GitHub-Plugins alle 6 Stunden im Hintergrund prüfen"; GroupDescription: "Automatik:"; Flags: unchecked

[Files]
Source: "..\dist\SparkAuslesen.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Spark Auslesen"; Filename: "{app}\SparkAuslesen.exe"
Name: "{group}\Deinstallieren"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Spark Auslesen"; Filename: "{app}\SparkAuslesen.exe"; Tasks: desktopicon

[Run]
Filename: "schtasks.exe"; Parameters: "/Create /TN ""SparkAuslesen GitHub"" /TR ""\""{app}\SparkAuslesen.exe\"" --github-check"" /SC HOURLY /MO 6 /F"; Flags: runhidden; Tasks: githubcheck
Filename: "{app}\SparkAuslesen.exe"; Description: "Spark Auslesen starten"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "schtasks.exe"; Parameters: "/Delete /TN ""SparkAuslesen GitHub"" /F"; Flags: runhidden; RunOnceId: "DelGithubTask"
