from __future__ import annotations
import logging, os, re, tempfile, time, uuid
from pathlib import Path
from urllib.parse import urlparse, parse_qsl, urlencode, urlunparse
import yt_dlp
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, HttpUrl

ROOT=Path(__file__).resolve().parent
TMP=Path(tempfile.gettempdir())/'video-finder-73'
PREV=TMP/'preview'; DOWN=TMP/'downloads'
for p in (PREV,DOWN): p.mkdir(parents=True,exist_ok=True)
MAX_MB=max(25,min(int(os.getenv('MAX_FILE_MB','750')),2048)); MAX_BYTES=MAX_MB*1024*1024
TIMEOUT=max(10,min(int(os.getenv('EXTRACT_TIMEOUT','45')),120))
logging.basicConfig(level=os.getenv('LOG_LEVEL','INFO')); log=logging.getLogger('video-finder')
app=FastAPI(title='Video Finder',version='7.3')
app.mount('/static',StaticFiles(directory=str(ROOT)),name='static')
PLATFORMS={
 'X (Twitter)':{'x.com','www.x.com','twitter.com','www.twitter.com','mobile.twitter.com'},
 'Reddit':{'reddit.com','www.reddit.com','old.reddit.com','redd.it','www.redd.it','v.redd.it'},
 'YouTube':{'youtube.com','www.youtube.com','m.youtube.com','youtu.be','www.youtu.be','youtube-nocookie.com','www.youtube-nocookie.com'},
 'Instagram':{'instagram.com','www.instagram.com','instagr.am'},
 'Rumble':{'rumble.com','www.rumble.com'},
 'TikTok':{'tiktok.com','www.tiktok.com','vm.tiktok.com','vt.tiktok.com'},
 'Facebook':{'facebook.com','www.facebook.com','m.facebook.com','fb.watch'},
 'Vimeo':{'vimeo.com','www.vimeo.com','player.vimeo.com'},
 'Twitch':{'twitch.tv','www.twitch.tv','clips.twitch.tv'},
 'Dailymotion':{'dailymotion.com','www.dailymotion.com','dai.ly'},
 'Streamable':{'streamable.com','www.streamable.com'},
 'Pinterest':{'pinterest.com','www.pinterest.com','pin.it'}}
ALLOWED=set().union(*PLATFORMS.values())
class URLBody(BaseModel): url:HttpUrl

def platform(url):
 host=(urlparse(url).hostname or '').lower().rstrip('.')
 return next((n for n,hs in PLATFORMS.items() if host in hs),'Plataforma compatível')
def validate(raw):
 p=urlparse(raw); host=(p.hostname or '').lower().rstrip('.')
 if p.scheme!='https' or host not in ALLOWED: raise HTTPException(400,'Use um link HTTPS público de uma plataforma suportada.')
 if p.username or p.password or not p.path or p.path=='/': raise HTTPException(400,'Cole o endereço completo de uma publicação, vídeo, Reel, Short ou Story público.')
 return raw
