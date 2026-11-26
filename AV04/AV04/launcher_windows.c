#define UNICODE
#define _UNICODE
#include <windows.h>
#include <wchar.h>
int WINAPI wWinMain(HINSTANCE h,HINSTANCE prev,PWSTR cmd,int show) {
    wchar_t base[32768], python[32768], script[32768], args[32768];
    DWORD n=GetModuleFileNameW(NULL,base,32768);
    if(!n || n>=32700) return 1;
    wchar_t *sep=wcsrchr(base,L'\\');if(!sep)return 1;*sep=0;
    _snwprintf(python,32768,L"%ls\\runtime\\pythonw.exe",base);
    _snwprintf(script,32768,L"%ls\\app\\iniciar.py",base);
    _snwprintf(args,32768,L"\"%ls\" \"%ls\"",python,script);
    STARTUPINFOW si={0};si.cb=sizeof(si);PROCESS_INFORMATION pi={0};
    if(!CreateProcessW(python,args,NULL,NULL,FALSE,0,NULL,base,&si,&pi)) {
        MessageBoxW(NULL,L"Não foi possível iniciar. Extraia todo o ZIP e mantenha as pastas runtime e app ao lado do executável.",L"Schulz Calibração",MB_OK|MB_ICONERROR);return 1;
    }
    CloseHandle(pi.hThread);CloseHandle(pi.hProcess);return 0;
}
