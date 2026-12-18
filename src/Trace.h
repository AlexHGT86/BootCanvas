// Relative time from this executable's entry. One short write per milestone.
static HANDLE traceFile=INVALID_HANDLE_VALUE;
static LARGE_INTEGER clockStart,clockRate;
static SYSTEMTIME utc;
static void startClock(){
 QueryPerformanceFrequency(&clockRate);QueryPerformanceCounter(&clockStart);GetSystemTime(&utc);
}
static DWORD elapsed(){
 LARGE_INTEGER t;QueryPerformanceCounter(&t);
 return DWORD((t.QuadPart-clockStart.QuadPart)*1000/clockRate.QuadPart);
}
static void line(const char* key,DWORD value){
 if(traceFile==INVALID_HANDLE_VALUE)return;
 char buf[128];DWORD n;
 int len=wsprintfA(buf,"%lu ms %s=%lu\r\n",elapsed(),key,value);
 WriteFile(traceFile,buf,len,&n,nullptr);
}
static void beginLog(const wchar_t* name){
 traceFile=CreateFileW(name,GENERIC_WRITE,FILE_SHARE_READ,nullptr,CREATE_ALWAYS,FILE_ATTRIBUTE_NORMAL,nullptr);
 if(traceFile==INVALID_HANDLE_VALUE)return;
 char buf[128];DWORD n;
 int len=wsprintfA(buf,"%04u-%02u-%02uT%02u:%02u:%02u.%03uZ start pid=%lu\r\n",utc.wYear,utc.wMonth,utc.wDay,utc.wHour,utc.wMinute,utc.wSecond,utc.wMilliseconds,GetCurrentProcessId());
 WriteFile(traceFile,buf,len,&n,nullptr);
}
