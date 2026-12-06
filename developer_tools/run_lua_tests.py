#!/usr/bin/env python3
"""Mock-REAPER test of the Drop Zone companion's routing logic (needs `pip install lupa`).
Simulates the JSFX answering the key-map request, then checks the created route tracks."""
import os, sys
try:
    from lupa import LuaRuntime
except ImportError:
    print("lupa not installed (pip install lupa): Lua test skipped"); sys.exit(0)
PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(PKG, "BeatSushi_Drop_Zone.lua"), encoding="utf-8").read()

MOCK = r'''
local M = {}
local gmem = {}
local tracks = {}
local deferred = nil
local log = {}
M.gmem = gmem; M.tracks = tracks; M.log = log; M.t=0; M.now=function() return M.t end
local function new_track(name) local t={name=name or '',ext={},sends={},nchan=2,mainsend=1,guid='{T'..(#tracks+1)..'}',fx={}} tracks[#tracks+1]=t return t end
M.new_track = new_track
M.keys_reply = nil          -- when set: emulate the JSFX answering a key-map request
reaper = {
  gmem_attach=function() end,
  gmem_read=function(i) return gmem[i] or 0 end,
  gmem_write=function(i,v)
    gmem[i]=v
    if i==3130 and M.keys_reply then
      for k=0,31 do gmem[3135+k]=M.keys_reply[k+1] or -1 end
      gmem[3132]=v
    end
  end,
  defer=function(f) deferred=f end, atexit=function() end,
  time_precise=function() return M.now() end,
  ShowConsoleMsg=function(s) log[#log+1]=s end,
  MB=function(msg,title,t) log[#log+1]='MB:'..tostring(title); return 1 end,
  CountTracks=function() return #tracks end,
  GetTrack=function(_,i) return tracks[i+1] end,
  GetSelectedTrack=function() return tracks[1] end,
  TrackFX_GetCount=function(tr) return #tr.fx end,
  TrackFX_GetNamedConfigParm=function(tr,fx,key) return true,'JS: BeatSushi/BeatSushi' end,
  TrackFX_GetFXName=function() return true,'JS: BeatSushi' end,
  TrackFX_GetParam=function(tr,fx,p) if p==11 then return tr.fx[fx+1].token elseif p==0 then return tr.fx[fx+1].count else return 0 end end,
  TrackFX_SetParam=function(tr,fx,p,v) tr.fx[fx+1].set=tr.fx[fx+1].set or {} tr.fx[fx+1].set[p]=v end,
  TrackFX_GetFXGUID=function(tr,fx) return '{FX1}' end,
  GetTrackGUID=function(tr) return tr.guid end,
  GetTrackName=function(tr) return true,tr.name end,
  GetMediaTrackInfo_Value=function(tr,k) if k=='IP_TRACKNUMBER' then for i,t in ipairs(tracks) do if t==tr then return i end end elseif k=='I_FOLDERDEPTH' then return 0 end return 0 end,
  SetMediaTrackInfo_Value=function(tr,k,v) if k=='I_NCHAN' then tr.nchan=v elseif k=='B_MAINSEND' then tr.mainsend=v end end,
  GetSetMediaTrackInfo_String=function(tr,k,v,set)
    if k=='P_NAME' then if set then tr.name=v end return true,tr.name end
    if set then tr.ext[k]=v return true,v end
    return tr.ext[k]~=nil, tr.ext[k] or '' end,
  InsertTrackAtIndex=function(i) local t={name='',ext={},sends={},nchan=2,guid='{N'..(#tracks+1)..'}',fx={}} table.insert(tracks,i+1,t) end,
  GetTrackNumSends=function(tr) return #tr.sends end,
  GetTrackSendInfo_Value=function(tr,cat,i,k) local s=tr.sends[i+1] if k=='I_SRCCHAN' then return s.src elseif k=='P_DESTTRACK' then return s.dest end return 0 end,
  CreateTrackSend=function(src,dest) src.sends[#src.sends+1]={dest=dest,src=0} return #src.sends-1 end,
  SetTrackSendInfo_Value=function(tr,cat,i,k,v) if k=='I_SRCCHAN' then tr.sends[i+1].src=v end end,
  PreventUIRefresh=function() end, TrackList_AdjustWindows=function() end, UpdateArrange=function() end,
  Undo_BeginBlock=function() end, Undo_EndBlock=function() end,
  GetPlayState=function() return 0 end, GetPlayStateEx=function() return 0 end,
}
gfx = {mouse_x=0,mouse_y=0,mouse_cap=0,w=615,h=312,init=function() end,setfont=function() end,set=function() end,rect=function() end,
  drawstr=function() end,getchar=function() return 0 end,update=function() end,measurestr=function() return 10,10 end,
  roundrect=function() end,line=function() end,circle=function() end,triangle=function() end,blit=function() end,
  getdropfile=function() return false end,x=0,y=0}
M.step = function(n) for i=1,n do local f=deferred deferred=nil if f then f() end end end
return M
'''
lua = LuaRuntime(unpack_returned_tuples=True)
M = lua.execute(MOCK)
lua.execute("function __run(src) local f,e=load(src,'dropzone') if not f then error(e) end f() end")
lua.globals().__run(src)

