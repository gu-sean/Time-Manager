; Time Manager 용 Inno Setup 스크립트
; - 빌드: ISCC.exe installer\TimeManager.iss  (dist\TimeManager\ 폴더 빌드 후)
; - 결과물: installer\Output\TimeManager-Setup-<version>.exe
;
; AppVersion 은 time_manager/__version__ 과 일치시킬 것

#define AppName "Time Manager"
#define AppVersion "1.3.6"
#define AppExe "TimeManager.exe"

[Setup]
AppId={{8F1C4E2A-1B7D-4C3E-9A6F-TIMEMANAGER}}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Time Manager
DefaultDirName={autopf}\TimeManager
DefaultGroupName=Time Manager
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=TimeManager-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
; 설치된 앱 목록의 이름: "Time Manager 버전 1.3.4" 대신 앱 이름 그대로 (버전은 따로 표시됨)
UninstallDisplayName={#AppName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
; 앱이 켜져 있으면 설치 프로그램이 알아서 닫음 (Windows Restart Manager)
; - 앱은 닫으라는 요청을 받으면 기록을 암호화한 뒤 끝남 (tray.py 의 _end_session, 폴더 빌드부터 확인)
; - 예전처럼 "실행 중" 안내로 멈추지 않음: 숨은 트레이 아이콘을 찾아 종료하지 않아도 됨
; - 앱이 응답하지 않을 때만 강제로 끝냄 (force). 기록은 평문 파일로 남아 다음 실행 때 그대로 사용
CloseApplications=force
; 앱은 Restart Manager 로 다시 시작하지 않음 (다시 시작한다는 문구도 빠짐)
; - 마법사: 완료 화면의 "실행" 으로 엶
; - 무인 설치(winget): 켜져 있던 앱만 트레이로 다시 켬 (아래 RelaunchAfterSilentInstall)
RestartApplications=no
; 사용자 데이터(%APPDATA%\TimeManager)는 제거할 때 의도적으로 남김
; 언어는 Windows 표시 언어로 고름 → 한국어·영어 Windows 에서는 언어 선택 창을 띄우지 않음
; - 앱의 업데이트 버튼으로 실행되면 이 창이 다른 창 뒤에 열려 사용자가 찾지 못했음
ShowLanguageDialog=auto

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
; "설치 준비" 화면: 기본 문구 대신 쉬운 말로
korean.ApplicationsFound=Time Manager가 켜져 있어요. 그대로 다음을 누르면 기록을 안전하게 저장한 뒤 앱을 닫고 설치를 계속해요.
korean.CloseApplications=앱을 자동으로 닫기(&A)
korean.DontCloseApplications=닫지 않기(&D)
korean.ErrorCloseApplications=앱을 자동으로 닫지 못했어요. 트레이 아이콘을 오른쪽 클릭해 "종료"를 누른 뒤 다음을 눌러 주세요.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
; 자동 실행은 앱의 설정(설정 → 일반 → Windows 시작 시 자동 실행) 한 곳에서만 관리 (time_manager/startup.py)
; - v1.3.3 까지는 여기서 시작프로그램 바로 가기도 만들었음 → 앱의 스위치를 꺼도 계속 자동 실행되고, 업데이트마다 다시 켜졌음

[InstallDelete]
; 이전 버전의 라이브러리가 섞이지 않게 매번 새로 넣음
Type: filesandordirs; Name: "{app}\_internal"
; v1.3.4 의 한국어 이름 바로 가기 (지금은 앱 이름과 같은 "Time Manager")
Type: files; Name: "{group}\시간 관리 매니저.lnk"
Type: files; Name: "{autodesktop}\시간 관리 매니저.lnk"
Type: files; Name: "{group}\{cm:UninstallProgram,시간 관리 매니저}.lnk"

[Files]
; 폴더 빌드 (TimeManager.exe + _internal\): v1.3.2 까지는 파일 하나짜리 exe
Source: "..\dist\TimeManager\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Registry]
; 앱이 알림 아이콘을 위해 등록한 정보 (time_manager/notifications.py) → 제거할 때 지움
Root: HKCU; Subkey: "Software\Classes\AppUserModelId\TimeManager.App"; Flags: uninsdeletekey dontcreatekey
; 앱이 켠 자동 실행 (time_manager/startup.py 의 Run 키 값 "TimeManager") → 제거할 때 지움 (만들지는 않음)
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "TimeManager"; Flags: uninsdeletevalue

[Icons]
; 앱 이름은 어디서나 "Time Manager" (창 제목·트레이·알림·설치된 앱 목록과 같게)
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
; 탐색기를 거쳐 실행: 새 앱은 설치 프로그램이 아니라 바탕 화면의 환경을 받음
; - v1.1.0 의 업데이트 버튼은 이전 exe 의 임시 폴더 정보를 설치 프로그램에 넘김 → 직접 실행하면 시작 실패
Filename: "{win}\explorer.exe"; Parameters: """{app}\{#AppExe}"""; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
; 무인 설치(winget upgrade)는 완료 화면이 없어, 닫은 앱이 다시 켜지지 않아 기록이 멈췄음
; - 설치를 시작할 때 켜져 있던 경우에만, 설치 프로그램을 실행한 사용자 권한으로 (관리자 권한 아님)
; - 트레이로만 켬: 자동 실행과 같은 상태. 탐색기로는 --tray 를 넘길 수 없어 직접 실행
; - 앱의 업데이트 버튼은 마법사로 설치하므로 해당 없음 (위의 "실행")
Filename: "{app}\{#AppExe}"; Parameters: "--tray"; WorkingDir: "{app}"; Flags: nowait runasoriginaluser; Check: RelaunchAfterSilentInstall

[Code]
// 설치 창을 처음 보일 때 맨 앞으로
// - 앱의 업데이트 버튼은 설치 프로그램을 실행하고 바로 종료 → 관리자 권한으로 다시 열린 설치 창이 다른 창 뒤에 열렸음
// - 잠깐 "항상 위"로 올렸다 내리면 창 순서는 맨 앞이 됨 (Windows 가 포커스 가져오기를 막아도 동작)
const
  HWND_TOPMOST = -1;
  HWND_NOTOPMOST = -2;
  SWP_NOSIZE = $0001;
  SWP_NOMOVE = $0002;

function SetWindowPos(hWnd: HWND; hWndInsertAfter: Integer; X, Y, cx, cy: Integer; uFlags: Cardinal): BOOL;
  external 'SetWindowPos@user32.dll stdcall';
function SetForegroundWindow(hWnd: HWND): BOOL;
  external 'SetForegroundWindow@user32.dll stdcall';

procedure BringWizardToFront(Sender: TObject);
begin
  SetWindowPos(WizardForm.Handle, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE or SWP_NOSIZE);
  SetWindowPos(WizardForm.Handle, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOMOVE or SWP_NOSIZE);
  SetForegroundWindow(WizardForm.Handle);
end;

procedure InitializeWizard;
begin
  WizardForm.OnShow := @BringWizardToFront;
end;

// 설치를 시작할 때 앱이 켜져 있었는지 (Restart Manager 가 닫기 전)
// - 'TimeManagerAppRunning' 은 time_manager/single_instance.py 의 INSTALLER_MUTEX 와 같아야 함
var
  AppWasRunning: Boolean;

function InitializeSetup(): Boolean;
begin
  AppWasRunning := CheckForMutexes('TimeManagerAppRunning');
  Result := True;
end;

function RelaunchAfterSilentInstall(): Boolean;
begin
  Result := WizardSilent and AppWasRunning;
end;

// v1.3.3 까지의 시작프로그램 바로 가기 → 앱이 관리하는 자동 실행(Run 키)으로 옮김
// - 사용자가 켜 둔 자동 실행은 그대로 유지, 앱 설정의 스위치와 실제 동작이 같아짐
// - 값의 형식은 time_manager/startup.py 의 _launch_command 와 같아야 함
var
  HadStartupShortcut: Boolean;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Shortcut: String;
begin
  Shortcut := ExpandConstant('{userstartup}\Time Manager.lnk');
  if CurStep = ssInstall then
  begin
    HadStartupShortcut := FileExists(Shortcut);
    if HadStartupShortcut then
      DeleteFile(Shortcut);
  end
  else if (CurStep = ssPostInstall) and HadStartupShortcut then
    RegWriteStringValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'TimeManager',
      '"' + ExpandConstant('{app}\{#AppExe}') + '" --tray');
end;

// 제거는 앱을 알아서 닫지 못함 → 켜져 있으면 쉬운 말로 안내
// - 'TimeManagerAppRunning' 은 time_manager/single_instance.py 의 INSTALLER_MUTEX 와 같아야 함
function InitializeUninstall(): Boolean;
begin
  Result := True;
  while CheckForMutexes('TimeManagerAppRunning') do
  begin
    if MsgBox('{#AppName}가 켜져 있어요.' + #13#10#13#10 +
              '작업 표시줄 오른쪽의 트레이 아이콘을 오른쪽 클릭해 "종료"를 누른 뒤 "확인"을 눌러 주세요.',
              mbInformation, MB_OKCANCEL) = IDCANCEL then
    begin
      Result := False;
      Exit;
    end;
  end;
end;
