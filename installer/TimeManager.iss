; Time Manager 용 Inno Setup 스크립트
; - 빌드: ISCC.exe installer\TimeManager.iss  (dist\TimeManager\ 폴더 빌드 후)
; - 결과물: installer\Output\TimeManager-Setup-<version>.exe
;
; AppVersion 은 time_manager/__version__ 과 일치시킬 것

#define AppName "Time Manager"
#define AppVersion "1.3.3"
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
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
; 창을 닫아도 트레이에서 실행 중일 수 있음 → 설치·제거 전에 종료하라고 안내
; - time_manager/single_instance.py 의 INSTALLER_MUTEX 와 같아야 함
AppMutex=TimeManagerAppRunning
; 사용자 데이터(%APPDATA%\TimeManager)는 제거할 때 의도적으로 남김
; 언어는 Windows 표시 언어로 고름 → 한국어·영어 Windows 에서는 언어 선택 창을 띄우지 않음
; - 앱의 업데이트 버튼으로 실행되면 이 창이 다른 창 뒤에 열려 사용자가 찾지 못했음
ShowLanguageDialog=auto

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "startup"; Description: "Windows 시작 시 자동 실행 / Run at Windows startup"; GroupDescription: "시작 옵션 / Startup:"; Flags: unchecked

[InstallDelete]
; 이전 버전의 라이브러리가 섞이지 않게 매번 새로 넣음
Type: filesandordirs; Name: "{app}\_internal"

[Files]
; 폴더 빌드 (TimeManager.exe + _internal\): v1.3.2 까지는 파일 하나짜리 exe
Source: "..\dist\TimeManager\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Registry]
; 앱이 알림 아이콘을 위해 등록한 정보 (time_manager/notifications.py) → 제거할 때 지움
Root: HKCU; Subkey: "Software\Classes\AppUserModelId\TimeManager.App"; Flags: uninsdeletekey dontcreatekey

[Icons]
Name: "{group}\Time Manager"; Filename: "{app}\{#AppExe}"
Name: "{group}\{cm:UninstallProgram,Time Manager}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Time Manager"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon
; 자동 실행은 창 없이 트레이에서 시작
Name: "{userstartup}\Time Manager"; Filename: "{app}\{#AppExe}"; Parameters: "--tray"; Tasks: startup

[Run]
; 탐색기를 거쳐 실행: 새 앱은 설치 프로그램이 아니라 바탕 화면의 환경을 받음
; - v1.1.0 의 업데이트 버튼은 이전 exe 의 임시 폴더 정보를 설치 프로그램에 넘김 → 직접 실행하면 시작 실패
Filename: "{win}\explorer.exe"; Parameters: """{app}\{#AppExe}"""; Description: "{cm:LaunchProgram,Time Manager}"; Flags: nowait postinstall skipifsilent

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
