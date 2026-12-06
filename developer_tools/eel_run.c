// Runtime EEL2 harness: compiles common funcs (flag 1) then executes flag-0 files in order.
// Stubs for REAPER builtins; file_var/file_mem/file_avail backed by a float stream.
// env STREAM_MODE=w|r , STREAM_FILE=path
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "ns-eel.h"
#include "ns-eel-int.h"
static NSEEL_VMCTX VM; static FILE *SF; static int SMODE; // 1=write 0=read
static EEL_F NSEEL_CGEN_CALL stub(void *o, INT_PTR np, EEL_F **p){ return 0; }
static EEL_F NSEEL_CGEN_CALL f_time(void *o, INT_PTR np, EEL_F **p){ return 1000.0; }
static EEL_F NSEEL_CGEN_CALL f_dbg(void *o, INT_PTR np, EEL_F **p){ printf("%.9g\n",(double)*p[0]); return 0; }
static EEL_F NSEEL_CGEN_CALL f_dbg2(void *o, INT_PTR np, EEL_F **p){ printf("[%.9g] %.9g\n",(double)*p[0],(double)*p[1]); return 0; }
static EEL_F NSEEL_CGEN_CALL f_avail(void *o, INT_PTR np, EEL_F **p){
  if(!SMODE){ long c=ftell(SF); fseek(SF,0,2); long e=ftell(SF); fseek(SF,c,0); return (EEL_F)((e-c)/4); }
  return -1; }
static EEL_F NSEEL_CGEN_CALL f_var(void *o, INT_PTR np, EEL_F **p){
  float f; if(SMODE){ f=(float)*p[1]; fwrite(&f,4,1,SF);} else { if(fread(&f,4,1,SF)==1) *p[1]=f; else *p[1]=0; } return 0; }
static EEL_F NSEEL_CGEN_CALL f_mem(void *o, INT_PTR np, EEL_F **p){
  unsigned off=(unsigned)(*p[1]+0.0001); long n=(long)(*p[2]+0.0001); float f;
  for(long i=0;i<n;i++){ EEL_F *r=NSEEL_VM_getramptr(VM,off+i,NULL); if(!r) continue;
    if(SMODE){ f=(float)*r; fwrite(&f,4,1,SF);} else { if(fread(&f,4,1,SF)==1) *r=f; else *r=0; } }
  return n; }
static EEL_F onstr(void *c, struct eelStringSegmentRec *l){ return 1; }
static EEL_F onnamed(void *c, const char *n){ return 1; }
static const char *names[]={"gfx_set","gfx_rect","gfx_line","gfx_circle","gfx_roundrect","gfx_arc","gfx_triangle","gfx_blit",
"gfx_setfont","gfx_showmenu","gfx_loadimg","gfx_getimgdim","gfx_setimgdim","gfx_blurto","gfx_setpixel","gfx_getpixel","gfx_lineto","gfx_rectto","gfx_blitext","gfx_muladdrect","gfx_transformblit","gfx_deltablit","gfx_gradrect","gfx_drawchar","gfx_drawnumber",
"gfx_drawstr","gfx_printf","gfx_getchar","gfx_getdropfile","gfx_measurestr",
"sliderchange","slider_automate","midirecv","midisend","file_open","file_close","file_riff","file_string",
"atomic_setifequal","atomic_set","atomic_get","atomic_add","atomic_exch","fft","ifft","fft_permute","fft_ipermute",
"strcpy","strcpy_from","strlen","str_getchar","str_setchar","sprintf","memset","memcpy",NULL};
int main(int argc,char**argv){
  NSEEL_init();
  for(int i=0;names[i];i++) NSEEL_addfunc_varparm(names[i],0,NSEEL_PProc_THIS,&stub);
  NSEEL_addfunc_varparm("time_precise",0,NSEEL_PProc_THIS,&f_time);
  NSEEL_addfunc_varparm("dbg",1,NSEEL_PProc_THIS,&f_dbg);
  NSEEL_addfunc_varparm("dbg2",2,NSEEL_PProc_THIS,&f_dbg2);
  NSEEL_addfunc_varparm("file_avail",1,NSEEL_PProc_THIS,&f_avail);
  NSEEL_addfunc_varparm("file_var",2,NSEEL_PProc_THIS,&f_var);
  NSEEL_addfunc_varparm("file_mem",3,NSEEL_PProc_THIS,&f_mem);
  VM=NSEEL_VM_alloc(); NSEEL_VM_setramsize(VM,22000000); NSEEL_VM_SetStringFunc(VM,onstr,onnamed);
  const char*sm=getenv("STREAM_MODE"); const char*sf=getenv("STREAM_FILE");
  if(sm&&sf){ SMODE=(sm[0]=='w'); SF=fopen(sf,SMODE?"wb":"rb"); if(!SF){printf("cannot open stream\n");return 2;} }
  NSEEL_CODEHANDLE hs[256]; int nh=0; int bad=0;
  for(int a=1;a<argc;a+=2){
    int flags=atoi(argv[a]); FILE*f=fopen(argv[a+1],"rb"); if(!f){printf("missing %s\n",argv[a+1]);return 2;}
    fseek(f,0,2); long n=ftell(f); fseek(f,0,0); char*b=calloc(n+1,1); fread(b,1,n,f); fclose(f);
    NSEEL_CODEHANDLE h=NSEEL_code_compile_ex(VM,b,0,flags); char*e=NSEEL_code_getcodeerror(VM);
    if(!h&&e){printf("FAIL %s: %s\n",argv[a+1],e);bad++;continue;}
    if(!(flags&1)) NSEEL_code_execute(h);
  }
  if(SF) fclose(SF);
  return bad;
}
void NSEEL_HOSTSTUB_EnterMutex(){} void NSEEL_HOSTSTUB_LeaveMutex(){}
