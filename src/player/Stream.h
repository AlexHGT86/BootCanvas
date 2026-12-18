DWORD option(const wchar_t* name,DWORD fallback){
 wchar_t buf[8];
 DWORD n=GetEnvironmentVariableW(name,buf,8);
 if(!n)return fallback;
 if(n>=8)return MAXDWORD;
 DWORD v=0;
 for(DWORD i=0;i<n;++i){
  if(buf[i]<L'0'||buf[i]>L'9')return MAXDWORD;
  v=v*10+buf[i]-L'0';
 }
 return v;
}

struct Stream {
 HANDLE file,stop,gate,thread,ready[40],released[40];
 const Header* header;
 BYTE* slots[40];
 DWORD cap,minimum,profile,mode;
 DWORD priority,worker,ioBoost,observe,reserve,margin;
 void configure(){
  auto& m=live->metrics;
  m.observeMB=observe;m.reservePct=reserve;m.marginMs=margin;
  m.ioBoostRequested=ioBoost;
  // Win32 FILE_IO_PRIORITY_HINT_INFO has no above-normal hint.
  m.ioBoostError=ioBoost?ERROR_NOT_SUPPORTED:0;
  DWORD c=priority==2?HIGH_PRIORITY_CLASS:priority?ABOVE_NORMAL_PRIORITY_CLASS:NORMAL_PRIORITY_CLASS;
  m.requestedClass=c;
  if(!SetPriorityClass(GetCurrentProcess(),c))m.classError=GetLastError();
  m.actualClass=GetPriorityClass(GetCurrentProcess());
  if(!m.actualClass&&!m.classError)m.classError=GetLastError();
  m.workerRequest=worker;
 }
#ifdef SIMULATE_IO
 DWORD replay[39];
 bool loadReplay(){
  HANDLE f=CreateFileW(L"delay.bin",GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,0,nullptr);
  if(f==INVALID_HANDLE_VALUE)return false;
  DWORD got=0;
  BOOL ok=ReadFile(f,replay,sizeof replay,&got,nullptr);
  CloseHandle(f);
  if(!ok||got!=sizeof replay)return false;
  for(DWORD t:replay)if(t>19000000)return false;
  return true;
 }
#endif
 DWORD slot(DWORD i)const{return (i-1)%cap;}
 bool cancelled(){return WaitForSingleObject(stop,0)!=WAIT_TIMEOUT;}
 bool delay(DWORD bytes,DWORD start,DWORD offset,DWORD index){
#ifdef SIMULATE_IO
  if(profile){
   DWORD target=0;
   // Integrate a piecewise rate over byte ranges, independent of read granularity.
   for(DWORD pos=offset;pos<offset+bytes;){
    DWORD boundary=(pos/8000000+1)*8000000;
    DWORD next=boundary<offset+bytes?boundary:offset+bytes;
    DWORD rate=profile==1?10:profile==2?32:profile==4?
       ((pos/8000000)%3==1?10:40):40;
    target+=(next-pos)/rate;
    pos=next;
   }
   if(profile==5&&offset<64000000&&offset+bytes>=64000000)target+=650000;
   if(profile==6&&offset<96000000&&offset+bytes>=96000000)target+=650000;
   if(profile==7)return WaitForSingleObject(stop,30000)==WAIT_TIMEOUT;
   if(profile==8)target=replay[index-1];
   DWORD elapsed=us()-start;
   if(target>elapsed&&WaitForSingleObject(stop,(target-elapsed+999)/1000)!=WAIT_TIMEOUT)return false;
  }
#endif
  return true;
 }
 bool safe(DWORD i,DWORD bytes,DWORD elapsed,DWORD worst){
  if(i==39)return true;
  if(i<minimum)return false;
  if(mode==1)return true; // Fixed threshold control.
  if(bytes<observe*1000000)return false;
  if(mode==3){
   // Shortest trailing suffix covering the requested observation size.
   // A slow read leaves the estimate after enough new bytes arrive.
   DWORD first=i;
   bytes=header->block[i].len;
   while(first>1&&bytes<observe*1000000)bytes+=header->block[--first].len;
   elapsed=live->metrics.sample[i].end-live->metrics.sample[first].begin;
   worst=0;
  }
  // Conservative us/MB over the full prefix and slowest >=4 MB window.
  // This includes scheduling delay without extrapolating one tiny frame.
  ULONGLONG cost=ULONGLONG(elapsed)*1000000/bytes;
  if(cost<worst)cost=worst;
  if(cost<1000)cost=1000;
  live->metrics.estimateUsPerMB=DWORD(cost);
  // Check every future deadline against cumulative compressed demand.
  DWORD pending=0;
  for(DWORD j=i+1;j<=39;++j){
   pending+=header->block[j].len;
   if(cost*pending/1000000*(100+reserve)/100+margin*1000>(j-1)*100000)return false;
  }
  return true;
 }
 DWORD produce(){
  HANDLE self=GetCurrentThread();
  auto& m=live->metrics;
  if(!SetThreadPriority(self,worker?THREAD_PRIORITY_ABOVE_NORMAL:THREAD_PRIORITY_NORMAL))
   m.workerError=GetLastError();
  m.workerActual=GetThreadPriority(self);
  if(m.workerActual==THREAD_PRIORITY_ERROR_RETURN&&!m.workerError)m.workerError=GetLastError();
  DWORD bytes=0,worst=0,originUs=us(),windowStart=originUs,windowBytes=0;
  bool started=false;
  for(DWORD i=1;i<=39;++i){
   volatile Sample& s=live->metrics.sample[i];
   DWORD t=us();
   if(i>cap){
    HANDLE waits[]={stop,released[i-cap]};
    if(WaitForMultipleObjects(2,waits,FALSE,INFINITE)!=WAIT_OBJECT_0+1)return 5;
    s.blocked=us()-t;
   }
   if(cancelled())return 5;
   BYTE*& dst=slots[slot(i)];
   if(!dst){
    DWORD limit=header->block[i].len;
    for(DWORD j=i+cap;j<40;j+=cap)
     if(header->block[j].len>limit)limit=header->block[j].len;
    dst=(BYTE*)VirtualAlloc(nullptr,limit,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
   }
   if(!dst)return 15;
   DWORD n=header->block[i].len,got=0;
   s.begin=us();
   live->reads++;
   if(!ReadFile(file,dst,n,&got,nullptr)||got!=n)return 14;
   if(!delay(n,s.begin,bytes,i))return 5;
   s.end=us();s.bytes=n;
   bytes+=n;
   live->loaded=1024+bytes;
   windowBytes+=n;
   if(windowBytes>=observe*1000000){
    DWORD cost=DWORD(ULONGLONG(s.end-windowStart)*1000000/windowBytes);
    if(cost>worst)worst=cost;
    windowBytes=0;
    windowStart=s.end;
   }
   s.ready=us();
   SetEvent(ready[i]);
   if(!started){
    if(safe(i,bytes,us()-originUs,worst)){
     if(!live->metrics.fallback)live->metrics.decisionUs=us();
     started=true;
     live->metrics.initial=i;
     live->metrics.initialBytes=bytes;
     live->metrics.gate=live->preloadEnd=us();
     SetEvent(gate);
    }else if(i==cap){
     // No wrap has happened. Preserve the prefix and switch to full storage.
     live->metrics.decisionUs=us();
     cap=39;live->metrics.fallback=1;minimum=39;
    }
   }
  }
  return 0;
 }
 static DWORD WINAPI entry(void* p){return ((Stream*)p)->produce();}
 int wait(HANDLE event){
  HANDLE handles[]={event,thread};
  for(;;){
   if(!until(0))return 5;
   DWORD rc=MsgWaitForMultipleObjects(2,handles,FALSE,INFINITE,QS_ALLINPUT);
   if(rc==WAIT_OBJECT_0)return 0;
   if(rc==WAIT_OBJECT_0+1){
    DWORD code=14;
    GetExitCodeThread(thread,&code);
    return code?int(code):(WaitForSingleObject(event,0)==WAIT_OBJECT_0?0:14);
   }
   if(rc!=WAIT_OBJECT_0+2)return 14;
  }
 }
 int launch(){
  gate=CreateEventW(nullptr,TRUE,FALSE,nullptr);
  if(!gate)return 15;
  for(int i=1;i<=39;++i){
   ready[i]=CreateEventW(nullptr,TRUE,FALSE,nullptr);
   released[i]=CreateEventW(nullptr,TRUE,FALSE,nullptr);
   if(!ready[i]||!released[i])return 15;
  }
  thread=CreateThread(nullptr,0,entry,this,0,nullptr);
  if(!thread)return 15;
  return wait(gate);
 }
 void finish(){
  if(thread){
   SetEvent(stop);
   while(WaitForSingleObject(thread,25)==WAIT_TIMEOUT)CancelSynchronousIo(thread);
   CloseHandle(thread);
  }
  if(file&&file!=INVALID_HANDLE_VALUE)CloseHandle(file);
  if(stop)CloseHandle(stop);
  if(gate)CloseHandle(gate);
  for(int i=1;i<=39;++i){
   if(ready[i])CloseHandle(ready[i]);
   if(released[i])CloseHandle(released[i]);
  }
 }
};
Stream stream;
