; Compilar com Inno Setup 6 em Windows. Os caminhos vêm do construtor.
#ifndef PayloadDir
  #error Defina PayloadDir com o pacote gerado por build.py
#endif
#ifndef OutputFolder
  #define OutputFolder "."
#endif
#ifndef BundleMode
  #define BundleMode "online"
#endif
[Setup]
AppId={{6077459C-71B4-47AA-A834-365073994CA3}
AppName=Assistente Acadêmico Local
AppVersion=0.1.0
AppPublisher=Projeto TCC — Assistente Acadêmico Local
DefaultDirName={localappdata}\Programs\AssistenteAcademico
DefaultGroupName=Assistente Acadêmico Local
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19045
OutputDir={#OutputFolder}
OutputBaseFilename=AssistenteAcademico-Windows-{#BundleMode}
Compression=lzma2/fast
SolidCompression=no
DiskSpanning=yes
DiskSliceSize=1566000000
WizardStyle=modern
UninstallDisplayName=Assistente Acadêmico Local
CloseApplications=no
RestartApplications=no
SetupLogging=yes

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Files]
Source: "install_guard.py"; Flags: dontcopy
Source: "{#PayloadDir}\prerequisites\VC_redist.x64.exe"; Flags: dontcopy
Source: "{#PayloadDir}\*"; DestDir: "{app}"; Excludes: "prerequisites\*"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userdesktop}\Assistente Acadêmico Local"; Filename: "{app}\runtime\pythonw.exe"; Parameters: "-m desktop.launcher"; WorkingDir: "{app}"
Name: "{group}\Assistente Acadêmico Local"; Filename: "{app}\runtime\pythonw.exe"; Parameters: "-m desktop.launcher"; WorkingDir: "{app}"
Name: "{group}\Desinstalar"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\runtime\pythonw.exe"; Parameters: "-m desktop.launcher"; WorkingDir: "{app}"; Description: "Preparar e abrir o assistente"; Flags: nowait postinstall skipifsilent

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
  PythonPath: String;
  Installed: Cardinal;
  CurrentMS, CurrentLS, RequiredMS, RequiredLS: Cardinal;
  CurrentEnough: Boolean;
begin
  Result := '';
  { Não encerra processos ou sessões de pesquisa automaticamente. }
  PythonPath := ExpandConstant('{app}\runtime\python.exe');
  if FileExists(PythonPath) then begin
    ExtractTemporaryFile('install_guard.py');
    if not Exec(PythonPath, '"' + ExpandConstant('{tmp}\install_guard.py') + '"', ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Code) then
      Result := 'Não foi possível verificar a instalação anterior. Encerre o aplicativo e tente novamente.'
    else if Code <> 0 then
      Result := 'Encerre o assistente pelo botão Encerrar aplicativo do painel antes de instalar ou atualizar.';
  end;
  if Result <> '' then Exit;
  if not RegQueryDWordValue(HKLM64, 'SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64', 'Installed', Installed) then Installed := 0;
  ExtractTemporaryFile('VC_redist.x64.exe');
  CurrentEnough := False;
  if GetVersionNumbers(ExpandConstant('{sys}\vcruntime140_1.dll'), CurrentMS, CurrentLS) and
     GetVersionNumbers(ExpandConstant('{tmp}\VC_redist.x64.exe'), RequiredMS, RequiredLS) then
    CurrentEnough := (CurrentMS > RequiredMS) or ((CurrentMS = RequiredMS) and (CurrentLS >= RequiredLS));
  if (Installed <> 1) or not CurrentEnough then begin
    if not ShellExec('runas', ExpandConstant('{tmp}\VC_redist.x64.exe'), '/install /passive /norestart', '', SW_SHOW, ewWaitUntilTerminated, Code) then
      Result := 'A instalação do componente Microsoft C++ precisa da permissão do Windows. Autorize e tente novamente.'
    else if Code = 3010 then begin
      NeedsRestart := True;
      Result := 'Reinicie o Windows para concluir o componente Microsoft C++ e execute o instalador novamente.';
    end
    else if (Code <> 0) and (Code <> 1638) then
      Result := 'O componente Microsoft C++ não foi instalado. Código: ' + IntToStr(Code);
  end;
end;
