@echo off
REM Baut SparkAuslesen.exe und (falls Inno Setup installiert ist) den Installer.
REM Voraussetzung: Python 3.10+ (python.org, "Add to PATH" aktiv)
python -m pip install --upgrade pyinstaller pywebview || exit /b 1
python -m PyInstaller --noconsole --onefile --name SparkAuslesen --icon assets\icon.ico --collect-all webview --add-data "paper_config_kb.json;." --add-data "wissen.json;." --hidden-import spark_config --hidden-import spark_detail --hidden-import spark_github --hidden-import spark_log --hidden-import spark_rcon --hidden-import spark_remote --hidden-import spark_crafty --hidden-import spark_update --hidden-import spark_ui --hidden-import spark_text --hidden-import spark_extras --hidden-import spark_wissen --hidden-import spark_bericht --hidden-import version spark_gui.py || exit /b 1
set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist %ISCC% (
  %ISCC% installer\spark_auslesen.iss
  echo Installer: Output\SparkAuslesen-Setup.exe
) else (
  echo Inno Setup 6 nicht gefunden - nur dist\SparkAuslesen.exe gebaut.
)
