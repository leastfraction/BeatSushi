-- BeatSushi v4.6.1 companion: WAV drop/browse + embedded-audio WAV/SFZ
-- export + independent stereo output routing. Native REAPER Lua only.
-- The JSFX editor must remain open while loading or exporting (the @gfx thread
-- handles file import and transfers the saved sample in small shared-memory chunks).

local SHARED_NAME = 'BeatSushiBridge'
local message = 'Select a BeatSushi track, then drop or browse a WAV.'
local filename = ''
local press_last = false
local active_job = nil
local CHUNK = 32768

reaper.gmem_attach(SHARED_NAME)
gfx.init('BeatSushi v4.6.1 - Companion', 615, 312)
gfx.setfont(1, 'Arial', 19)
local last_browse_seq = math.floor(reaper.gmem_read(2100))
local last_command_seq = math.floor(reaper.gmem_read(3120))
local EXPORT_IDLE_TIMEOUT = 20 -- seconds without JSFX progress (was: 60 s total)

local function w(idx, value) reaper.gmem_write(idx, value) end
local function r(idx) return reaper.gmem_read(idx) or 0 end
local function basename(path)
  return (path:gsub('\\', '/'):match('([^/]+)$') or path)
end
local function dirname(path)
  return (path:gsub('\\', '/'):match('^(.*)/[^/]*$') or '.')
end
local function remove_extension(path)
  return (path:gsub('%.[^%.\\/]+$', ''))
end
local function midi_name(note)
  local names = {'C','C#','D','D#','E','F','F#','G','G#','A','A#','B'}
  local oct = math.floor(note/12)-1
  return names[note%12+1] .. oct
end
local function safe_name(s)
  return (s:gsub('[^%w%-%_]', '_'))
end

-- The JSFX publishes a fresh, unsaved instance token in slider12 (0-based 11).
-- Every bridge operation includes that token: no cross-instance broadcasting.
local function fx_token(tr,fx)
  return math.floor((reaper.TrackFX_GetParam(tr,fx,11) or 0)+0.5)
end

-- Match the underlying FX identity, not a user-editable display name.
local function is_beatsushi(tr, fx)
  local function matches(name)
    return type(name)=='string' and name:lower():gsub('[^%w]', ''):find('beatsushi',1,true)~=nil
  end
  if reaper.TrackFX_GetNamedConfigParm then
    for _, key in ipairs({'fx_ident', 'original_name'}) do
      local ok, name = reaper.TrackFX_GetNamedConfigParm(tr, fx, key)
      if ok and matches(name) then return true end
    end
  end
  -- Fallback when stable identifiers are unavailable: the display name.
  local ok, name = reaper.TrackFX_GetFXName(tr, fx, '')
  return ok and matches(name)
end

local function find_by_token(token)
  if not token or token<=0 then return nil,nil,'No active BeatSushi target instance.' end
  for t=0,reaper.CountTracks(0)-1 do
    local tr=reaper.GetTrack(0,t)
    for fx=0,reaper.TrackFX_GetCount(tr)-1 do
      if is_beatsushi(tr,fx) and fx_token(tr,fx)==token then
        return tr,fx
      end
    end
  end
  return nil,nil,'Could not find the requested BeatSushi FX. Open its FX window.'
end

local function find_selected_source()
  local tr=reaper.GetSelectedTrack(0,0)
  if not tr then return nil,nil,'Select the track containing the target BeatSushi.' end
  local match=nil
  for fx=0,reaper.TrackFX_GetCount(tr)-1 do
    if is_beatsushi(tr,fx) then
      if match~=nil then
        return nil,nil,'This track has multiple BeatSushi instances. Use a button inside the intended JSFX.'
      end
      match=fx
    end
  end
  if match==nil then return nil,nil,'The selected track has no BeatSushi sampler.' end
  if fx_token(tr,match)<=0 then
    return nil,nil,'Open the BeatSushi FX window to register its instance ID.'
  end
  return tr,match
end

local function resolve_target(token)
  local tr,fx,err
  if token and token>0 then tr,fx,err=find_by_token(token)
  else tr,fx,err=find_selected_source() end
  if not tr then return nil,nil,nil,err end
  return tr,fx,fx_token(tr,fx)
end

