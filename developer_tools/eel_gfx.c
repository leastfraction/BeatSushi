// Offline @gfx recorder for BeatSushi: runs the real EEL2 code of the JSFX UI with stub
// host functions and records every drawing call as JSON lines, so gfx_preview.py can
// replay them into a PNG. No REAPER needed.
//   args: <flag> <file> pairs.  flag 1 = common functions, 0 = compile+run,
//         10 = compile+run, then write the draw log to <file>.log and clear it.
//   env:  GFX_IMGS = text file with "slot width height" per line (gfx_getimgdim)
//         STREAM_MODE / STREAM_FILE as in eel_run.c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdarg.h>
#include "ns-eel.h"
#include "ns-eel-int.h"
static NSEEL_VMCTX VM; static FILE *SF; static int SMODE;
#define P_ INT_PTR np, EEL_F **p
#define FN(n) static EEL_F NSEEL_CGEN_CALL n(void *o, P_)
FN(stub){ return 0; }
FN(f_time){ return 1000.0; }
FN(f_dbg){ printf("%.9g\n",(double)*p[0]); return 0; }
FN(f_dbg2){ printf("[%.9g] %.9g\n",(double)*p[0],(double)*p[1]); return 0; }
FN(f_avail){ if(!SMODE){ long c=ftell(SF); fseek(SF,0,2); long e=ftell(SF); fseek(SF,c,0); return (EEL_F)((e-c)/4);} return -1; }
FN(f_var){ float f; if(SMODE){ f=(float)*p[1]; fwrite(&f,4,1,SF);} else { if(fread(&f,4,1,SF)==1) *p[1]=f; else *p[1]=0; } return 0; }
FN(f_mem){ unsigned off=(unsigned)(*p[1]+0.0001); long n=(long)(*p[2]+0.0001); float f;
  for(long i=0;i<n;i++){ EEL_F *r=NSEEL_VM_getramptr(VM,off+i,NULL); if(!r) continue;
    if(SMODE){ f=(float)*r; fwrite(&f,4,1,SF);} else { if(fread(&f,4,1,SF)==1) *r=f; else *r=0; } } return n; }

// ---- strings -------------------------------------------------------------------
#define MAXS 8192
#define SLEN 1024
static char *S[MAXS]; static char *SNAME[MAXS]; static int NS=1;
static int newstr(const char *t,const char *name){ if(NS>=MAXS) return 0; S[NS]=calloc(SLEN,1); strncpy(S[NS],t,SLEN-1);
  SNAME[NS]=name?strdup(name):NULL; return NS++; }
static EEL_F onstr(void *c, struct eelStringSegmentRec *l){
  int n=nseel_stringsegments_tobuf(NULL,0,l); char *b=calloc(n+1,1); nseel_stringsegments_tobuf(b,n,l); int id=newstr(b,NULL); free(b); return id; }
static EEL_F onnamed(void *c, const char *name){ for(int i=1;i<NS;i++) if(SNAME[i]&&!strcmp(SNAME[i],name)) return i; return newstr("",name); }
static const char *gs(EEL_F v){ int i=(int)(v+0.5); return (i>0&&i<NS)?S[i]:""; }
static char *ms(EEL_F v){ int i=(int)(v+0.5); return (i>0&&i<NS)?S[i]:NULL; }
FN(f_strcpy){ char *d=ms(*p[0]); if(d){ strncpy(d,gs(*p[1]),SLEN-1); d[SLEN-1]=0;} return *p[0]; }
FN(f_strcpy_from){ char *d=ms(*p[0]); const char*s=gs(*p[1]); int off=(int)*p[2]; if(off<0||off>(int)strlen(s)) off=strlen(s); if(d) strncpy(d,s+off,SLEN-1); return *p[0]; }
FN(f_strlen){ return (EEL_F)strlen(gs(*p[0])); }
FN(f_str_getchar){ const char*s=gs(*p[0]); int i=(int)*p[1]; return (i>=0&&i<(int)strlen(s))?(unsigned char)s[i]:0; }
FN(f_str_setchar){ char*d=ms(*p[0]); int i=(int)*p[1]; if(d&&i>=0&&i<SLEN-1){ d[i]=(char)(int)*p[2]; } return *p[0]; }
static void fmt(char *out,int outsz,const char *f,EEL_F **p,int np,int first){
  int ai=first; char *o=out; char *end=out+outsz-1;
  while(*f&&o<end){ if(*f!='%'){ *o++=*f++; continue; }
    char spec[32]; int k=0; spec[k++]=*f++; if(*f=='%'){ *o++='%'; f++; continue; }
    while(*f&&strchr("-+ #0123456789.",*f)&&k<28) spec[k++]=*f++;
    char c=*f?*f++:'d'; spec[k++]=c; spec[k]=0; double v=ai<np?*p[ai]:0; ai++;
    char tmp[256];
    if(c=='s') snprintf(tmp,sizeof tmp,spec,gs(v));
    else if(c=='d'||c=='i'||c=='c'||c=='x'||c=='X'){ spec[k-1]=(c=='c')?'c':c; snprintf(tmp,sizeof tmp,spec,(int)v); }
    else snprintf(tmp,sizeof tmp,spec,v);
    for(char*t=tmp;*t&&o<end;) *o++=*t++; }
  *o=0; }