def normalize(raw):
 p=urlparse(raw); tracking={'utm_source','utm_medium','utm_campaign','utm_content','utm_term','ref_src'}
 q=[(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if k.lower() not in tracking]
 return urlunparse((p.scheme,p.netloc.lower(),p.path.rstrip('/') or '/', '',urlencode(q),''))
def safe_name(s): return (re.sub(r'[^A-Za-z0-9._-]+','_',s or 'video')[:90].strip('._') or 'video')
def ydl_opts(out=None,generic=False,download=False,fmt=None):
 o={'quiet':True,'no_warnings':True,'noplaylist':True,'socket_timeout':TIMEOUT,'retries':5,'fragment_retries':8,'extractor_retries':4,'file_access_retries':3,'cachedir':False,'continuedl':True,'ignoreerrors':False,'force_generic_extractor':generic,'max_filesize':MAX_BYTES,'format':fmt or 'best','merge_output_format':'mp4'}
 if download: o.update(outtmpl=out,overwrites=True,concurrent_fragment_downloads=4)
 else: o['skip_download']=True
 return o
def explain(exc):
 m=str(exc).lower()
 if '403' in m or 'forbidden' in m: return 'A plataforma recusou a solicitação (HTTP 403). Pode ser bloqueio ao servidor, limite de acesso ou restrição da publicação.'
 if '429' in m or 'too many requests' in m: return 'A plataforma limitou temporariamente as consultas (HTTP 429). Aguarde antes de tentar novamente.'
 if any(x in m for x in ('private','login','sign in','authentication','members-only','subscriber')): return 'O conteúdo exige autenticação ou não está disponível publicamente.'
 if any(x in m for x in ('drm','widevine')): return 'O vídeo usa proteção DRM e não pode ser processado.'
 if 'ffmpeg' in m or 'ffprobe' in m: return 'Este formato precisa do FFmpeg para combinar áudio e vídeo.'
 if any(x in m for x in ('404','not found','deleted','does not exist')): return 'O vídeo não foi encontrado ou foi removido.'
 if 'unsupported url' in m or 'no suitable extractor' in m: return 'O yt-dlp não reconheceu este endereço. O suporte depende do extrator disponível.'
 if any(x in m for x in ('timed out','timeout','connection reset')): return 'A conexão demorou demais. Tente novamente mais tarde.'
 if any(x in m for x in ('max-filesize','file is larger','filesize')): return f'O vídeo ultrapassa o limite configurado de {MAX_MB} MB.'
 return 'A extração falhou. Consulte o diagnóstico técnico.'
def strategies(url):
 clean=normalize(url); seq=[('Extrator oficial do yt-dlp',url,False)]
 if clean!=url: seq.append(('URL normalizada',clean,False))
 # Generic extraction is a compatibility fallback, not an access-control bypass.
 seq.append(('Extrator genérico',clean,True)); return seq
def extract(url,download=False,out=None):
 attempts=[]; last=None
 fmts=[('Vídeo + áudio adaptativos','bv*+ba/b'),('Melhor formato único','best'),('MP4 preferencial','best[ext=mp4]/best')] if download else [('Inspeção sem preferência de extensão','best')]
 for label,candidate,generic in strategies(url):
  for fname,fmt in fmts:
   started=time.monotonic()
   try:
    with yt_dlp.YoutubeDL(ydl_opts(out,generic,download,fmt)) as y: info=y.extract_info(candidate,download=download)
    if not info: raise RuntimeError('A plataforma não retornou metadados.')
    if info.get('_type') in {'playlist','multi_video'}: raise RuntimeError('Envie o link de um vídeo individual.')
    attempts.append({'strategy':label,'format':fname,'result':'success','seconds':round(time.monotonic()-started,2)})
    return info,attempts
   except Exception as e:
    last=e; attempts.append({'strategy':label,'format':fname,'result':'failed','reason':explain(e),'technical_reason':str(e)[:220]})
    log.warning('extract fail platform=%s strategy=%s format=%s error=%s',platform(url),label,fname,str(e)[:250])
 raise RuntimeError(explain(last or RuntimeError('unknown'))+' | '+str(last or '')[:220])
def formats(info):
 return [{'format_id':f.get('format_id'),'ext':f.get('ext'),'height':f.get('height'),'vcodec':f.get('vcodec'),'acodec':f.get('acodec'),'protocol':f.get('protocol')} for f in (info.get('formats') or []) if f.get('url')][:60]
def download_temp(url,folder):
 token=uuid.uuid4().hex; info,attempts=extract(url,True,str(folder/(token+'-%(id)s.%(ext)s')))
 files=list(folder.glob(token+'-*'))
 if not files: raise RuntimeError('O extrator não gerou um arquivo final.')
 f=max(files,key=lambda x:x.stat().st_mtime)
 if f.stat().st_size>MAX_BYTES: f.unlink(missing_ok=True); raise HTTPException(413,f'Arquivo maior que {MAX_MB} MB.')
 return info,f,attempts
@app.get('/')
def home(): return FileResponse(ROOT/'index.html')
@app.get('/api/health')
def health(): return {'status':'ok','version':app.version,'yt_dlp_version':yt_dlp.version.__version__,'platforms':list(PLATFORMS),'max_file_mb':MAX_MB,'format_strategies':['bv*+ba/b','best','best[ext=mp4]/best']}
@app.post('/api/inspect')
def inspect(body:URLBody):
 url=validate(str(body.url))
 try:
  info,attempts=extract(url)
  return {'ok':True,'title':info.get('title') or 'Vídeo encontrado','platform':platform(url),'duration':info.get('duration'),'thumbnail':info.get('thumbnail'),'filesize':info.get('filesize') or info.get('filesize_approx'),'formats':formats(info),'attempts':attempts,'download_available':True,'content_kind':'story' if platform(url)=='Instagram' and '/stories/' in urlparse(url).path else 'video'}
 except Exception as e: raise HTTPException(422,{'message':explain(e),'technical':str(e)[:400]})
@app.get('/api/preview')
def preview(url:str):
 validate(url)
 try:
  info,f,_=download_temp(url,PREV)
  return FileResponse(f,media_type='video/mp4' if f.suffix.lower()=='.mp4' else 'application/octet-stream',filename=safe_name(info.get('title'))+f.suffix,background=None)
 except HTTPException: raise
 except Exception as e: raise HTTPException(422,{'message':explain(e),'technical':str(e)[:400]})
@app.get('/api/download')
def download(url:str):
 validate(url)
 try:
  info,f,_=download_temp(url,DOWN)
  return FileResponse(f,media_type='application/octet-stream',filename=safe_name(info.get('title'))+f.suffix)
 except HTTPException: raise
 except Exception as e: raise HTTPException(422,{'message':explain(e),'technical':str(e)[:400]})
if __name__=='__main__':
 import uvicorn; uvicorn.run('main:app',host='0.0.0.0',port=int(os.getenv('PORT','8000')))
