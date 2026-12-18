// Windows 11 x64. No CRT, shell, elevation, registry or console.
#define _WIN32_WINNT 0x0A00
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include "../Trace.h"

namespace {
constexpr DWORD MaxPath = 32768;
constexpr DWORD LimitMs = 20000;
wchar_t root[MaxPath], player[MaxPath], path[MaxPath], command[MaxPath];
STARTUPINFOEXW start;
PROCESS_INFORMATION proc;
JOBOBJECT_EXTENDED_LIMIT_INFORMATION policy;
bool append(wchar_t *buf, const wchar_t *tail) {
    if (lstrlenW(buf) + lstrlenW(tail) >= int(MaxPath)) return false;
    lstrcatW(buf, tail);
    return true;
}
bool file(const wchar_t* name) {
    auto attr = GetFileAttributesW(name);
    return attr != INVALID_FILE_ATTRIBUTES && !(attr & FILE_ATTRIBUTE_DIRECTORY);
}
int run(){
 DWORD n=GetModuleFileNameW(nullptr,root,MaxPath);
 if(!n||n>=MaxPath)return 3;
 while(n&&root[n-1]!=L'\\')--n;
 root[n]=0;
 // Parse one argument, including Windows PowerShell 5.1 trailing whitespace.
 int argc=0;
 auto argv=CommandLineToArgvW(GetCommandLineW(),&argc);
 if(!argv)return 2;
 wchar_t mode[8];
 bool valid=argc==2 && lstrlenW(argv[1])<8;
 if(valid)lstrcpyW(mode,argv[1]);
 LocalFree(argv);
 if(!valid)return 2;
 if(lstrcmpW(mode,L"--run"))return 2;
 if(!CreateMutexW(nullptr,FALSE,L"Local\\BootCanvasBootLauncherV2")||GetLastError()==ERROR_ALREADY_EXISTS)return 4;
 SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
 if(!append(path,root)||!append(path,L"GDI-Launcher.log"))return 3;
 beginLog(path);
 line("timeout_ms",LimitMs);
 if(!append(player,root)||!append(player,L"Frames.exe"))return 3;
 append(command,L"Frames.exe #10");
 if(!file(player))return 10;
    // Private unnamed job. Atomic assignment at creation closes the crash window.
    HANDLE job=CreateJobObjectW(nullptr,nullptr);
    policy.BasicLimitInformation.LimitFlags=JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    if (!job || !SetInformationJobObject(job,JobObjectExtendedLimitInformation,&policy,sizeof(policy))) return 20;
    SIZE_T bytes=0;
    InitializeProcThreadAttributeList(nullptr,1,0,&bytes);
    if (!bytes) return 21;
    start.lpAttributeList=(LPPROC_THREAD_ATTRIBUTE_LIST)HeapAlloc(GetProcessHeap(),0,bytes);
    if (!start.lpAttributeList || !InitializeProcThreadAttributeList(start.lpAttributeList,1,0,&bytes)
        || !UpdateProcThreadAttribute(start.lpAttributeList,0,PROC_THREAD_ATTRIBUTE_JOB_LIST,
                                     &job,sizeof(job),nullptr,nullptr)) return 21;
    start.StartupInfo.cb=sizeof(start);
    if (!CreateProcessW(player,command,nullptr,nullptr,FALSE,
        CREATE_NO_WINDOW|EXTENDED_STARTUPINFO_PRESENT,nullptr,root,&start.StartupInfo,&proc)) return 22;
    CloseHandle(proc.hThread);
    line("child_pid",proc.dwProcessId);
    DWORD result=WaitForSingleObject(proc.hProcess,LimitMs);
    DWORD code=1;
    if (result==WAIT_OBJECT_0) GetExitCodeProcess(proc.hProcess,&code);
    CloseHandle(job); // timeout, failed wait, or lingering child processes
    CloseHandle(proc.hProcess);
    line("wait",result);
    if (result==WAIT_TIMEOUT) return 30;
    if (result!=WAIT_OBJECT_0) return 31;
    return int(code);
}
}
extern "C" void BootMain() { startClock();int rc=run();line("exit",rc);ExitProcess(rc); }