FN(f_sprintf){ char *d=ms(*p[0]); if(d) fmt(d,SLEN,gs(*p[1]),p,np,2); return *p[0]; }

// ---- gfx recorder ----------------------------------------------------------------
static EEL_F *gx,*gy,*gw,*gh; static double cr=1,cg=1,cb=1,ca=1;
static int fidx=1,fsize=12; static char fname[64]="Arial"; static int fflags=0;
static char *LOGB=NULL; static size_t LOGN=0,LOGC=0;
static void lw(const char *fmtstr,...){ char t[2048]; va_list ap; va_start(ap,fmtstr); int n=vsnprintf(t,sizeof t,fmtstr,ap); va_end(ap);
  if(LOGN+n+2>LOGC){ LOGC=(LOGC+n+2)*2; LOGB=realloc(LOGB,LOGC);} memcpy(LOGB+LOGN,t,n); LOGN+=n; LOGB[LOGN]=0; }
#include <stdarg.h>
#define COL "\"c\":[%.4f,%.4f,%.4f,%.4f]"
FN(g_set){ cr=*p[0]; cg=*p[1]; cb=*p[2]; ca=np>3?*p[3]:1; return 0; }
FN(g_rect){ lw("{\"o\":\"rect\",\"a\":[%.3f,%.3f,%.3f,%.3f,%d]," COL "}\n",*p[0],*p[1],*p[2],*p[3],np>4?(int)*p[4]:1,cr,cg,cb,ca); return 0; }
FN(g_line){ lw("{\"o\":\"line\",\"a\":[%.3f,%.3f,%.3f,%.3f]," COL "}\n",*p[0],*p[1],*p[2],*p[3],cr,cg,cb,ca); return 0; }
FN(g_circle){ lw("{\"o\":\"circle\",\"a\":[%.3f,%.3f,%.3f,%d]," COL "}\n",*p[0],*p[1],*p[2],np>3?(int)*p[3]:0,cr,cg,cb,ca); return 0; }
FN(g_roundrect){ lw("{\"o\":\"roundrect\",\"a\":[%.3f,%.3f,%.3f,%.3f,%.3f]," COL "}\n",*p[0],*p[1],*p[2],*p[3],*p[4],cr,cg,cb,ca); return 0; }
FN(g_arc){ lw("{\"o\":\"arc\",\"a\":[%.3f,%.3f,%.3f,%.4f,%.4f]," COL "}\n",*p[0],*p[1],*p[2],*p[3],*p[4],cr,cg,cb,ca); return 0; }
FN(g_triangle){ lw("{\"o\":\"poly\",\"a\":["); for(int i=0;i<np;i++) lw(i?",%.3f":"%.3f",*p[i]); lw("]," COL "}\n",cr,cg,cb,ca); return 0; }
FN(g_blit){ lw("{\"o\":\"blit\",\"a\":["); for(int i=0;i<np;i++) lw(i?",%.3f":"%.3f",*p[i]); lw("]," COL "}\n",cr,cg,cb,ca); return 0; }
FN(g_setfont){ fidx=(int)*p[0]; if(np>1) strncpy(fname,gs(*p[1]),63); if(np>2) fsize=(int)*p[2]; if(np>3) fflags=(int)*p[3]; return 0; }
static double adv(const char*s){ int mono=strstr(fname,"Courier")!=NULL; return strlen(s)*fsize*(mono?0.6:0.52); }
static void jstr(const char*s){ lw("\""); for(;*s;s++){ if(*s=='"'||*s=='\\') lw("\\%c",*s); else if((unsigned char)*s<32) lw(" "); else lw("%c",*s); } lw("\""); }
static void drawtext(const char *s){
  lw("{\"o\":\"str\",\"x\":%.2f,\"y\":%.2f,\"size\":%d,\"mono\":%d,\"flags\":%d,\"s\":",*gx,*gy,fsize,strstr(fname,"Courier")?1:0,fflags); jstr(s); lw("," COL "}\n",cr,cg,cb,ca);
  *gx+=adv(s); }