total = failed = 0
def check(desc, cond):
    global total, failed
    total += 1
    if not cond: failed += 1
    print("  %s %s" % ("PASS" if cond else "FAIL", desc))

def mk(count, keys, token=7):
    lua.execute("local M=...; for i=#M.tracks,1,-1 do table.remove(M.tracks,i) end", M)
    t = M.new_track("Drums")
    t.fx = lua.table_from([lua.table_from({"token": token, "count": count})])
    M.keys_reply = lua.table_from(keys) if keys is not None else None
    for k in list(M.gmem.keys()): M.gmem[k] = None
    return t

def names():
    return [str(M.tracks[i + 1].name) for i in range(len(M.tracks))]

print("== Lua companion: routes follow the compact key mapping ==")
M.gmem[3120] = 0
mk(8, [60, -1, 62, 64, -1, -1, 65, 67])   # slots 2, 5, 6 skipped
M.gmem[3123] = 7; M.gmem[3122] = 2; M.gmem[3120] = 1   # JSFX asks for MAKE ROUTES
M.step(4)
n = names()
check("8 route tracks were created next to the source", len(n) == 9)
check("route 01 named for its key (C4)", n[1] == "BeatSushi 01 - C4")
check("skipped slice 02 has no key", n[2] == "BeatSushi 02 - skipped")
check("route 03 follows the compacted mapping (D4, not E4)", n[3] == "BeatSushi 03 - D4")
check("route 08 -> G4", n[8] == "BeatSushi 08 - G4")
check("route 04 -> E4", n[4] == "BeatSushi 04 - E4")
t = M.tracks[1]
check("source set to 64 channels, master send off", t.nchan == 64 and t.mainsend == 0)
check("each route carries its slice tag", all(str(M.tracks[i + 1].ext["P_EXT:BS_SLICE"]) == str(i) for i in range(1, 9)))
check("output channel of slice 3 = 4/5", M.tracks[1].sends[3].src == 4)

print("== Lua companion: re-running refreshes only auto-generated names ==")
M.tracks[4].name = "My snare"                      # user renamed route 03: must be kept
M.keys_reply = lua.table_from([60, 62, 64, 65, 67, 69, 71, 72])
M.gmem[3123] = 7; M.gmem[3122] = 2; M.gmem[3120] = 2
M.step(4)
n = names()
print("   ", n)
check("auto-named route 02 now has its key (D4)", n[2] == "BeatSushi 02 - D4")
check("custom name kept", n[3] == "My snare" or n[4] == "My snare")
check("no duplicate tracks created", len(n) == 9)

print("== Lua companion: JSFX window not answering -> fallback, no hang ==")
mk(3, None)
M.gmem[3123] = 7; M.gmem[3122] = 2; M.gmem[3120] = 3
M.step(1)
check("waits for the reply without blocking", len(names()) == 1)
M.t = M.t + 1.7
M.step(3)
n = names()
print("   ", n)
check("falls back to the unskipped mapping after the timeout", len(n) == 4 and n[1] == "BeatSushi 01 - C4" and n[3] == "BeatSushi 03 - E4")
print("\n%d checks, %d failed" % (total, failed))
sys.exit(1 if failed else 0)
