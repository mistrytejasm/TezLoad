// Functions for tezload.iss.

const
  WM_QUERYENDSESSION = $11;
  WM_ENDSESSION = $16;
  ENDSESSION_CLOSEAPP = 1;
  SMTO_NORMAL = 0;
  CLOSE_SECONDS = 30;

function EnumWindows(Callback: LongWord; Param: LongInt): BOOL;
external 'EnumWindows@user32.dll stdcall';

function GetWindowThreadProcessId(Wnd: HWND; var ProcessId: DWORD): DWORD;
external 'GetWindowThreadProcessId@user32.dll stdcall';

function SendMessageTimeout(Wnd: HWND; Msg: LongWord; WParam: LongInt; LParam: LongInt; Flags, Timeout: LongWord;
  var Answer: DWORD): LongInt;
external 'SendMessageTimeoutW@user32.dll stdcall';

var
  ClosingProcess: DWORD;
  CouldNotLook: Boolean;

// The running copies of one exact program file. Other installed copies are left alone.
function FindProcesses(Path: String): array of Variant;
var
  Service, Items, Item: Variant;
  I, Count: Integer;
begin
  SetArrayLength(Result, 0);
  CouldNotLook := False;
  try
    Service := CreateOleObject('WbemScripting.SWbemLocator');
    Service := Service.ConnectServer('.', 'root\cimv2');
    Items := Service.ExecQuery('SELECT * FROM Win32_Process WHERE Name = "' + ExtractFileName(Path) + '"');
    Count := Items.Count;
    for I := 0 to Count - 1 do begin
      Item := Items.ItemIndex(I);
      if not VarIsNull(Item.ExecutablePath) then
        if CompareText(Item.ExecutablePath, Path) = 0 then begin
          SetArrayLength(Result, GetArrayLength(Result) + 1);
          Result[GetArrayLength(Result) - 1] := Item;
        end;
    end;
  except
    CouldNotLook := True;
    Log('Could not list the running programs: ' + GetExceptionMessage);
  end;
end;

function AskWindow(Wnd: HWND; Param: LongInt): BOOL;
var
  Owner, Answer: DWORD;
begin
  Owner := 0;
  GetWindowThreadProcessId(Wnd, Owner);
  if Owner = ClosingProcess then begin
    Answer := 0;
    // Saving can take a while. No answer in time is not a "no", so the second message follows anyway.
    if (SendMessageTimeout(Wnd, WM_QUERYENDSESSION, 0, ENDSESSION_CLOSEAPP, SMTO_NORMAL, 20000, Answer) = 0)
        or (Answer <> 0) then
      SendMessageTimeout(Wnd, WM_ENDSESSION, 1, ENDSESSION_CLOSEAPP, SMTO_NORMAL, 20000, Answer);
  end;
  Result := True;
end;

// Sends the messages that Windows itself sends when the user signs out, so the app saves its work and
// ends. It is never killed. False: it is still running.
function AskToClose(Path: String): Boolean;
var
  Found: array of Variant;
  I: Integer;
begin
  Found := FindProcesses(Path);
  for I := 0 to GetArrayLength(Found) - 1 do begin
    ClosingProcess := Found[I].ProcessId;
    EnumWindows(CreateCallback(@AskWindow), 0);
  end;
  for I := 1 to CLOSE_SECONDS * 2 do begin
    Result := (GetArrayLength(FindProcesses(Path)) = 0) and not CouldNotLook;
    if Result then
      Exit;
    // Not knowing is not the same as "not running". The user is asked to close it.
    if CouldNotLook and (I >= 4) then
      Exit;
    Sleep(500);
  end;
end;

function CloseApp(Folder: String; Silent: Boolean): Boolean;
begin
  Result := not FileExists(Folder + '\TezLoad.exe');  // nothing is installed yet
  if not Result then
    Result := AskToClose(Folder + '\TezLoad.exe');
  while not Result do begin
    if Silent then
      Exit;
    if CouldNotLook then
      if MsgBox('Windows does not say which programs are running. Please close TezLoad yourself (also in the tray, next to the clock).'
          + #13#10#13#10 + 'Is TezLoad closed now?', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then begin
        Result := True;
        Exit;
      end;
    if MsgBox('TezLoad is still running. Please close it (also in the tray, next to the clock), then try again.',
        mbError, MB_RETRYCANCEL) <> IDRETRY then
      Exit;
    Result := AskToClose(Folder + '\TezLoad.exe');
  end;
end;

// The host only passes messages on and keeps nothing, so it can be stopped at any time.
procedure StopHosts(Folder: String);
var
  Found: array of Variant;
  I: Integer;
begin
  Found := FindProcesses(Folder + '\tezload-host.exe');
  for I := 0 to GetArrayLength(Found) - 1 do
    try
      Found[I].Terminate();
    except
      Log('A host had already ended.');
    end;
  if GetArrayLength(Found) > 0 then
    Sleep(500);
end;

procedure WriteManifest(Template, Target, Host: String);
var
  Text: AnsiString;
  Lines: array of String;
  Content: String;
begin
  if not LoadStringFromFile(Template, Text) then
    RaiseException('The browser connection file is missing from this setup.');
  StringChangeEx(Host, '\', '\\', True);
  Content := String(Text);
  StringChangeEx(Content, '@HOST@', Host, True);
  SetArrayLength(Lines, 1);
  Lines[0] := Content;
  ForceDirectories(ExtractFileDir(Target));
  if not SaveStringsToUTF8FileWithoutBOM(Target, Lines, False) then
    RaiseException('Could not write ' + Target);
end;

// Saved logins are in Windows Credential Manager. Their names start with the prefix, or with
// "user name@" and then the prefix.
procedure DeleteLogins(Prefix: String);
var
  Output: TExecOutput;
  Code, I, Start: Integer;
  Name: String;
begin
  if not ExecAndCaptureOutput(ExpandConstant('{sys}\cmdkey.exe'), '/list', '', SW_HIDE, ewWaitUntilTerminated,
      Code, Output) then
    Exit;
  for I := 0 to GetArrayLength(Output.StdOut) - 1 do begin
    Name := Output.StdOut[I];
    Start := Pos('target=', Name);
    if Start > 0 then begin
      Name := Trim(Copy(Name, Start + 7, Length(Name)));
      if ((Pos(Prefix, Name) = 1) or (Pos('@' + Prefix, Name) > 0)) and (Pos('"', Name) = 0) then
        Exec(ExpandConstant('{sys}\cmdkey.exe'), '/delete:"' + Name + '"', '', SW_HIDE, ewWaitUntilTerminated, Code);
    end;
  end;
end;
