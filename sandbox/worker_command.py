"""Opt-in offline Docker command builder. Not enabled in server.py; no production claim."""
import os,re
from pathlib import Path

def build(image,job,action,uid,gid,name):
    if not re.fullmatch(r'sha256:[0-9a-f]{64}',image):raise ValueError('Use a locally built immutable image ID')
    if not re.fullmatch(r'[a-z][a-z0-9-]{0,70}',name) or not re.fullmatch(r'[a-z][a-z0-9-]{0,70}',action):raise ValueError('Invalid name or action')
    if type(uid)!=int or type(gid)!=int or uid<=0 or gid<=0:raise ValueError('Non-root UID/GID required')
    p=Path(job).resolve()
    if not p.is_dir() or ',' in str(p) or p==Path('/'):raise ValueError('Invalid per-job directory')
    if set(x.name for x in p.iterdir())!={'input','options'} or any(x.is_symlink() or not x.is_file() for x in p.iterdir()):raise ValueError('Only input and options permitted')
    if any(x.stat().st_nlink!=1 for x in p.iterdir()):raise ValueError('Hard links not permitted')
    return ['docker','run','--rm','--pull=never','--name',name,'--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges:true','--pids-limit=64','--memory=2304m','--memory-swap=2304m','--cpus=2','--user',f'{uid}:{gid}','--log-driver=none','--tmpfs','/tmp:rw,noexec,nosuid,nodev,size=512m','--mount',f'type=bind,source={p},target=/job','--workdir','/job','--env','HOME=/tmp','--env','TMPDIR=/tmp','--env','XDG_CACHE_HOME=/tmp/cache','--env','XDG_CONFIG_HOME=/tmp/config',image,action,'/job/input','/job/options','/job/output','/job/metadata']