local function send_path(path, forced_token)
  if not path or path=='' then return end
  if active_job then message='Finish exporting/rendering before loading audio.'; return end
  if not path:lower():match('%.wav$') then
    message='Choose a WAV file; other formats are planned for a later update.'; return
  end
  if #path>2048 then message='Path exceeds the 2048-byte bridge limit.'; return end
  local _,_,token,err=resolve_target(forced_token)
  if not token then message=err;reaper.MB(err,'BeatSushi target',0);return end
  w(2055,token)    -- target BEFORE the sequence notification
  w(2,#path)
  for i=1,#path do w(2+i,path:byte(i)) end
  w(0,math.floor(r(0))+1)
  filename=basename(path)
  message='Load request sent: '..filename..' -> instance '..token
end

local function browse(forced_token)
  if active_job then message='Export in progress.';return end
  local _,_,token,err=resolve_target(forced_token)
  if not token then message=err;reaper.MB(err,'BeatSushi target',0);return end
  local ok,path=reaper.GetUserFileNameForRead('','Select breakbeat WAV','.wav')
  if ok then send_path(path,token) end
end

-- Identify previously created routing tracks by their durable project tags
-- (or, failing that, by the automatic name pattern on the matching send).
-- A renamed tagged route is still recognized.
local function receiver_for_slice(src, source_guid, slice_index)
  local expected_name = ('BeatSushi %02d -'):format(slice_index+1)
  for send=0,reaper.GetTrackNumSends(src,0)-1 do
    if math.floor(reaper.GetTrackSendInfo_Value(src,0,send,'I_SRCCHAN')+0.5)==slice_index*2 then
      local dest=reaper.GetTrackSendInfo_Value(src,0,send,'P_DESTTRACK')
      if dest then
        local _, tagged_source = reaper.GetSetMediaTrackInfo_String(dest,'P_EXT:BS_SOURCE_GUID','',false)
        local _, tagged_slot = reaper.GetSetMediaTrackInfo_String(dest,'P_EXT:BS_SLICE','',false)
        local _, name = reaper.GetTrackName(dest,'')
        if (tagged_source==source_guid and tonumber(tagged_slot)==slice_index+1)
          or (name and name:sub(1,#expected_name)==expected_name) then
          return dest
        end
      end
    end
  end
  return nil
end

-- Route names follow the keyboard mapping: skipped slices have no key, so the
-- remaining ones are packed onto consecutive white keys. The JSFX publishes
-- that mapping on request (gmem 3130-3135+: seq / token / reply / keys), so the
-- companion never has to re-derive it.
local KEYMAP_TIMEOUT = 1.5 -- seconds to wait for the JSFX window to answer
local pending_routes = nil

local function default_key(i)
  return 60+12*math.floor(i/7)+({0,2,4,5,7,9,11})[i%7+1]
end

local function route_name(i, key)
  if key and key>=0 then return ('BeatSushi %02d - %s'):format(i+1,midi_name(key)) end
  return ('BeatSushi %02d - skipped'):format(i+1)
end

local function build_routes(forced_token, keys)
  if active_job then message='Finish export before routing.'; return end
  local src, fx, _, err=resolve_target(forced_token)
  if not src then message=err;reaper.MB(err,'BeatSushi routing',0);return end
  local count=math.floor((reaper.TrackFX_GetParam(src,fx,0) or 8)+0.5)
  count=math.max(1,math.min(32,count))
  local src_guid=reaper.GetTrackGUID(src)
  local existing=0
  for i=0,count-1 do
    if receiver_for_slice(src,src_guid,i) then existing=existing+1 end
  end
  local reply=reaper.MB(('Set 64 channels on the source and ensure %d separate stereo output routes?\n\nExisting matching routes: %d. New routes required: %d.\n\nSource master send will be disabled.'):format(count,existing,count-existing),
    'BeatSushi multichannel routing',1)
  if reply~=1 then return end
  reaper.Undo_BeginBlock()
  reaper.PreventUIRefresh(1)
  reaper.SetMediaTrackInfo_Value(src,'I_NCHAN',64)
  reaper.SetMediaTrackInfo_Value(src,'B_MAINSEND',0)
  reaper.TrackFX_SetParam(src,fx,5,1)
  local created=0
  for i=0,count-1 do
    local key=keys and keys[i+1] or default_key(i)
    local recv=receiver_for_slice(src,src_guid,i)
    if not recv then
      -- Avoid accidentally nesting receivers inside a source folder parent.
      -- For other tracks, keep new output receivers adjacent to the source.
      local src_num=math.floor(reaper.GetMediaTrackInfo_Value(src,'IP_TRACKNUMBER'))
      local src_is_folder=reaper.GetMediaTrackInfo_Value(src,'I_FOLDERDEPTH')>0
      local insert_index=src_is_folder and reaper.CountTracks(0) or src_num+created
      reaper.InsertTrackAtIndex(insert_index,true)
      recv=reaper.GetTrack(0,insert_index)
      reaper.GetSetMediaTrackInfo_String(recv,'P_NAME',route_name(i,key),true)
      local send=reaper.CreateTrackSend(src,recv)
      reaper.SetTrackSendInfo_Value(src,0,send,'I_SRCCHAN',i*2)
      reaper.SetTrackSendInfo_Value(src,0,send,'I_DSTCHAN',0)
      reaper.SetTrackSendInfo_Value(src,0,send,'I_SENDMODE',3)
      reaper.SetTrackSendInfo_Value(src,0,send,'I_MIDIFLAGS',31)
      created=created+1
    else
      -- Refresh only names this script generated; never touch custom names.
      local _, name=reaper.GetTrackName(recv,'')
      local prefix=('BeatSushi %02d -'):format(i+1)
      if name and name:sub(1,#prefix)==prefix then
        reaper.GetSetMediaTrackInfo_String(recv,'P_NAME',route_name(i,key),true)
      end
    end
    reaper.GetSetMediaTrackInfo_String(recv,'P_EXT:BS_SOURCE_GUID',src_guid,true)
    reaper.GetSetMediaTrackInfo_String(recv,'P_EXT:BS_SLICE',tostring(i+1),true)
  end
  reaper.PreventUIRefresh(-1)
  reaper.TrackList_AdjustWindows(false)
  reaper.UpdateArrange()
  reaper.Undo_EndBlock(('BeatSushi: ensure %d stereo output routes'):format(count),-1)
  message=('Routes ready: %d existing, %d created; MULTI output enabled.'):format(count-created,created)
  if not keys then message=message..' (JSFX window did not answer: names assume no skipped slices.)' end
end

-- Ask the JSFX for the current key mapping, then build the routes from the
-- main loop (poll_routes) once it answers. No blocking wait.
local function make_routes(forced_token)
  if active_job then message='Finish export before routing.'; return end
  if pending_routes then return end
  local _,_,token,err=resolve_target(forced_token)
  if not token then message=err;reaper.MB(err,'BeatSushi routing',0);return end
  local seq=math.floor(r(3130))+1
  w(3131,token)
  w(3130,seq)
  pending_routes={forced=forced_token,seq=seq,t0=reaper.time_precise()}
  message='Reading key mapping from the BeatSushi window...'
end

local function poll_routes()
  if not pending_routes then return end
  local job=pending_routes
  local keys=nil
  if math.floor(r(3132))==job.seq then
    keys={}
    for i=0,31 do keys[i+1]=math.floor(r(3135+i)) end
  elseif reaper.time_precise()-job.t0<KEYMAP_TIMEOUT then
    return
  end
  pending_routes=nil
  build_routes(job.forced,keys)
end

-- WAV: interoperable signed 24-bit PCM, 44-byte standard RIFF header.
local function wav_header(rate, nch, frames)
  local bytes = frames*nch*3
  assert(bytes < 0xFFFFFFFF-36,'WAV exceeds classic RIFF 4GB limit')
  return string.pack('<c4I4c4c4I4I2I2I4I4I2I2c4I4',
    'RIFF',36+bytes,'WAVE','fmt ',16,1,nch,rate,rate*nch*3,nch*3,24,'data',bytes)
end
local function to24(job, value)
  if value>1 or value<-1 then
    job.clipped=job.clipped+1
    value=math.max(-1,math.min(1,value))
  end
  return math.floor(value*8388607 + 0.5)
end

-- reaper.GetUserFileName() only exists in recent REAPER builds (7.7x changelog).
-- Fall back to js_ReaScriptAPI's save dialog, or fail with a clear message
-- instead of a nil-call error that would kill the whole defer loop.
local function choose_sfz_path()
  if reaper.GetUserFileName then
    return reaper.GetUserFileName(0, 'Save BeatSushi SFZ (and slices)', '.sfz',
      'SFZ instruments|*.sfz|All files|*.*')
  elseif reaper.JS_Dialog_BrowseForSaveFile then
    local rv, fn = reaper.JS_Dialog_BrowseForSaveFile('Save BeatSushi SFZ (and slices)',
      '', 'BeatSushi.sfz', 'SFZ instruments (*.sfz)\0*.sfz\0All files\0*.*\0\0')
    return rv == 1, fn
  end
  reaper.MB('This REAPER version has no save-file dialog API.\nUpdate REAPER or install js_ReaScriptAPI (ReaPack).',
    'BeatSushi export', 0)
  return false, nil
end

local function release_jsfx(job)
  if job and not job.released then w(3105, job.request_seq); job.released = true end
end

local function close_job(ok, msg)
  local job=active_job
  if job and job.file then pcall(function() job.file:close() end);job.file=nil end
  if not ok and job and job.timeline and job.render_path then
    -- Do not retain a partial WAV if playback starts during the operation.
    pcall(os.remove,job.render_path)
  end
  release_jsfx(job) -- unlock JSFX snapshot (idempotent)
  active_job=nil
  message=msg or (ok and 'Export completed.' or 'Export stopped.')
  if not ok and job then reaper.ShowConsoleMsg('BeatSushi export: '..message..'\n') end
end

local function start_export(force_mode,forced_token)
  if active_job then message='Export is already running.'; return end
  local _,_,token,err=resolve_target(forced_token)
  if not token then message=err;reaper.MB(err,'BeatSushi export',0);return end
  local mode=force_mode
  if not mode then
    local choice=reaper.MB('YES: Uncolored 24-bit WAVs (reverse only), gain/pan/pitch and playback mode in SFZ.\n\nNO: WAVs with reverse, pitch, gain and pan baked.\n\nPer-slice playback fades and global output effects are NEVER baked.\n\nCancel: abort.', 'BeatSushi: choose export mode', 3)
    mode = choice==6 and 'sfz' or choice==7 and 'baked' or nil
  end
  if not mode then return end
  local ok, sfzpath = choose_sfz_path()
  if not ok or not sfzpath or sfzpath=='' then return end
  if not sfzpath:lower():match('%.sfz$') then sfzpath=sfzpath..'.sfz' end
  local base=basename(remove_extension(sfzpath))
  base=safe_name(base)
  local foldername=base..'_Samples'
  local folder=dirname(sfzpath)..'/'..foldername
  -- API doc: 'positive value on success, 0 on failure'. Whether an already
  -- existing folder counts as failure is undocumented, so verify by probing.
  reaper.RecursiveCreateDirectory(folder,0)
  local probe=io.open(folder..'/.bs_write_test','wb')
  if not probe then message='Could not create/write sample folder: '..folder;return end
  probe:close(); os.remove(folder..'/.bs_write_test')
  local seq=math.floor(r(3100))+1
  active_job={
    stage='metadata',mode=mode,request_seq=seq,token=token,
    sfzpath=sfzpath,folder=folder,foldername=foldername,
    created=reaper.time_precise(),last_progress=reaper.time_precise(),parts={},audio_cursor=0,clipped=0,
    next_chunk_seq=math.floor(r(3440))+1,
    sfz_lines={'// BeatSushi v4.6.1 export (skipped slices excluded)','// White keys from MIDI 60; per-region One-Shot or Gate playback',''},
  }
  w(3106,token)
  w(3100,seq)
  message='Waiting for JSFX sample snapshot... keep JSFX window open.'
end

-- Source cache is a concatenated float32 byte string; supports random access
-- for pitch-resampled stereo exports without keeping millions of Lua numbers.
local function float_at(job, frame, ch)
  local pos=(frame*job.nch+ch)*4+1
  local v=string.unpack('<f',job.audio,pos)
  return v
end

-- Timeline rendering uses the same protected sample snapshot and shared
-- audio transport as SFZ export, but writes ONE WAV and adds it as a media item.
-- Paused/record-paused also count as active; allow only fully stopped (0).
local function timeline_transport_stopped()
  local state
  if reaper.GetPlayStateEx then state=reaper.GetPlayStateEx(0)
  else state=reaper.GetPlayState() end
  return state==0
end
-- The target is the FX instance under the user's right click, never the
-- selected track. Only the chosen slice is rendered.
local function start_timeline_request(slot, baked, forced_token)
  if not timeline_transport_stopped() then
    message='Stop REAPER playback or recording before rendering a slice.'
    return
  end
  if active_job then message='Complete the current export/render first.'; return end
  local tr,fx,token,err=resolve_target(forced_token)
  if not token then message=err or 'Target BeatSushi instance not found.'; return end
  local max_slices=math.max(1,math.min(32,math.floor((reaper.TrackFX_GetParam(tr,fx,0) or 8)+0.5)))
  if slot<0 or slot>=max_slices then message='Invalid slice selection.'; return end
  local seq=math.floor(r(3100))+1
  active_job={
    stage='metadata', timeline=true, target_slice=slot, baked=baked,
    request_seq=seq,token=token,track=tr,fx=fx,clipped=0,
    created=reaper.time_precise(),last_progress=reaper.time_precise(),
    parts={},audio_cursor=0,next_chunk_seq=math.floor(r(3440))+1,
  }
  w(3106,token)
  w(3100,seq)
  message=('Preparing slice %02d (%s) for timeline...'):format(slot+1,baked and 'processed' or 'raw')
end

local function timeline_folder()
  local dir
  if reaper.GetProjectPath then dir=reaper.GetProjectPath('') end
  if type(dir)~='string' or dir=='' then
    if reaper.GetProjectPathEx then dir=reaper.GetProjectPathEx(0,'') end
  end
  if type(dir)~='string' or dir=='' then dir=reaper.GetResourcePath() end
  local folder=dir:gsub('\\','/')..'/BeatSushi_Rendered_Slices'
  reaper.RecursiveCreateDirectory(folder,0)
  local probe=io.open(folder..'/.beatsushi_probe','wb')
  if not probe then error('Cannot write to render folder: '..folder) end
  probe:close();os.remove(folder..'/.beatsushi_probe')
  return folder
end

-- Durable track/FX identity prevents render tracks from colliding when
-- two BeatSushi instances are on the same REAPER track. A track reorder or
-- FX rename updates the label without changing the association.
local function render_fx_identity(source, fx)
  if reaper.TrackFX_GetFXGUID then
    local guid=reaper.TrackFX_GetFXGUID(source,fx)
    if type(guid)=='string' and guid~='' then return guid end
  end
  -- Older REAPER fallback: distinct on the same track but not relocation-safe.
  return ('fx_index_%d'):format(fx+1)
end

local function timeline_target_track(source,fx)
  local source_guid=reaper.GetTrackGUID(source)
  local fx_guid=render_fx_identity(source,fx)
  local track_number=math.floor(reaper.GetMediaTrackInfo_Value(source,'IP_TRACKNUMBER'))
  local desired_name=('BeatSushi (trk%d fx%d) Renders'):format(track_number,fx+1)
  local single_fx=true
  local beatsushi_count=0
  for candidate=0,reaper.TrackFX_GetCount(source)-1 do
    if is_beatsushi(source,candidate) then beatsushi_count=beatsushi_count+1 end
  end
  single_fx=beatsushi_count==1
  for t=0,reaper.CountTracks(0)-1 do
    local tr=reaper.GetTrack(0,t)
    local ok,tag_source=reaper.GetSetMediaTrackInfo_String(tr,'P_EXT:BEATSUSHI_RENDER_SOURCE','',false)
    local _,tag_fx=reaper.GetSetMediaTrackInfo_String(tr,'P_EXT:BEATSUSHI_RENDER_FX','',false)
    -- A render track tagged only with its source track (no FX tag) is reused
    -- only if that track has exactly one BeatSushi instance.
    if ok and tag_source==source_guid and
        (tag_fx==fx_guid or (tag_fx=='' and single_fx)) then
      reaper.GetSetMediaTrackInfo_String(tr,'P_NAME',desired_name,true)
      reaper.GetSetMediaTrackInfo_String(tr,'P_EXT:BEATSUSHI_RENDER_FX',fx_guid,true)
      return tr
    end
  end
  -- Put renders on a separate track so they never feed back into the sampler.
  local pos=track_number
  if reaper.GetMediaTrackInfo_Value(source,'I_FOLDERDEPTH')>0 then pos=reaper.CountTracks(0) end
  reaper.InsertTrackAtIndex(pos,true)
  local tr=reaper.GetTrack(0,pos)
  if not tr then error('Failed to create a timeline-render track') end
  reaper.GetSetMediaTrackInfo_String(tr,'P_NAME',desired_name,true)
  reaper.GetSetMediaTrackInfo_String(tr,'P_EXT:BEATSUSHI_RENDER_SOURCE',source_guid,true)
  reaper.GetSetMediaTrackInfo_String(tr,'P_EXT:BEATSUSHI_RENDER_FX',fx_guid,true)
  return tr
end

local function finalize_timeline(job)
  -- Guard against playback starting after the request or during file rendering.
  if not timeline_transport_stopped() then
    error('Timeline render cancelled: transport started before insertion.')
  end
  if job.file then job.file:close();job.file=nil end
  local source=reaper.PCM_Source_CreateFromFile(job.render_path)
  if not source then error('REAPER could not open the rendered WAV: '..job.render_path) end
  local ok,err=pcall(function()
    reaper.Undo_BeginBlock2(0)
    local track=timeline_target_track(job.track,job.fx)
    local item=reaper.AddMediaItemToTrack(track)
    if not item then error('Could not create the audio item') end
    local take=reaper.AddTakeToMediaItem(item)
    if not take then error('Could not create the item take') end
    if not reaper.SetMediaItemTake_Source(take,source) then
      error('Could not attach rendered WAV to the timeline item')
    end
    local insert_pos=reaper.GetCursorPosition()
    local item_length=job.out_frames/job.rate
    reaper.SetMediaItemInfo_Value(item,'D_POSITION',insert_pos)
    reaper.SetMediaItemInfo_Value(item,'D_LENGTH',item_length)
    reaper.SetMediaItemInfo_Value(item,'B_LOOPSRC',0)
    reaper.SetMediaItemSelected(item,true)
    reaper.UpdateItemInProject(item)
    -- Move REAPER's EDIT CURSOR after each successful insertion, so the
    -- next right-click render lands immediately after the previous item.
    -- moveview=true; seekplay=false (do not disrupt an active transport).
    local next_pos=insert_pos+item_length
    if reaper.SetEditCurPos2 then
      reaper.SetEditCurPos2(0,next_pos,true,false)
    else
      reaper.SetEditCurPos(next_pos,true,false)
    end
    reaper.UpdateArrange()
  end)
  reaper.Undo_EndBlock2(0,'BeatSushi: render slice '..(job.target_slice+1)..' to timeline',-1)
  if not ok then error(tostring(err)) end
  local warning=job.clipped>0 and (' (%d clipped samples)'):format(job.clipped) or ''
  close_job(true,('Added slice %02d to timeline%s: %s'):format(job.target_slice+1,warning,basename(job.render_path)))
end

local function prepare_timeline(job)
  local i=job.target_slice
  job.slice=i
  local first=math.floor(job.bound[i+1]*job.frames)
  local last=math.floor(job.bound[i+2]*job.frames)
  if last<=first then error('Selected slice has no source frames') end
  job.first=first;job.last=last;job.local_frames=last-first
  job.ratio=job.baked and (2^(job.pitch[i+1]/12)) or 1
  job.out_frames=math.max(1,math.ceil(job.local_frames/job.ratio))
  job.out_channels=job.baked and 2 or job.nch
  job.reversed=job.baked and (job.reverse[i+1]>0.5)
  job.cursor=0
  local gain=job.baked and job.gain[i+1] or 1
  local pan=job.baked and job.pan[i+1] or 0
  job.gain_l=gain*(pan>0 and 1-pan or 1)
  job.gain_r=gain*(pan<0 and 1+pan or 1)
  job.fade_in=(job.baked and job.fadein[i+1] or 0)*job.rate/1000
  job.fade_out=(job.baked and job.fadeout[i+1] or 0)*job.rate/1000
  if job.fade_in+job.fade_out>job.out_frames and job.fade_in+job.fade_out>0 then
    local scale=job.out_frames/(job.fade_in+job.fade_out)
    job.fade_in=job.fade_in*scale; job.fade_out=job.fade_out*scale
  end
  local folder=timeline_folder()
  local display_note=job.notes[i+1]>=0 and midi_name(job.notes[i+1]) or 'skipped'
  local base=('BeatSushi_Slice_%02d_%s_%s'):format(i+1,safe_name(display_note),job.baked and 'processed' or 'raw')
  local path
  for number=1,9999 do
    local candidate=folder..'/'..base..('_%04d.wav'):format(number)
    local existing=io.open(candidate,'rb')
    if existing then existing:close() else path=candidate;break end
  end
  if not path then error('Render folder contains too many matching files') end
  local f,err=io.open(path,'wb')
  if not f then error('Cannot create rendered WAV: '..tostring(err)) end
  job.render_path=path; job.file=f
  f:write(wav_header(job.rate,job.out_channels,job.out_frames))
  job.stage='render'
end

local function render_timeline_chunk(job)
  local out={}
  local nframes=math.min(4096,job.out_frames-job.cursor)
  for n=0,nframes-1 do
    local index=job.cursor+n
    local pos=math.min(job.local_frames-1,index*job.ratio)
    pos=job.reversed and (job.last-1-pos) or (job.first+pos)
    -- Use signed direction only to choose the source sample address. For
    -- backwards interpolated playback, floor/ceil interpolates correctly.
    local low=math.max(job.first,math.min(job.last-1,math.floor(pos)))
    local high=math.max(job.first,math.min(job.last-1,low+1))
    local fraction=pos-low
    local l0=float_at(job,low,0)
    local l1=float_at(job,high,0)
    local lv=l0+(l1-l0)*fraction
    local rv=lv
    if job.nch==2 then
      local r0=float_at(job,low,1)
      rv=r0+(float_at(job,high,1)-r0)*fraction
    end
    if job.baked then
      local env=1
      if job.fade_in>0 then env=math.min(env,math.max(0,math.min(1,index/job.fade_in))) end
      if job.fade_out>0 then env=math.min(env,math.max(0,math.min(1,(job.out_frames-1-index)/job.fade_out))) end
      lv=lv*job.gain_l*env
      rv=rv*job.gain_r*env
    end
    if job.out_channels==1 then
      out[#out+1]=string.pack('<i3',to24(job,lv))
    else
      out[#out+1]=string.pack('<i3i3',to24(job,lv),to24(job,rv))
    end
  end
  job.file:write(table.concat(out))
  job.cursor=job.cursor+nframes
  if job.cursor>=job.out_frames then finalize_timeline(job) end
end

local function start_next_slice(job)
  local i=job.slice
  while i<job.count and job.skip[i+1] do i=i+1 end
  job.slice=i
  if i >= job.count then
    local sfz,err=io.open(job.sfzpath,'wb')
    if not sfz then error('Could not create SFZ: '..tostring(err)) end
    sfz:write(table.concat(job.sfz_lines,'\n')..'\n')
    sfz:close()
    local clip=job.clipped>0 and (' | %d samples clipped'):format(job.clipped) or ''
    close_job(true,('Exported %d active slices + SFZ: %s%s'):format(job.active_count,basename(job.sfzpath),clip))
    return
  end
  local st=math.floor(job.bound[i+1]*job.frames)
  local en=math.floor(job.bound[i+2]*job.frames)
  if en<=st then error('Slice '..(i+1)..' has no audio frames.') end
  job.first=st
  job.last=en
  job.local_frames=en-st
  job.ratio=(job.mode=='baked') and 2^(job.pitch[i+1]/12) or 1
  job.out_frames=math.max(1,math.ceil(job.local_frames/job.ratio))
  job.out_channels=(job.mode=='baked') and 2 or job.nch
  job.reversed=job.reverse[i+1] and job.reverse[i+1]>0.5
  job.cursor=0
  -- per-slice constants hoisted out of the per-frame loop
  local g=job.gain[i+1]*10^(job.output_db/20)
  local pan=job.pan[i+1]
  job.gain_l=g*(pan>0 and 1-pan or 1)
  job.gain_r=g*(pan<0 and 1+pan or 1)
  local note=job.notes[i+1]
  local fname=('Slice_%02d_%s.wav'):format(i+1,safe_name(midi_name(note)))
  local path=job.folder..'/'..fname
  local f,err=io.open(path,'wb')
  if not f then error('Could not write '..path..': '..tostring(err)) end
  job.file=f
  f:write(wav_header(job.rate,job.out_channels,job.out_frames))
  local lines=job.sfz_lines
  lines[#lines+1]='<region>'
  lines[#lines+1]='sample='..job.foldername..'/'..fname
  lines[#lines+1]='key='..note
  lines[#lines+1]='pitch_keycenter='..note
  lines[#lines+1]='pitch_keytrack=0'
  if (job.gate[i+1] or 0)>0.5 then
    lines[#lines+1]='loop_mode=no_loop'
    lines[#lines+1]='ampeg_release=0.004'
  else
    lines[#lines+1]='loop_mode=one_shot'
  end
  if job.mode=='sfz' then
    local gain=job.gain[i+1]
    local vol = gain<=0 and -144 or (20*math.log(gain,10)+job.output_db)
    if vol>6 then
      lines[#lines+1]='// volume above +6 dB exceeds the SFZ v1 spec range; some players clamp it'
    end
    lines[#lines+1]=('volume=%.4f'):format(vol)
    lines[#lines+1]=('pan=%.3f'):format(job.pan[i+1]*100)
    lines[#lines+1]=('transpose=%d'):format(job.pitch[i+1])
  end
  lines[#lines+1]=''
  job.stage='render'
end

local function render_chunk(job)
  if job.timeline then return render_timeline_chunk(job) end
  local out={}
  local count=math.min(4096,job.out_frames-job.cursor)
  for n=0,count-1 do
    local srcpos=(job.cursor+n)*job.ratio
    local source=math.min(job.local_frames-1,srcpos)
    local srcframe=job.reversed and (job.last-1-source) or (job.first+source)
    local frame0=math.max(job.first,math.min(job.last-1,math.floor(srcframe)))
    local frame1=math.min(job.last-1,frame0+1)
    local f=srcframe-frame0
    local l = float_at(job,frame0,0)*(1-f)+float_at(job,frame1,0)*f
    local rr = (job.nch==2) and
      (float_at(job,frame0,1)*(1-f)+float_at(job,frame1,1)*f) or l
    if job.mode=='baked' then
      l=l*job.gain_l
      rr=rr*job.gain_r
      out[#out+1]=string.pack('<i3i3',to24(job,l),to24(job,rr))
    elseif job.nch==2 then
      out[#out+1]=string.pack('<i3i3',to24(job,l),to24(job,rr))
    else
      out[#out+1]=string.pack('<i3',to24(job,l))
    end
  end
  job.file:write(table.concat(out))
  job.cursor=job.cursor+count
  if job.cursor>=job.out_frames then
    job.file:close()
    job.file=nil
    job.slice=job.slice+1
    start_next_slice(job)
  end
end

local function pump_export()
  local job=active_job
  if not job then return end
  if job.timeline and not timeline_transport_stopped() then
    error('Timeline render cancelled: transport started. Stop playback and retry.')
  end
  if job.stage~='render' and reaper.time_precise()-job.last_progress>EXPORT_IDLE_TIMEOUT then
    error('Timed out waiting for JSFX. Keep its FX graphics window OPEN.')
  end
  if job.stage=='metadata' then
    if math.floor(r(3102))~=job.request_seq then return end
    if r(3104)~=1 then error('No sample in JSFX, or sample already being exported.') end
    job.slots=math.floor(r(3200)); job.nch=math.floor(r(3201))
    job.rate=math.floor(r(3202)); job.frames=math.floor(r(3203))
    job.count=math.floor(r(3204)); job.active_count=math.floor(r(3207)); job.output_db=r(3206)
    if not (job.slots>0 and job.slots<=3600000 and (job.nch==1 or job.nch==2)
        and job.rate>=1000 and job.frames>=2 and job.count>=1 and job.count<=32
        and job.slots==job.nch*job.frames) then
      error('The JSFX sample snapshot is invalid.')
    end
    job.bound={};job.gain={};job.pan={};job.pitch={};job.notes={};job.reverse={};job.gate={}
    job.fadein={}; job.fadeout={}; job.skip={}
    for i=0,job.count do job.bound[i+1]=r(3220+i) end
    for i=0,job.count-1 do
      job.gain[i+1]=r(3260+i);job.pan[i+1]=r(3300+i)
      job.pitch[i+1]=math.floor(r(3340+i));job.notes[i+1]=math.floor(r(3380+i))
      job.reverse[i+1]=r(37000+i)
      job.gate[i+1]=r(37100+i)
      job.fadein[i+1]=r(37200+i)
      job.fadeout[i+1]=r(37300+i)
      job.skip[i+1]=r(37400+i)>0.5
    end
    local count_active=0
    for i=1,job.count do
      if not job.skip[i] then
        if job.notes[i]<0 or job.notes[i]>127 then error('Invalid active-slice MIDI key map') end
        count_active=count_active+1
      end
    end
    if count_active==0 then error('No active slices to export') end
    job.active_count=count_active
    job.stage='request_chunk'
    job.last_progress=reaper.time_precise()
    message=('Export: transferring %.1f seconds of embedded audio...'):format(job.frames/job.rate)
  elseif job.stage=='request_chunk' then
    if job.audio_cursor>=job.slots then
      job.audio=table.concat(job.parts)
      job.parts=nil
      release_jsfx(job) -- JSFX no longer needs to stay locked while we render
      if job.timeline then
        prepare_timeline(job)
      else
        job.slice=0
        start_next_slice(job)
      end
      return
    end
    job.next_chunk_seq=job.next_chunk_seq+1
    w(3441,job.audio_cursor)
    w(3442,math.min(CHUNK,job.slots-job.audio_cursor))
    w(3443,0)
    w(3446,job.token)
    w(3440,job.next_chunk_seq) -- publish after request fields
    job.stage='await_chunk'
  elseif job.stage=='await_chunk' then
    if math.floor(r(3444))~=job.next_chunk_seq then return end
    local n=math.floor(r(3445))
    if n<=0 or n>CHUNK or job.audio_cursor+n>job.slots then error('Invalid audio chunk from JSFX.') end
    local temp={}
    for i=0,n-1 do temp[#temp+1]=string.pack('<f',r(3500+i)) end
    job.parts[#job.parts+1]=table.concat(temp)
    job.audio_cursor=job.audio_cursor+n
    job.last_progress=reaper.time_precise()
    job.stage='request_chunk'
    message=('Transferring sample: %d%%'):format(math.floor(job.audio_cursor/job.slots*100))
  elseif job.stage=='render' then
    render_chunk(job)
    if active_job then
      if job.timeline then
        message=('Rendering timeline slice %d: %d%%'):format(job.target_slice+1,math.floor(job.cursor/job.out_frames*100))
      else
        message=('Exporting slice %d / %d (%s)...'):format(job.slice+1,job.count,job.mode=='baked' and 'baked' or 'SFZ controls')
      end
    end
  end
end

local function draw_button(x,y,wid,label,enabled)
  gfx.set(enabled and 0.14 or 0.17,enabled and 0.37 or 0.23,enabled and 0.38 or 0.28)
  gfx.rect(x,y,wid,43,true)
  gfx.set(0.9,0.96,0.96)
  gfx.x,gfx.y=x+12,y+12
  gfx.drawstr(label)
end

local function draw()
  gfx.set(0.055,0.068,0.088);gfx.rect(0,0,gfx.w,gfx.h,true)
  gfx.setfont(1,'Arial',20)
  gfx.set(0.96,0.97,0.99);gfx.x,gfx.y=19,14
  gfx.drawstr('BEATSUSHI / CREATIVE SAMPLER v4.6.1')
  gfx.setfont(2,'Arial',12)
  gfx.set(0.58,0.75,0.72);gfx.x,gfx.y=20,48
  gfx.drawstr('Drop on JSFX waveform, or use this window (select target track).')
  draw_button(19,81,175,'BROWSE WAV',not active_job)
  draw_button(207,81,184,'EXPORT WAV + SFZ',not active_job)
  draw_button(404,81,190,'CREATE OUTPUT TRACKS',not active_job)
  gfx.set(0.16,0.22,0.27);gfx.rect(19,140,gfx.w-38,64,true)
  gfx.set(0.76,0.83,0.9);gfx.x,gfx.y=30,149
  gfx.drawstr('Source: reverse-only WAVs; Gain/Pan/Pitch/Gate in SFZ.')
  gfx.x,gfx.y=30,171
  gfx.drawstr('Processed: reverse/gain/pan/pitch in WAV. No fades or FX.')
  gfx.set(0.67,0.79,0.95);gfx.x,gfx.y=20,219
  local tr,_,token=find_selected_source()
  local label=tr and ({reaper.GetTrackName(tr,'')})[2] or '(select BeatSushi track)'
  gfx.drawstr(('Target: %s  |  Instance %s'):format(tostring(label):sub(1,34),tostring(token or '-')))
  gfx.set(0.73,0.82,0.85);gfx.x,gfx.y=20,244
  gfx.drawstr(message:sub(1,88))
  gfx.set(0.53,0.63,0.69);gfx.x,gfx.y=20,275
  gfx.drawstr('Open JSFX editor for export. JSFX buttons target their own instance.')
end

local function loop_body()
  local key=gfx.getchar()
  if key<0 then
    if active_job then close_job(false,'Companion was closed during export.') end
    return
  end
  w(2103,math.floor(r(2103))+1) -- heartbeats: JSFX indicates Lua is present
  local dropok,drop=gfx.getdropfile(0)
  if dropok and dropok>0 then send_path(drop);gfx.getdropfile(-1) end
  local held=(gfx.mouse_cap&1)~=0
  if held and not press_last and gfx.mouse_y>=81 and gfx.mouse_y<124 then
    if gfx.mouse_x>=19 and gfx.mouse_x<194 then browse()
    elseif gfx.mouse_x>=207 and gfx.mouse_x<391 then start_export()
    elseif gfx.mouse_x>=404 and gfx.mouse_x<594 then make_routes() end
  end
  press_last=held
  if key==66 or key==98 then browse() end
  -- Read pending JSFX GUI commands. Command is published with seq last.
  local bseq=math.floor(r(2100))
  if bseq>0 and bseq~=last_browse_seq then
    last_browse_seq=bseq
    local token=math.floor(r(2102))
    if token>0 then browse(token) end
  end
  local cmdseq=math.floor(r(3120))
  if cmdseq>0 and cmdseq~=last_command_seq then
    last_command_seq=cmdseq
    local token=math.floor(r(3123))
    if token>0 then
      if math.floor(r(3122))==1 then start_export(nil,token)
      elseif math.floor(r(3122))==2 then make_routes(token)
      elseif math.floor(r(3122))==3 or math.floor(r(3122))==4 then
        start_timeline_request(math.floor(r(3124)),math.floor(r(3122))==4,token)
      end
    end
  end
  poll_routes()
  if active_job then
    local ok,err=pcall(pump_export)
    if not ok then close_job(false,tostring(err)) end
  end
  draw();gfx.update()
  return true
end

-- Any unexpected Lua error used to end the defer chain silently and could leave
-- the JSFX export lock set. Catch it, unlock, report once, keep running.
local function loop()
  local ok,res=xpcall(loop_body,debug.traceback)
  if not ok then
    close_job(false,'Internal error: '..tostring(res):match('[^\n]*'))
    reaper.ShowConsoleMsg('BeatSushi companion error:\n'..tostring(res)..'\n')
  elseif res==nil then
    return -- window closed
  end
  reaper.defer(loop)
end

reaper.atexit(function()
  if active_job then close_job(false,'Companion stopped before export completed.') end
end)
loop()
