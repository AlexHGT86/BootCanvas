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
struct Header {DWORD magic,fps,count,slots; Block block[40];};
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
 Row rows[60];
 DWORD version, preloadStart, preloadEnd, loaded, reads, peakKiB, cpuUs;
 Metrics metrics;
};
static_assert(sizeof(Live)<=12288,"trace size");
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
 HANDLE m=CreateFileMappingW(f,nullptr,PAGE_READWRITE,0,12288,nullptr);
 if(m){
  void *p=MapViewOfFile(m,FILE_MAP_WRITE,0,0,12288);
  if(p)live=(volatile Live*)p;
  CloseHandle(m);
 }
 CloseHandle(f);
 if(live==&fallback){line("live_mapping_failed",1);return;}
 live->version=9;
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
#ifdef SIMULATE_IO
 stream.mode=option(L"BC_MODE",0);
 stream.cap=option(L"BC_CAP",32);
 stream.minimum=option(L"BC_MIN",4);
 stream.profile=option(L"BC_SIM",0);
 stream.priority=option(L"BC_PRIORITY",0);
 stream.worker=option(L"BC_WORKER",0);
 stream.ioBoost=option(L"BC_IOBOOST",0);
 stream.observe=option(L"BC_MB",4);
 stream.reserve=option(L"BC_RESERVE",stream.mode==3?10:20);
 stream.margin=option(L"BC_MARGIN",stream.mode==3?150:750);
 if(stream.profile==8&&(!stream.mode||!stream.loadReplay()))return 2;
#else
 // Isolated sign-in candidate. The simulator alone reads environment options.
 stream.mode=1;stream.cap=32;stream.minimum=14;
 stream.observe=4;stream.reserve=10;stream.margin=150;
#endif
 if(stream.priority>2||stream.worker>1||stream.ioBoost>1||
    !stream.observe||stream.observe>128||stream.reserve>100||stream.margin>5000||
    stream.mode>3||stream.profile>8||!stream.cap||stream.cap>39||
    !stream.minimum||stream.minimum>stream.cap)return 2;
 stream.configure();
 stream.stop=CreateEventW(nullptr,TRUE,FALSE,nullptr);
 if(!stream.stop)return 15;
 live->metrics.mode=stream.mode;
 live->metrics.capacity=stream.cap;
 live->metrics.minimum=stream.minimum;
 live->metrics.profile=stream.profile;
 line("opened_10.gt",1);
 LARGE_INTEGER size;
 live->preloadStart=live->headerStart=us();
 constexpr DWORD MaxBytes=1024+39*2*N;
 if(!GetFileSizeEx(f,&size)||size.QuadPart<1024||size.QuadPart>MaxBytes)return 14;
 DWORD length=DWORD(size.QuadPart);
 BYTE* image=(BYTE*)VirtualAlloc(nullptr,stream.mode?1024:length,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
 if(!image)return 15;
 // Keep the file cursor sequential. Pump window messages between bounded reads.
 DWORD loaded=0;
 while(loaded<length){
  if(!until(0))return 5;
  constexpr DWORD Chunk=4*1024*1024;
  DWORD request=loaded?length-loaded:1024;
  if(request>Chunk)request=Chunk;
  DWORD got=0;
  volatile Sample& chunk=live->metrics.sample[live->reads];
  if(!stream.mode)chunk.begin=us();
  live->reads++;
  if(!ReadFile(f,image+loaded,request,&got,nullptr)||got!=request)return 14;
  if(!stream.mode){
   if(loaded&&!stream.delay(got,chunk.begin,loaded-1024,0))return 5;
   chunk.end=us();chunk.bytes=got;
  }
  loaded+=got;
  live->loaded=loaded;
  if(loaded==1024){
   const Header& header=*reinterpret_cast<const Header*>(image);
   if(header.magic!=0x34305447||header.fps!=10||fps!=10||
      header.count!=40||header.slots!=39)return 14;
   DWORD offset=1024;
   for(DWORD i=1;i<40;i++){
    Block e=header.block[i];
    if(e.offset!=offset||!e.len||e.len>2*N||e.len>length-offset||
       e.raw!=N||e.packed!=1)return 14;
    offset+=e.len;
   }
   if(offset!=length)return 14;
   live->headerEnd=us();
   if(stream.mode){
    stream.header=&header;
    int rc=stream.launch();
    if(rc)return rc;
    break;
   }
  }
 }
 if(!stream.mode){
  CloseHandle(f);stream.file=nullptr;
  live->metrics.initial=39;live->metrics.initialBytes=length-1024;
  live->metrics.gate=live->preloadEnd=us();
 }
 const Header& header=*reinterpret_cast<const Header*>(image);
 HANDLE decoder=nullptr;
 if(!CreateDecompressor(4,nullptr,&decoder))return 18;
 auto pool=(BYTE*)VirtualAlloc(nullptr,N*2,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
 if(!pool)return 15;
 DWORD last=0;

 // High-resolution auto-reset timer. Fall back to a normal message wait.
 timer=CreateWaitableTimerExW(nullptr,nullptr,2,TIMER_MODIFY_STATE|SYNCHRONIZE);
 const DWORD period=1000000/fps;
 DWORD due=live->rows[0].actual+period;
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
   BYTE* source=image;
   if(stream.mode){
    sample.need=us();
    int rc=stream.wait(stream.ready[i]);
    if(rc)return rc;
    sample.acquired=us();
    source=stream.slots[stream.slot(i)];
   }else source+=block.offset;
   r.decodeStart=us();
   BOOL success=Decompress(decoder,source,block.len,next,block.raw,&n);
   r.decodeEnd=us();
   if(stream.mode){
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
 DWORD end=live->rows[39].actual+period;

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