FN(g_drawstr){ drawtext(gs(*p[0])); return 0; }
FN(g_printf){ char t[1024]; fmt(t,sizeof t,gs(*p[0]),p,np,1); drawtext(t); return 0; }
FN(g_measurestr){ const char*s=gs(*p[0]); *p[1]=adv(s); *p[2]=fsize*1.2; return 0; }
static int IMGW[256],IMGH[256];
FN(g_getimgdim){ int i=(int)*p[0]; *p[1]=(i>=0&&i<256)?IMGW[i]:0; *p[2]=(i>=0&&i<256)?IMGH[i]:0; return 0; }

static const char *names[]={"gfx_showmenu","gfx_loadimg","gfx_setimgdim","gfx_blurto","gfx_setpixel","gfx_getpixel","gfx_lineto","gfx_rectto",
"gfx_blitext","gfx_muladdrect","gfx_transformblit","gfx_deltablit","gfx_gradrect","gfx_drawchar","gfx_drawnumber","gfx_getchar","gfx_getdropfile",
"sliderchange","slider_automate","midirecv","midisend","file_open","file_close","file_riff","file_string",
"atomic_setifequal","atomic_set","atomic_get","atomic_add","atomic_exch","fft","ifft","fft_permute","fft_ipermute","memset","memcpy",NULL};
int main(int argc,char**argv){
  NSEEL_init();
  for(int i=0;names[i];i++) NSEEL_addfunc_varparm(names[i],0,NSEEL_PProc_THIS,&stub);
#define REG(n,m,f) NSEEL_addfunc_varparm(n,m,NSEEL_PProc_THIS,&f)
  REG("time_precise",0,f_time); REG("dbg",1,f_dbg); REG("dbg2",2,f_dbg2); REG("file_avail",1,f_avail); REG("file_var",2,f_var); REG("file_mem",3,f_mem);
  REG("strcpy",2,f_strcpy); REG("strcpy_from",3,f_strcpy_from); REG("strlen",1,f_strlen); REG("str_getchar",2,f_str_getchar); REG("str_setchar",3,f_str_setchar); REG("sprintf",2,f_sprintf);
  REG("gfx_set",3,g_set); REG("gfx_rect",4,g_rect); REG("gfx_line",4,g_line); REG("gfx_circle",3,g_circle); REG("gfx_roundrect",5,g_roundrect); REG("gfx_arc",5,g_arc);
  REG("gfx_triangle",6,g_triangle); REG("gfx_blit",11,g_blit); REG("gfx_setfont",1,g_setfont); REG("gfx_drawstr",1,g_drawstr); REG("gfx_printf",1,g_printf);
  REG("gfx_measurestr",3,g_measurestr); REG("gfx_getimgdim",3,g_getimgdim);
  VM=NSEEL_VM_alloc(); NSEEL_VM_setramsize(VM,22000000); NSEEL_VM_SetStringFunc(VM,onstr,onnamed);
  gx=NSEEL_VM_regvar(VM,"gfx_x"); gy=NSEEL_VM_regvar(VM,"gfx_y"); gw=NSEEL_VM_regvar(VM,"gfx_w"); gh=NSEEL_VM_regvar(VM,"gfx_h");
  const char*im=getenv("GFX_IMGS"); if(im){ FILE*f=fopen(im,"r"); int a,b,c; while(f&&fscanf(f,"%d %d %d",&a,&b,&c)==3) if(a>=0&&a<256){IMGW[a]=b;IMGH[a]=c;} if(f) fclose(f); }
  const char*sm=getenv("STREAM_MODE"); const char*sf=getenv("STREAM_FILE");
  if(sm&&sf){ SMODE=(sm[0]=='w'); SF=fopen(sf,SMODE?"wb":"rb"); if(!SF){printf("cannot open stream\n");return 2;} }
  int bad=0;
  for(int a=1;a<argc;a+=2){
    int flags=atoi(argv[a]); int dump=(flags==10); if(dump) flags=0;
    FILE*f=fopen(argv[a+1],"rb"); if(!f){printf("missing %s\n",argv[a+1]);return 2;}
    fseek(f,0,2); long n=ftell(f); fseek(f,0,0); char*b=calloc(n+1,1); fread(b,1,n,f); fclose(f);
    NSEEL_CODEHANDLE h=NSEEL_code_compile_ex(VM,b,0,flags); char*e=NSEEL_code_getcodeerror(VM);
    if(!h&&e){printf("FAIL %s: %s\n",argv[a+1],e);bad++;continue;}
    if(!(flags&1)) NSEEL_code_execute(h);
    if(dump){ char path[1024]; snprintf(path,sizeof path,"%s.log",argv[a+1]); FILE*o=fopen(path,"w"); if(o){ if(LOGB) fputs(LOGB,o); fclose(o);} LOGN=0; if(LOGB) LOGB[0]=0; }
  }
  if(SF) fclose(SF);
  return bad;
}
void NSEEL_HOSTSTUB_EnterMutex(){} void NSEEL_HOSTSTUB_LeaveMutex(){}
