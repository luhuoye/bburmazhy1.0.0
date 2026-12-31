#define MyAppName "bburmazhy"
#define MyAppVersion "1.0.9"
[Setup]
AppId={{8F9DCD7A-2E27-4BA2-ACB3-7A1CC0B7D109}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=泸沽实验三班
DefaultDirName={code:DefaultFolder}
DisableDirPage=no
PrivilegesRequired=lowest
OutputDir=..\dist\installer
OutputBaseFilename=bburmazhy-1.0.9-setup
Compression=lzma2/fast
SolidCompression=no
; Large bundled model: keep each installer volume below Windows size limits.
DiskSpanning=yes
DiskSliceSize=1900000000
CloseApplications=yes
UninstallDisplayIcon={app}\bburmazhy.exe
[Files]
Source: "..\dist\bburmazhy\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{autoprograms}\bburmazhy"; Filename: "{app}\bburmazhy.exe"
[Run]
Filename: "{app}\bburmazhy.exe"; Description: "启动 bburmazhy"; Flags: nowait postinstall skipifsilent
[Code]
function DefaultFolder(Param: String): String;
begin
  if DirExists('D:\') then Result := 'D:\bburmazhy'
  else Result := 'C:\bburmazhy';
end;
