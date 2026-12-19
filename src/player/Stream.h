// The compressed ring uses monotonically increasing byte positions. A frame
// remains owned by the consumer until decompression has finished.
struct Plan {
 DWORD magic,indexCRC,fps,width,height,start,budget,full,metaSize,metaCRC,recordCRC;
};
struct Stream {
 HANDLE file,stop,gate,thread,ready[121],released[121];
 const Header* header;
 BYTE *ring,*scratch;
 DWORD indexBytes,capacity,scratchSize;
 Plan plan;
 BYTE meta[32768];
 bool readExact(HANDLE f,void* p,DWORD n){
  DWORD got=0;
  return ReadFile(f,p,n,&got,nullptr)&&got==n;
 }
 bool configure(DWORD payload){
  HANDLE f=CreateFileW(L"10.bcp",GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,0,nullptr);
  if(f==INVALID_HANDLE_VALUE)return false;
  LARGE_INTEGER size;
  bool valid=GetFileSizeEx(f,&size)&&readExact(f,&plan,sizeof plan)
   &&plan.magic==0x31504342&&plan.indexCRC==RtlComputeCrc32(0,header,indexBytes)
   &&plan.fps==header->fps&&plan.width==W&&plan.height==H
   &&plan.recordCRC==RtlComputeCrc32(0,&plan,sizeof plan-4)
   &&plan.metaSize&&plan.metaSize<=sizeof meta&&size.QuadPart==sizeof plan+plan.metaSize
   &&readExact(f,meta,plan.metaSize)&&plan.metaCRC==RtlComputeCrc32(0,meta,plan.metaSize);
  CloseHandle(f);
  if(!valid||plan.full>1||!plan.start||plan.start>payload||plan.start>plan.budget||
     plan.budget>512u*1024*1024||bool(plan.full)!=(plan.start==payload))return false;
  capacity=plan.budget<payload?plan.budget:payload;
  bool aligned=false;
  for(DWORD i=1;i<header->count;i++){
   Block b=header->block[i];
   if(b.len>capacity)return false;
   if(b.offset-indexBytes+b.len==plan.start)aligned=true;
   if(b.offset-indexBytes>=payload)return false;
   if((b.offset-indexBytes)%capacity+b.len>capacity&&scratchSize<b.len)scratchSize=b.len;
  }
  if(!aligned)return false;
  live->metrics.mode=plan.full?5:4;
  live->metrics.capacity=capacity;
  live->metrics.minimum=plan.start;
  return true;
 }
#ifdef SIMULATE_IO
 DWORD delayUs[120];
 bool simulation(){
  HANDLE f=CreateFileW(L"delay.bin",GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,0,nullptr);
  if(f==INVALID_HANDLE_VALUE)return false;
  bool ok=readExact(f,delayUs,(header->count-1)*sizeof(DWORD));
  CloseHandle(f);
  for(auto t:delayUs)if(t>19000000)return false;
  live->metrics.profile=8;
  return ok;
 }
 bool delay(DWORD i,DWORD begin,HANDLE clock){
  DWORD elapsed=us()-begin;
  if(delayUs[i-1]<=elapsed)return true;
  LARGE_INTEGER due;
  due.QuadPart=-10LL*(delayUs[i-1]-elapsed);
  HANDLE events[]={stop,clock};
  return SetWaitableTimer(clock,&due,0,nullptr,nullptr,FALSE)&&
    WaitForMultipleObjects(2,events,FALSE,INFINITE)==WAIT_OBJECT_0+1;
 }
#endif
 BYTE* input(Block b){
  DWORD pos=(b.offset-indexBytes)%capacity;
  if(pos+b.len<=capacity)return ring+pos;
  DWORD tail=capacity-pos;
  for(DWORD j=0;j<tail;j++)scratch[j]=ring[pos+j];
  for(DWORD j=tail;j<b.len;j++)scratch[j]=ring[j-tail];
  return scratch;
 }
 bool read(BYTE* p,DWORD n){
  live->reads++;
  if(!readExact(file,p,n))return false;
  live->loaded+=n;
  return true;
 }
 int produce(){
#ifdef SIMULATE_IO
  HANDLE clock=CreateWaitableTimerExW(nullptr,nullptr,2,TIMER_MODIFY_STATE|SYNCHRONIZE);
  if(!clock)return 15;
#endif
  DWORD next=1,consumed=0,written=0;
  for(DWORD i=1;i<header->count;i++){
   volatile Sample& s=live->metrics.sample[i];
   DWORD remaining=header->block[i].len;
   while(remaining){
    if(WaitForSingleObject(stop,0)==WAIT_OBJECT_0)return 5;
    while(written-consumed==capacity){
     DWORD t=us();
     HANDLE events[]={stop,released[next]};
     if(WaitForMultipleObjects(2,events,FALSE,INFINITE)!=WAIT_OBJECT_0+1)return 5;
     s.blocked+=us()-t;
     consumed+=header->block[next++].len;
    }
    DWORD pos=written%capacity,n=capacity-(written-consumed);
    if(n>capacity-pos)n=capacity-pos;
    if(n>remaining)n=remaining;
    if(!s.begin)s.begin=us();
    if(!read(ring+pos,n))return 14;
    written+=n;remaining-=n;
   }
#ifdef SIMULATE_IO
   if(!delay(i,s.begin,clock))return 5;
#endif
   s.end=us();s.bytes=header->block[i].len;
   s.ready=us();
   SetEvent(ready[i]);
   if(written==plan.start){
    live->metrics.initial=i;
    live->metrics.initialBytes=written;
    live->metrics.decisionUs=live->metrics.gate=live->preloadEnd=us();
    SetEvent(gate);
   }
  }
#ifdef SIMULATE_IO
  CloseHandle(clock);
#endif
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
  ring=(BYTE*)VirtualAlloc(nullptr,capacity,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
  if(scratchSize)scratch=(BYTE*)VirtualAlloc(nullptr,scratchSize,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
  if(!ring||(scratchSize&&!scratch))return 15;
  gate=CreateEventW(nullptr,TRUE,FALSE,nullptr);
  if(!gate)return 15;
  for(int i=1;i<121;++i){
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
  for(int i=1;i<121;++i){
   if(ready[i])CloseHandle(ready[i]);
   if(released[i])CloseHandle(released[i]);
  }
 }
};
Stream stream;
