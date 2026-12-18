#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include "../Trace.h"
extern "C" __declspec(dllimport) DWORD WINAPI RtlComputeCrc32(DWORD,const void*,DWORD);
extern "C" __declspec(dllimport) BOOL WINAPI CreateDecompressor(DWORD,void*,HANDLE*);
extern "C" __declspec(dllimport) BOOL WINAPI Decompress(HANDLE,void*,SIZE_T,void*,SIZE_T,SIZE_T*);
constexpr DWORD M=1920*1080*3;
constexpr int W=2560,H=1440,N=W*H*3;
struct Entry {DWORD slot,crc;};
struct Block {DWORD offset,len,raw,crc,packed;};
struct Header {DWORD magic,fps,count,slots; union {Entry frame[60];Block block[40];};} h;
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
struct Live {
 DWORD pid, ready, openStart, openEnd, headerStart, headerEnd, finalWait,
       waitDone, returned, result, destroyStart, destroyEnd, summary, exiting, exitCode, overhead;
 Row rows[60];
};
static_assert(sizeof(Live)<=4096,"trace size");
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
 HANDLE m=CreateFileMappingW(f,nullptr,PAGE_READWRITE,0,4096,nullptr);
 if(m){
  void *p=MapViewOfFile(m,FILE_MAP_WRITE,0,0,4096);
  if(p)live=(volatile Live*)p;
  CloseHandle(m);
 }
 CloseHandle(f);
 if(live==&fallback){line("live_mapping_failed",1);return;}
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
bool until(DWORD deadline){
 for(;;){
  MSG m;
  while(PeekMessageW(&m,nullptr,0,0,PM_REMOVE)){DispatchMessageW(&m);if(quit)return false;}
  DWORD t=now(); if(t>=deadline)return true;
  MsgWaitForMultipleObjects(0,nullptr,FALSE,deadline-t,QS_ALLINPUT);
 }
}
int play(HWND w,const wchar_t* name,DWORD fps,DWORD t0){
 live->openStart=us();
 HANDLE f=CreateFileW(name,GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_FLAG_SEQUENTIAL_SCAN,nullptr);
 live->openEnd=us();
 if(f==INVALID_HANDLE_VALUE)return 13;
 line("opened_10.gt",1);
 DWORD got;
 LARGE_INTEGER size;
 live->headerStart=us();
 if(!GetFileSizeEx(f,&size)||!ReadFile(f,&h,sizeof h,&got,nullptr)||got!=sizeof h||
 h.fps!=10||fps!=10||h.count!=40||h.slots!=39)return 14;
 bool extended=h.magic==0x34305447;
 HANDLE decoder=nullptr;
 BYTE* compressed=nullptr;
 if(extended){
  DWORD offset=1024;
  for(DWORD i=1;i<40;i++){
   Block e=h.block[i];
   if(e.offset!=offset||!e.len||e.len>2*N||e.packed>1||(!e.packed&&e.len!=e.raw)||
      (e.raw!=N&&e.raw!=M)||(i==39&&e.raw!=N)||e.packed!=h.block[1].packed)return 14;
   offset+=e.len;
  }
  if(size.QuadPart!=offset)return 14;
  if(h.block[1].packed){
   compressed=(BYTE*)VirtualAlloc(nullptr,2*N,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
   if(!compressed||!CreateDecompressor(4,nullptr,&decoder))return 18;
  }
 }else{
  if(h.magic!=0x33305447||size.QuadPart!=1024+h.slots*N||h.frame[0].slot)return 14;
  for(DWORD i=1;i<40;i++)if(h.frame[i].slot!=i)return 14;
 }
 live->headerEnd=us();
 auto pool=(BYTE*)VirtualAlloc(nullptr,N*2,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
 if(!pool)return 15;
 DWORD last=0;

 DWORD previous=t0;
 for(DWORD i=1;i<h.count;i++){
  volatile Row& r=live->rows[i];
  r.number=i;
  r.due=(previous+1000/fps)*1000;
  Block block;
  if(extended)block=h.block[i];
  else block={1024+(i-1)*N,N,N,h.frame[i].crc,0};
  Entry e={i,block.crc};
  BYTE* next=front==pool?pool+N:pool;
  if(e.slot && e.slot!=last){
   DWORD pos=block.offset;
   got=0;
   r.ioStart=us();
   bool ok=SetFilePointer(f,pos,nullptr,FILE_BEGIN)==pos && ReadFile(f,decoder?compressed:next,block.len,&got,nullptr);
   r.ioEnd=us();
   r.bytes=got;
   if(!ok||got!=block.len)return 14;
   if(decoder){
    SIZE_T n=0;
    r.decodeStart=us();
    BOOL success=Decompress(decoder,compressed,got,next,block.raw,&n);
    r.decodeEnd=us();
    if(!success||n!=block.raw)return 19;
   }
   r.crcStart=us();
   DWORD crc=RtlComputeCrc32(0,next,block.raw);
   r.crcEnd=us();
   if(crc!=e.crc)return 14;
  }
  // Never recover lost time by shortening the next frame.
  DWORD due=previous+1000/fps;
  r.waitStart=us();
  bool waited=until(due);
  r.waitEnd=us();
  if(!waited)return 5;
  DWORD t=now();
  if(t>due+8)stats[4]++;

  if(last!=e.slot){
   bmi.bmiHeader.biWidth=block.raw==M?1920:W;
   bmi.bmiHeader.biHeight=block.raw==M?-1080:-H;
   front=e.slot?next:nullptr;
   r.drawStart=us();
   HDC dc=GetDC(w);bool ok=paint(dc);GdiFlush();ReleaseDC(w,dc);
   r.drawEnd=us();
   if(!ok)return 16;
   last=e.slot;stats[6]++;
   if(!stats[2]){stats[2]=now();line("first_data_frame",i);}
  }
  stats[3]=previous=now();
  r.actual=r.drawEnd?r.drawEnd:us();
  r.cumulative=r.actual-live->rows[0].actual;
  r.completed=1;
  if(i==h.count-1)line("last_frame",i);
 }
 DWORD end=previous+1000/fps;

 live->finalWait=us();
 bool finished=until(end);
 live->waitDone=us();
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
 int rc=play(w,ten?L"10.gt":L"15.gt",ten?10:15,stats[1]);
 live->returned=us();live->result=rc;
 live->destroyStart=us();
 DestroyWindow(w);
 live->destroyEnd=us();
 line("late_over_8ms",stats[4]);line("skipped",stats[5]);line("drawn_data_frames",stats[6]);
 line("playback_end",rc);
 live->summary=us();
 return rc;
}
extern "C" void BootMain(){startClock();int rc=run();line("exit",rc);live->exitCode=rc;live->exiting=us();ExitProcess(rc);}
