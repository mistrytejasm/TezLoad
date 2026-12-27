; Installer for one user, without admin rights. build.py compiles it and passes the names and versions.
#ifndef AppVersion
  #error Please run packaging\build.py
#endif

; This ID connects an upgrade with the installed copy. Never change it.
#define Id "{7C0B6E52-3B0B-4C39-9E5A-6D1F8A54B7E1}"

; A test installer has its own ID, folders, registry branch and password names.
#ifdef TestRoot
  #define AppId "TezLoadTest"
  #define AppName "TezLoad Test"
  #define SetupName "TezLoad-Test-Setup"
  #define AppDir TestRoot + "\app"
  #define DataDir TestRoot + "\data"
  #define MenuDir TestRoot + "\menu"
  #define DesktopDir TestRoot + "\desktop"
  #define RegRoot "Software\TezLoadTest\Software"
  #define LoginPrefix "TezLoadTest:"
#else
  #define AppId "{" + Id
  #define AppName "TezLoad"
  #define SetupName "TezLoad-Setup"
  #define AppDir "{localappdata}\Programs\TezLoad"
  #define DataDir "{localappdata}\TezLoad"
  #define MenuDir "{autoprograms}"
  #define DesktopDir "{autodesktop}"
  #define RegRoot "Software"
  #define LoginPrefix "TezLoad:"
#endif

