#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <psapi.h>
#include "../Trace.h"
extern "C" __declspec(dllimport) DWORD WINAPI RtlComputeCrc32(DWORD,const void*,DWORD);
extern "C" __declspec(dllimport) BOOL WINAPI CreateDecompressor(DWORD,void*,HANDLE*);
extern "C" __declspec(dllimport) BOOL WINAPI Decompress(HANDLE,void*,SIZE_T,void*,SIZE_T,SIZE_T*);
constexpr DWORD M=1920*1080*3;
constexpr int W=2560,H=1440,N=W*H*3;

struct Block {DWORD offset,len,raw,crc,packed;};
struct Header {DWORD magic,fps,count,slots; Block block[121];};
BITMAPINFO bmi;
WNDCLASSW wc;
RECT bounds;
BYTE *front;
bool quit;
LARGE_INTEGER freq,origin;
// File-backed trace. Zero = not reached. Publish each boundary immediately.
struct Row {
 DWORD number, due, ioStart, ioEnd, bytes, crcStart, crcEnd, waitStart, waitEnd,
       drawStart, drawEnd, actual, cumulative, completed, decodeStart, decodeEnd;
};
// Single producer, single consumer. Each completion event is signalled once.
// Slots remain owned by the consumer until decompression has finished.
struct Sample {DWORD begin,end,bytes,blocked,need,acquired,ready,release;};
struct Metrics {
 DWORD capacity,minimum,initial,initialBytes,gate,profile,fallback,mode;
 Sample sample[208];
 DWORD estimateUsPerMB,decisionUs;
 DWORD requestedClass,actualClass,classError,workerRequest,workerActual,workerError;
 DWORD observeMB,reservePct,marginMs,ioBoostRequested,ioBoostError;
};
struct Live {
 DWORD pid, ready, openStart, openEnd, headerStart, headerEnd, finalWait,
       waitDone, returned, result, destroyStart, destroyEnd, summary, exiting, exitCode, overhead;
 Row rows[128];
 DWORD version, preloadStart, preloadEnd, loaded, reads, peakKiB, cpuUs;
 Metrics metrics;
 DWORD fps,count,indexBytes;
};
static_assert(sizeof(Live)==15036,"trace size");
Live fallback;
volatile Live* live=&fallback;
DWORD us(){
 LARGE_INTEGER t;QueryPerformanceCounter(&t);
 return 1+DWORD((t.QuadPart-origin.QuadPart)*1000000/freq.QuadPart);
}
void openLive(){
 DWORD t=us();
 HANDLE f=CreateFileW(L"GDI-Live.bin",GENERIC_READ|GENERIC_WRITE,FILE_SHARE_READ|FILE_SHARE_WRITE,nullptr,CREATE_ALWAYS,FILE_ATTRIBUTE_NORMAL,nullptr);
 if(f==INVALID_HANDLE_VALUE){line("live_error",GetLastError());return;}
 HANDLE m=CreateFileMappingW(f,nullptr,PAGE_READWRITE,0,16384,nullptr);
 if(m){
  void *p=MapViewOfFile(m,FILE_MAP_WRITE,0,0,16384);
  if(p)live=(volatile Live*)p;
  CloseHandle(m);
 }
 CloseHandle(f);
 if(live==&fallback){line("live_mapping_failed",1);return;}
 live->version=11;
 live->pid=GetCurrentProcessId();
 live->ready=us();
 live->overhead=live->ready-t;
}
DWORD stats[8]; // window, black, first data, final, late, skipped, presented, pid
DWORD now(){
 LARGE_INTEGER t; QueryPerformanceCounter(&t);
 return DWORD((t.QuadPart-origin.QuadPart)*1000/freq.QuadPart);
}
bool paint(HDC dc){
 if(!front) return PatBlt(dc,0,0,bounds.right,bounds.bottom,BLACKNESS);
 if(bmi.bmiHeader.biWidth==1920)SetStretchBltMode(dc,COLORONCOLOR);
 int r=StretchDIBits(dc,0,0,bounds.right,bounds.bottom,0,0,bmi.bmiHeader.biWidth,-bmi.bmiHeader.biHeight,front,&bmi,DIB_RGB_COLORS,SRCCOPY);
 return r>0;
}
LRESULT CALLBACK events(HWND w,UINT m,WPARAM k,LPARAM l){
 if(m==WM_CLOSE || (m==WM_KEYDOWN && k==VK_ESCAPE)){quit=true;return 0;}
 if(m==WM_SETCURSOR){SetCursor(nullptr);return TRUE;}
 if(m==WM_ERASEBKGND)return 1;
 if(m==WM_PAINT){PAINTSTRUCT ps;HDC dc=BeginPaint(w,&ps);if(!paint(dc))quit=true;EndPaint(w,&ps);return 0;}
 return DefWindowProcW(w,m,k,l);
}
HANDLE timer;
ULONGLONG cpuTime(){
 FILETIME created,ended,kernel,user;
 if(!GetProcessTimes(GetCurrentProcess(),&created,&ended,&kernel,&user))return 0;
 return (ULONGLONG(kernel.dwHighDateTime)+user.dwHighDateTime)*4294967296ULL+
        kernel.dwLowDateTime+ULONGLONG(user.dwLowDateTime);
}
// QPC microseconds from worker entry. Wake for messages or the next deadline.
bool until(DWORD deadline){
 for(;;){
  MSG m;
  while(PeekMessageW(&m,nullptr,0,0,PM_REMOVE)){DispatchMessageW(&m);if(quit)return false;}
  DWORD t=us(); if(t>=deadline)return true;
  LARGE_INTEGER relative;
  relative.QuadPart=-10LL*(deadline-t);
  if(timer && SetWaitableTimer(timer,&relative,0,nullptr,nullptr,FALSE)){
   if(MsgWaitForMultipleObjects(1,&timer,FALSE,INFINITE,QS_ALLINPUT)!=WAIT_FAILED)continue;
  }
  MsgWaitForMultipleObjects(0,nullptr,FALSE,(deadline-t+999)/1000,QS_ALLINPUT);
 }
}
#include "Stream.h"
int play(HWND w,const wchar_t* name,DWORD fps){
 live->openStart=us();
 HANDLE f=CreateFileW(name,GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_FLAG_SEQUENTIAL_SCAN,nullptr);
 live->openEnd=us();
 if(f==INVALID_HANDLE_VALUE)return 13;
 stream.file=f;
 stream.stop=CreateEventW(nullptr,TRUE,FALSE,nullptr);
 if(!stream.stop)return 15;
 line("opened_10.gt",1);
 LARGE_INTEGER size;
 live->preloadStart=live->headerStart=us();
 constexpr DWORD MaxBytes=4096u+120u*2*N;
 if(!GetFileSizeEx(f,&size)||size.QuadPart<1024||size.QuadPart>MaxBytes)return 14;
 DWORD length=DWORD(size.QuadPart);
 alignas(Header) static BYTE image[4096];
 if(!stream.read(image,1024))return 14;
 const Header& header=*reinterpret_cast<const Header*>(image);
 if(header.magic==0x34305447){
  if(header.fps!=10||header.count!=40||header.slots!=39)return 14;
  stream.indexBytes=1024;
 }else if(header.magic==0x35305447){
  if(!header.fps||header.fps>30||header.count<3||header.count>121||
     header.slots!=header.count-1||!stream.read(image+1024,3072))return 14;
  stream.indexBytes=4096;
 }else return 14;
 fps=header.fps;
 live->fps=fps;live->count=header.count;live->indexBytes=stream.indexBytes;
 DWORD offset=stream.indexBytes;
 for(DWORD i=1;i<header.count;i++){
  Block e=header.block[i];
  if(e.offset!=offset||!e.len||e.len>2*N||e.len>length-offset||
     e.raw!=N||e.packed!=1)return 14;
  offset+=e.len;
 }
 if(offset!=length)return 14;
 stream.header=&header;
 if(!stream.configure(length-stream.indexBytes))return 20;
#ifdef SIMULATE_IO
 if(!stream.simulation())return 2;
#endif
 live->headerEnd=us();
 int launched=stream.launch();
 if(launched)return launched;
 HANDLE decoder=nullptr;
 if(!CreateDecompressor(4,nullptr,&decoder))return 18;
 auto pool=(BYTE*)VirtualAlloc(nullptr,N*2,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
 if(!pool)return 15;
 DWORD last=0;

 // High-resolution auto-reset timer. Fall back to a normal message wait.
 timer=CreateWaitableTimerExW(nullptr,nullptr,2,TIMER_MODIFY_STATE|SYNCHRONIZE);
 const DWORD period=1000000/fps;
 DWORD due=live->metrics.gate;
 ULONGLONG cpuStart=0;
 for(DWORD i=1;i<header.count;i++){
  volatile Row& r=live->rows[i];
  r.number=i;
  r.due=due;
  if(!until(0))return 5;
  Block block=header.block[i];

  BYTE* next=front==pool?pool+N:pool;
  {
   SIZE_T n=0;
   volatile Sample& sample=live->metrics.sample[i];
   BYTE* source;
   {
    sample.need=us();
    int rc=stream.wait(stream.ready[i]);
    if(rc)return rc;
    sample.acquired=us();
    source=stream.input(block);
   }
   r.decodeStart=us();
   BOOL success=Decompress(decoder,source,block.len,next,block.raw,&n);
   r.decodeEnd=us();
   {
    sample.release=us();
    SetEvent(stream.released[i]);
   }
   if(!success||n!=block.raw)return 19;
   r.crcStart=us();
   DWORD crc=RtlComputeCrc32(0,next,block.raw);
   r.crcEnd=us();
   if(crc!=block.crc)return 14;
  }

  r.waitStart=us();
  bool waited=until(due);
  r.waitEnd=us();
  if(!waited)return 5;


  if(last!=i){
   bmi.bmiHeader.biWidth=block.raw==M?1920:W;
   bmi.bmiHeader.biHeight=block.raw==M?-1080:-H;
   front=i?next:nullptr;
   r.drawStart=us();
   HDC dc=GetDC(w);bool ok=paint(dc);GdiFlush();ReleaseDC(w,dc);
   r.drawEnd=us();
   if(!ok)return 16;
   last=i;stats[6]++;
   if(!stats[2]){stats[2]=now();line("first_data_frame",i);}
  }
  // Anchor on the first data draw. Rebase after stalls, never skip a slot.
  if(i==1)cpuStart=cpuTime();
  bool late=r.drawStart>due+8000;
  if(late)stats[4]++;
  if(i==1||late)due=r.drawStart;
  if(r.drawEnd-r.drawStart>8000)due=r.drawEnd;
  due+=period;
  stats[3]=now();
  r.actual=r.drawEnd?r.drawEnd:us();
  r.cumulative=r.actual-live->rows[0].actual;
  r.completed=1;
  if(i==header.count-1)line("last_frame",i);
 }
 DWORD end=live->rows[header.count-1].actual+period;

 live->finalWait=us();
 bool finished=until(end);
 live->waitDone=us();
 ULONGLONG cpuEnd=cpuTime();
 if(cpuEnd>=cpuStart)live->cpuUs=DWORD((cpuEnd-cpuStart)/10);
 if(timer)CloseHandle(timer);
 return finished?0:5;
}
int run(){
 QueryPerformanceFrequency(&freq);QueryPerformanceCounter(&origin);
 const wchar_t* a=GetCommandLineW();
 while(*a && *a!=L'#')++a;
 bool ten=!lstrcmpW(a,L"#10");
 if(!ten && lstrcmpW(a,L"#15"))return 2;
 BOOL job=FALSE;
 if(!IsProcessInJob(GetCurrentProcess(),nullptr,&job)||!job)return 3;
 if(!CreateMutexW(nullptr,FALSE,L"Local\\BootCanvasFrameWorker")||GetLastError()==ERROR_ALREADY_EXISTS)return 4;
 beginLog(L"GDI-Frames.log");
 openLive();
 SetProcessDPIAware();
 bounds.right=GetSystemMetrics(SM_CXSCREEN);bounds.bottom=GetSystemMetrics(SM_CYSCREEN);
 wc.lpfnWndProc=events;wc.hInstance=GetModuleHandleW(nullptr);wc.lpszClassName=L"BootCanvasPlayer";
 if(!RegisterClassW(&wc))return 17;
 HWND w=CreateWindowExW(WS_EX_TOPMOST|WS_EX_TOOLWINDOW,wc.lpszClassName,L"BootCanvas",WS_POPUP,0,0,bounds.right,bounds.bottom,nullptr,nullptr,wc.hInstance,nullptr);
 if(!w)return 17;
 stats[0]=now();line("window_created",1);
 bmi.bmiHeader.biSize=sizeof(BITMAPINFOHEADER);bmi.bmiHeader.biWidth=W;bmi.bmiHeader.biHeight=-H;
 bmi.bmiHeader.biPlanes=1;bmi.bmiHeader.biBitCount=24;
 volatile Row& zero=live->rows[0];
 zero.drawStart=us();
 ShowWindow(w,SW_SHOW);UpdateWindow(w);GdiFlush();
 zero.drawEnd=us();zero.actual=zero.drawEnd;zero.completed=quit?0:1;
 stats[1]=now();line("black_fullscreen",!quit);
 int rc=play(w,ten?L"10.gt":L"15.gt",ten?10:15);
 stream.finish();
 live->returned=us();
 PROCESS_MEMORY_COUNTERS counters;
 if(K32GetProcessMemoryInfo(GetCurrentProcess(),&counters,sizeof counters))
  live->peakKiB=DWORD(counters.PeakWorkingSetSize/1024);live->result=rc;
 live->destroyStart=us();
 DestroyWindow(w);
 live->destroyEnd=us();
 line("late_over_8ms",stats[4]);line("skipped",stats[5]);line("drawn_data_frames",stats[6]);
 line("playback_end",rc);
 live->summary=us();
 return rc;
}
extern "C" void BootMain(){startClock();int rc=run();line("exit",rc);live->exitCode=rc;live->exiting=us();ExitProcess(rc);}
