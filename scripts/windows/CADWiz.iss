; SPDX-License-Identifier: LGPL-2.1-or-later
#ifndef AppVersion
  #define AppVersion "1.2.4"
#endif
#ifndef SourceRoot
  #define SourceRoot "..\.."
#endif
#ifndef OutputPath
  #define OutputPath "..\..\..\..\outputs\CADWiz-1.2.4"
#endif
[Setup]
AppId=CADWiz
AppName=CADWiz
AppVersion={#AppVersion}
AppPublisher=WizLabs
AppPublisherURL=https://cadwiz.app
DefaultDirName={localappdata}\CADWiz
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
WizardSizePercent=110
DisableWelcomePage=no
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
Uninstallable=no
CreateAppDir=no
CloseApplications=no
RestartApplications=no
OutputDir={#OutputPath}
OutputBaseFilename=CADWiz-Setup-{#AppVersion}
WizardImageFile={#SourceRoot}\scripts\windows\art\open.bmp
WizardSmallImageFile={#SourceRoot}\scripts\windows\art\small.png
SetupIconFile={#SourceRoot}\freecad\CADWiz\Resources\icons\cadwiz.ico
Compression=lzma2
SolidCompression=yes
SetupLogging=yes
SetupMutex=Local\CADWizSetup
VersionInfoVersion={#AppVersion}.0

[Messages]
WelcomeLabel1=CADWiz
WelcomeLabel2=Tell me what you want to make, and we'll build it together in FreeCAD.%n%nSetup finds FreeCAD for you and keeps a copy of any earlier CADWiz.%n%nSave your work and close FreeCAD, then press Install.
FinishedHeadingLabel=CADWiz is ready
FinishedLabel=Press Finish. FreeCAD opens with CADWiz beside your model.%n%nCADWiz finds the AI app on your computer. Press its button once and you are connected. After that, the CADWiz icon opens FreeCAD and your AI side by side.
FinishedLabelNoIcons=Press Finish. FreeCAD opens with CADWiz beside your model.%n%nCADWiz finds the AI app on your computer. Press its button once and you are connected. After that, the CADWiz icon opens FreeCAD and your AI side by side.
ButtonInstall=Install CADWiz
ClickNext=Your models are never touched.
ClickFinish=Happy making!

[Files]
Source: "{#SourceRoot}\scripts\windows_installer.py"; DestDir: "{tmp}\payload\scripts"; Flags: dontcopy
Source: "{#SourceRoot}\scripts\windows_wizard.py"; DestDir: "{tmp}\payload\scripts"; Flags: dontcopy
Source: "{#SourceRoot}\scripts\windows_shortcuts.ps1"; DestDir: "{tmp}\payload\scripts"; Flags: dontcopy
Source: "{#SourceRoot}\scripts\uninstall_windows.ps1"; DestDir: "{tmp}\payload\scripts"; Flags: dontcopy
Source: "{#SourceRoot}\package.xml"; DestDir: "{tmp}\payload"; Flags: dontcopy
Source: "{#SourceRoot}\LICENSE"; DestDir: "{tmp}\payload"; Flags: dontcopy
Source: "{#SourceRoot}\README.md"; DestDir: "{tmp}\payload"; Flags: dontcopy
Source: "{#SourceRoot}\THIRD-PARTY-NOTICES.md"; DestDir: "{tmp}\payload"; Flags: dontcopy
Source: "{#SourceRoot}\freecad\*"; DestDir: "{tmp}\payload\freecad"; Excludes: "__pycache__,*.pyc,*.pyo"; Flags: dontcopy recursesubdirs createallsubdirs
Source: "art\*.bmp"; Flags: dontcopy

[Run]
Filename: "{code:GetFreeCADExe}"; Parameters: """{code:GetManager}"" --open"; WorkingDir: "{code:GetFreeCADDirectory}"; Description: "Open FreeCAD with CADWiz"; Flags: postinstall nowait skipifsilent runascurrentuser; Check: CanOpenFreeCAD

[Code]
var
  FreeCADPage: TInputFileWizardPage;
  DesktopChoice: TNewCheckBox;
  DataFolder, ResultFile, PythonExe, VerifiedFreeCAD: String;
  PayloadReady, Installed, AskWhere: Boolean;
  WizEyes: array of TBitmapImage;
  WizTimer: UINT_PTR;
  WizCallback: NativeInt;
  WizStep: Integer;

{ The Wiz wakes up, then blinks. Only his eyes change: three small pictures lie over them,
  shown and hidden by a timer. (Changing the whole picture made it flash white, FM-21.) }
function SetTimer(hWnd: HWND; nIDEvent: UINT_PTR; uElapse: UINT; lpTimerFunc: NativeInt): UINT_PTR;
external 'SetTimer@user32.dll stdcall';
function KillTimer(hWnd: HWND; nIDEvent: UINT_PTR): BOOL;
external 'KillTimer@user32.dll stdcall';

procedure WizStops;
begin
  if WizTimer <> 0 then KillTimer(0, WizTimer);
  WizTimer := 0;
end;

{ -1: eyes open, as in the picture itself. 0: nearly shut. 1: half shut. 2: shut. }
procedure WizLooks(Eyes: Integer);
var I: Integer;
begin
  for I := 0 to GetArrayLength(WizEyes) - 1 do
    WizEyes[I].Visible := (I mod 3) = Eyes;
end;

procedure WizMoves(Arg1: HWND; Arg2: UINT; Arg3: UINT_PTR; Arg4: DWORD);
var Pause: UINT;
begin
  WizStops;
  if WizardForm = nil then Exit;
  case WizStep of
    0: begin WizLooks(2); Pause := 700; end;
    1: begin WizLooks(0); Pause := 200; end;
    2: begin WizLooks(1); Pause := 120; end;
    3: begin WizLooks(-1); Pause := 2600; end;
    4, 6, 8, 10: begin WizLooks(1); Pause := 60; end;
    5, 9: begin WizLooks(2); Pause := 130; end;
    7: begin WizLooks(-1); Pause := 220; end;
  else begin WizLooks(-1); Pause := 3200; end;
  end;
  WizStep := WizStep + 1;
  if WizStep > 11 then WizStep := 4;
  WizTimer := SetTimer(0, 0, Pause, WizCallback);
end;

procedure WizStarts;
var Names: TArrayOfString; I: Integer; Whole: TBitmapImage;
begin
  { A picture that will not load must never stop an installation. }
  try
    Names := ['drowsy', 'half', 'shut'];
    SetArrayLength(WizEyes, 6);
    for I := 0 to 5 do begin
      if I < 3 then begin
        ExtractTemporaryFile(Names[I] + '.bmp');
        Whole := WizardForm.WizardBitmapImage;
      end else
        Whole := WizardForm.WizardBitmapImage2;
      WizEyes[I] := TBitmapImage.Create(WizardForm);
      WizEyes[I].Visible := False;
      WizEyes[I].Parent := Whole.Parent;
      WizEyes[I].Stretch := True;
      WizEyes[I].Bitmap.LoadFromFile(ExpandConstant('{tmp}\') + Names[I mod 3] + '.bmp');
      { where the eyes are in the whole picture of 410 by 785 }
      WizEyes[I].Left := Whole.Left + (Whole.Width * 105) div 410;
      WizEyes[I].Top := Whole.Top + (Whole.Height * 390) div 785;
      WizEyes[I].Width := (Whole.Width * 300) div 410 - (Whole.Width * 105) div 410;
      WizEyes[I].Height := (Whole.Height * 490) div 785 - (Whole.Height * 390) div 785;
      WizEyes[I].BringToFront;
    end;
    WizStep := 0;
    WizCallback := CreateCallback(@WizMoves);
    WizTimer := SetTimer(0, 0, 50, WizCallback);
  except
    Log('The Wiz stands still: ' + GetExceptionMessage);
  end;
end;

procedure DeinitializeSetup;
begin
  WizStops;
end;

function Quoted(const Value: String): String;
begin
  Result := '"' + Value + '"';
end;

function DataDir: String;
begin
  Result := ExpandConstant('{param:DATADIR|}');
  if Result = '' then Result := ExpandConstant('{localappdata}\CADWiz');
end;

procedure EnsurePayload;
begin
  if not PayloadReady then begin
    ExtractTemporaryFiles('{tmp}\payload\*');
    PayloadReady := True;
  end;
end;

function Candidate(const Root: String): String;
var FindRec: TFindRec;
begin
  Result := '';
  if FindFirst(Root + '\FreeCAD*', FindRec) then begin
    try
      repeat
        if FileExists(Root + '\' + FindRec.Name + '\bin\FreeCAD.exe') then
          Result := Root + '\' + FindRec.Name + '\bin\FreeCAD.exe';
      until not FindNext(FindRec);
    finally FindClose(FindRec); end;
  end;
end;

function BrandWord(const Text: String; Left, Top, Size, Color: Integer; Bold: Boolean): TNewStaticText;
begin
  Result := TNewStaticText.Create(WizardForm);
  Result.Parent := WizardForm.WelcomePage;
  Result.AutoSize := True;
  Result.Font.Name := 'Segoe UI';
  Result.Font.Size := Size;
  Result.Font.Color := Color;
  if Bold then Result.Font.Style := [fsBold];
  Result.Caption := Text;
  Result.Left := Left;
  Result.Top := Top;
end;

{ CAD in ink and Wiz in blue, as on cadwiz.app, to the right of the Wiz. Colours are BGR. }
procedure WriteTheName;
var First, Second, Line: TNewStaticText;
begin
  First := BrandWord('CAD', WizardForm.WelcomeLabel1.Left, WizardForm.WelcomeLabel1.Top, 28, $181311, True);
  Second := BrandWord('Wiz', First.Left + First.Width, First.Top, 28, $F27F2F, True);
  Line := BrandWord('Your smart CAD buddy', First.Left, First.Top + First.Height, 12, $6A5044, False);
  WizardForm.WelcomeLabel1.Visible := False;
  WizardForm.WelcomeLabel2.Height := DesktopChoice.Top - ScaleY(8) - (Line.Top + Line.Height + ScaleY(18));
  WizardForm.WelcomeLabel2.Top := Line.Top + Line.Height + ScaleY(18);
end;

procedure InitializeWizard;
var Found: String;
begin
  PayloadReady := False; Installed := False; AskWhere := False;
  DataFolder := DataDir;
  ResultFile := ExpandConstant('{tmp}\setup-result.ini');
  FreeCADPage := CreateInputFilePage(wpWelcome, 'Where is FreeCAD?',
    'CADWiz works inside FreeCAD',
    'Setup could not find FreeCAD by itself. If you have it, choose FreeCAD.exe here. If not, get it free from freecad.org, install it, and open this Setup again.');
  FreeCADPage.Add('FreeCAD application:', 'FreeCAD|FreeCAD.exe', '.exe');
  DesktopChoice := TNewCheckBox.Create(WizardForm);
  DesktopChoice.Parent := WizardForm.WelcomePage;
  DesktopChoice.Caption := 'Add a CADWiz icon to my desktop';
  DesktopChoice.Left := WizardForm.WelcomeLabel1.Left;
  DesktopChoice.Width := WizardForm.WelcomeLabel1.Width;
  DesktopChoice.Height := ScaleY(24);
  DesktopChoice.Top := WizardForm.WelcomePage.ClientHeight - DesktopChoice.Height - ScaleY(14);
  DesktopChoice.Anchors := [akLeft, akBottom];
  DesktopChoice.Checked := ExpandConstant('{param:NODESKTOP|0}') <> '1';
  Found := ExpandConstant('{param:FREECADBIN|}');
  if Found <> '' then Found := AddBackslash(Found) + 'FreeCAD.exe';
  { autopf follows this per-user install mode to LocalAppData\Programs.
    FreeCAD's machine-wide installer uses commonpf64 even without elevation. }
  if Found = '' then Found := Candidate(ExpandConstant('{commonpf64}'));
  if Found = '' then Found := Candidate(ExpandConstant('{localappdata}\Programs'));
  FreeCADPage.Values[0] := Found;
  WriteTheName;
  if not WizardSilent then WizStarts;
end;

{ FreeCAD found and checked: one page, one Install button. }
function FoundFreeCAD: Boolean;
begin
  Result := (FreeCADPage.Values[0] <> '') and not AskWhere;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (PageID = FreeCADPage.ID) and FoundFreeCAD and not WizardSilent;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID = FreeCADPage.ID) or ((CurPageID = wpWelcome) and FoundFreeCAD) then WizardForm.NextButton.Caption := '&Install CADWiz'
  else if CurPageID = wpWelcome then WizardForm.NextButton.Caption := SetupMessage(msgButtonNext)
  else if CurPageID = wpFinished then WizardForm.NextButton.Caption := SetupMessage(msgButtonFinish);
end;

function RunHelper(const Action, Extra: String): Boolean;
var Code: Integer; Args: String;
begin
  DeleteFile(ResultFile);
  Args := Quoted(ExpandConstant('{tmp}\payload\scripts\windows_wizard.py')) + ' ' + Action +
    ' --data-dir ' + Quoted(DataFolder) + ' --ini ' + Quoted(ResultFile) + ' ' + Extra;
  Result := Exec(PythonExe, Args, ExpandConstant('{tmp}\payload\scripts'), SW_HIDE, ewWaitUntilTerminated, Code);
  Result := Result and (Code = 0) and (GetIniString('result', 'ok', '0', ResultFile) = '1');
end;

function VerifyFreeCAD: Boolean;
begin
  Result := False;
  VerifiedFreeCAD := FreeCADPage.Values[0];
  PythonExe := ExtractFilePath(VerifiedFreeCAD) + 'python.exe';
  if not FileExists(VerifiedFreeCAD) or not FileExists(PythonExe) then begin
    SuppressibleMsgBox('FreeCAD was not found. Install FreeCAD 1.1 or newer from freecad.org, or use Browse to select FreeCAD.exe.', mbError, MB_OK, IDOK);
    Exit;
  end;
  EnsurePayload;
  WizardForm.StatusLabel.Caption := 'Verifying FreeCAD...';
  Result := RunHelper('probe', '');
  if not Result then
    SuppressibleMsgBox(GetIniString('result', 'message', 'FreeCAD could not be verified. Repair FreeCAD or get help.', ResultFile), mbError, MB_OK, IDOK);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = FreeCADPage.ID then Result := VerifyFreeCAD
  else if (CurPageID = wpWelcome) and FoundFreeCAD and not WizardSilent then
    { When the FreeCAD it found will not do, the next page asks for another one. }
    if not VerifyFreeCAD then AskWhere := True;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var Extra, MenuFolder, DesktopFolder: String;
begin
  Result := '';
  if Installed then Exit;
  EnsurePayload;
  MenuFolder := ExpandConstant('{param:STARTMENUDIR|}');
  if MenuFolder = '' then MenuFolder := ExpandConstant('{userprograms}\CADWiz');
  DesktopFolder := ExpandConstant('{param:DESKTOPDIR|}');
  if DesktopFolder = '' then DesktopFolder := ExpandConstant('{userdesktop}');
  Extra := '--source ' + Quoted(ExpandConstant('{tmp}\payload')) + ' --start-menu ' + Quoted(MenuFolder);
  if DesktopChoice.Checked then Extra := Extra + ' --desktop ' + Quoted(DesktopFolder);
  WizardForm.StatusLabel.Caption := 'Verifying the connector and installing CADWiz...';
  if RunHelper('install', Extra) then Installed := True
  else Result := GetIniString('result', 'message', 'Setup stopped. Keep the setup log for support; your recovery copies are preserved.', ResultFile);
end;

function GetFreeCADExe(Param: String): String;
begin Result := ExtractFilePath(VerifiedFreeCAD) + 'pythonw.exe'; end;

function GetManager(Param: String): String;
begin Result := AddBackslash(DataFolder) + 'windows_wizard.py'; end;

function GetFreeCADDirectory(Param: String): String;
begin Result := ExtractFileDir(VerifiedFreeCAD); end;

function CanOpenFreeCAD: Boolean;
begin
  { Never launch another window if FreeCAD opened during the wizard. }
  Result := Installed and RunHelper('probe', '--require-closed');
end;
