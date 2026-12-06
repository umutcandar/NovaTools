"""Bounded LOCAL ONLY media conversion. Reject rather than silently truncate."""
import pathlib, subprocess, json, math
FORMATS={'.mp4':['-c:v','libx264','-c:a','aac'],'.webm':['-c:v','libvpx-vp9','-c:a','libopus'],'.mp3':['-vn','-c:a','libmp3lame'],'.wav':['-vn','-c:a','pcm_s16le'],'.flac':['-vn','-c:a','flac'],'.ogg':['-vn','-c:a','libvorbis']}
DEMUX={'.mp4':'mov','.mov':'mov','.m4a':'mov','.avi':'avi','.webm':'matroska','.mkv':'matroska','.mp3':'mp3','.wav':'wav','.flac':'flac','.ogg':'ogg','.aac':'aac'}
INPUTS=set(DEMUX); LIMIT=50*1024*1024; MAX_DURATION=120

def probe(path,demux):
    cmd=['ffprobe','-v','error','-protocol_whitelist','file,pipe','-f',demux,'-show_streams','-show_format','-of','json',str(path)]
    data=json.loads(subprocess.run(cmd,check=True,timeout=15,capture_output=True).stdout)
    duration=float(data['format']['duration'])
    if not math.isfinite(duration) or duration<=0: raise ValueError('Unknown or invalid duration')
    return duration,data.get('streams',[])

def convert(source,destination):
    source=pathlib.Path(source).resolve(); destination=pathlib.Path(destination).resolve()
    ext=source.suffix.lower(); dst=destination.suffix.lower()
    if ext not in INPUTS or dst not in FORMATS or not source.is_file() or not 0<source.stat().st_size<=25*1024*1024 or source==destination or destination.exists(): raise ValueError('Unsupported or oversized input, or existing output')
    duration,streams=probe(source,DEMUX[ext]); video=[s for s in streams if s.get('codec_type')=='video' and not s.get('disposition',{}).get('attached_pic')];audio=[s for s in streams if s.get('codec_type')=='audio']
    if duration>MAX_DURATION or len(streams)>16:raise ValueError('Maximum duration 120 seconds; no truncation')
    if any(int(s.get('width',0))*int(s.get('height',0))>3840*2160 for s in video):raise ValueError('Video resolution exceeds limit')
    if dst in ('.mp4','.webm') and not video:raise ValueError('Video output requires a video stream')
    if dst not in ('.mp4','.webm') and not audio:raise ValueError('Audio output requires an audio stream')
    maps=['-map',f'0:{video[0]["index"]}'] if dst in ('.mp4','.webm') else []
    if audio:maps+=['-map',f'0:{audio[0]["index"]}']
    try:
        subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-protocol_whitelist','file,pipe','-f',DEMUX[ext],'-i',str(source),*maps,'-map_metadata','-1','-map_chapters','-1','-threads','2',*FORMATS[dst],'-fs',str(LIMIT),'-n',str(destination)],check=True,timeout=90,capture_output=True)
        if not destination.is_file() or not 0<destination.stat().st_size<LIMIT:raise ValueError('Output exceeds limit or is empty')
        out_duration,_=probe(destination,DEMUX[dst]); tolerance=max(0.25,duration*0.01)
        if abs(out_duration-duration)>tolerance:raise ValueError('Output duration mismatch; incomplete conversion rejected')
    except Exception:
        destination.unlink(missing_ok=True);raise