[Setup]
AppId={#AppId}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
VersionInfoVersion={#AppVersion}
AppPublisher={#Author}
AppPublisherURL={#HomePage}
AppSupportURL={#HomePage}/issues
AppCopyright={#Copyright}
LicenseFile=..\LICENSE
PrivilegesRequired=lowest
DefaultDirName={#AppDir}
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir={#OutDir}
OutputBaseFilename={#SetupName}
SetupIconFile=..\tezload\ui\icons\tezload.ico
UninstallDisplayIcon={app}\TezLoad.exe
UninstallDisplayName={#AppName}
WizardStyle=modern dynamic
Compression=lzma2/max
SolidCompression=yes
SetupMutex={#SetupName}
; helpers.iss closes the app itself: Windows would not wait until the app has saved everything.
CloseApplications=no

[Messages]
; Shown at the bottom of every page of the installer.
BeveledLabel={#AppName} by {#Author}

[Tasks]
Name: desktopicon; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[InstallDelete]
; Files of an older version must not stay next to the new ones.
Type: filesandordirs; Name: "{app}\_internal"; Check: IsUpgrade
Type: filesandordirs; Name: "{app}\extension"; Check: IsUpgrade
; A new ffmpeg can have DLL files with other names. Only the supplied copy is directly in this folder.
Type: files; Name: "{#DataDir}\tools\av*.dll"
Type: files; Name: "{#DataDir}\tools\sw*.dll"

[Files]
Source: "{#BuildDir}\{#HostName}.json"; Flags: dontcopy
Source: "{#BuildDir}\app\TezLoad\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs
Source: "{#BuildDir}\extension\*"; DestDir: "{app}\extension"; Flags: ignoreversion recursesubdirs
Source: "{#BuildDir}\THIRD_PARTY_NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
; Only the supplied copies. A tool that the user has updated is in a folder of its own, and active.json
; names it (see tezload/media/tools.py), so an upgrade never replaces it.
Source: "{#BuildDir}\tools\*"; DestDir: "{#DataDir}\tools"; Flags: ignoreversion

[Icons]
Name: "{#MenuDir}\{#AppName}"; Filename: "{app}\TezLoad.exe"
Name: "{#DesktopDir}\{#AppName}"; Filename: "{app}\TezLoad.exe"; Tasks: desktopicon

[Registry]
; The app itself writes the startup entry, when the user wants it. Uninstalling removes it.
Root: HKCU; Subkey: "{#RegRoot}\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "TezLoad"; Flags: dontcreatekey uninsdeletevalue
#ifdef TestRoot
Root: HKCU; Subkey: "Software\TezLoadTest"; Flags: uninsdeletekeyifempty
Root: HKCU; Subkey: "{#RegRoot}"; Flags: uninsdeletekeyifempty
#endif
; The same browsers as in tezload/ipc/registration.py. Parent keys go away only if they are empty.
#define Browser
#define Parent
#sub EmitBrowser
Root: HKCU; Subkey: "{#RegRoot}\{#Parent}"; Flags: uninsdeletekeyifempty
Root: HKCU; Subkey: "{#RegRoot}\{#Browser}"; Flags: uninsdeletekeyifempty
Root: HKCU; Subkey: "{#RegRoot}\{#Browser}\NativeMessagingHosts"; Flags: uninsdeletekeyifempty
Root: HKCU; Subkey: "{#RegRoot}\{#Browser}\NativeMessagingHosts\{#HostName}"; ValueType: string; ValueData: "{code:ManifestPath}"; Flags: uninsdeletekey
#endsub
#define AddBrowser(str Key) Browser = Key, Parent = (Pos("\", Key) ? Copy(Key, 1, Pos("\", Key) - 1) : Key), EmitBrowser
#expr AddBrowser("Google\Chrome")
#expr AddBrowser("BraveSoftware\Brave-Browser")
#expr AddBrowser("Microsoft\Edge")
#expr AddBrowser("Chromium")

[Run]
#ifndef TestRoot
Filename: "{app}\TezLoad.exe"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
#endif

[UninstallDelete]
; Tools that the app has updated. Settings are a question to the user, and downloads are never touched.
Type: filesandordirs; Name: "{#DataDir}\tools"
; After a crash this can hold a cookie file.
Type: filesandordirs; Name: "{#DataDir}\media-temp"

[Code]
#include "helpers.iss"

function IsUpgrade: Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\TezLoad.exe'));
end;

function ManifestPath(Param: String): String;
begin
  Result := ExpandConstant('{#DataDir}\{#HostName}.json');
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  if not CloseApp(ExpandConstant('{app}'), WizardSilent) then
    Result := 'TezLoad is still running. Please close it and start this setup again.';
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then begin
    // Without its manifest, no browser can start the host again while its files are replaced.
    RenameFile(ManifestPath(''), ManifestPath('') + '.off');
    StopHosts(ExpandConstant('{app}'));
  end;
  if CurStep = ssPostInstall then begin
    ExtractTemporaryFile('{#HostName}.json');
    WriteManifest(ExpandConstant('{tmp}\{#HostName}.json'), ManifestPath(''),
      ExpandConstant('{app}\tezload-host.exe'));
  end;
end;

procedure DeinitializeSetup;
begin
  // Left over only when the installation stopped half-way: then the old manifest comes back.
  // ({app} is unknown here if the user left early, but the data folder never depends on it.)
  if FileExists(ManifestPath('')) then
    DeleteFile(ManifestPath('') + '.off')
  else
    RenameFile(ManifestPath('') + '.off', ManifestPath(''));
end;

function InitializeUninstall: Boolean;
begin
  Result := CloseApp(ExpandConstant('{app}'), UninstallSilent);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Data: String;
begin
  Data := ExpandConstant('{#DataDir}');
  if CurUninstallStep = usUninstall then begin
    DeleteFile(ManifestPath(''));
    StopHosts(ExpandConstant('{app}'));
  end;
  if CurUninstallStep = usPostUninstall then begin
    // A silent uninstall gives the default answer: keep.
    if (not UninstallSilent) and (SuppressibleMsgBox('Do you also want to delete your TezLoad settings, download list and saved logins?'
        + #13#10#13#10 + 'Your downloaded files are kept in both cases.',
        mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES) then begin
      DeleteFile(Data + '\tezload.db');
      DeleteFile(Data + '\tezload.db-wal');
      DeleteFile(Data + '\tezload.db-shm');
      DeleteFile(Data + '\engine.lock');
      DelTree(ExpandConstant('{#DataDir}\logs'), True, True, True);
      DeleteLogins('{#LoginPrefix}');
    end;
    RemoveDir(Data);  // only works when it is empty
  end;
end;
