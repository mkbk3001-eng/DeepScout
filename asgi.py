"""Local HTTP boundary shared by the standalone service and its tests."""
import json
import logging
import os
import sys
import time
from pathlib import Path
from queue import Queue
from threading import Thread

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / '.webdeps'))
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse, StreamingResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

log = logging.getLogger('uvicorn.error')
STREAM = {200: {'content': {'text/event-stream': {'schema': {'type': 'string'}}},
                'description': 'UTF-8 server-sent events, one JSON object per frame.'}}


def events(produce):
    messages = Queue()

    def worker():
        try:
            produce(messages.put)
        except Exception:
            log.exception('Stream failed')
            messages.put({'stage': '错误', 'message': '执行失败，请重新打开任务。', 'error': '执行中断'})
        finally:
            messages.put(None)

    def frames():
        Thread(target=worker, daemon=True).start()
        while (item := messages.get()) is not None:
            yield 'data: ' + json.dumps(item, ensure_ascii=False) + '\n\n'

    return StreamingResponse(frames(), media_type='text/event-stream',
                             headers={'Cache-Control':'no-store', 'X-Accel-Buffering':'no'})


def create(name, assets, max_bytes):
    api = FastAPI(title=name, version='3.1.0', description='单用户本机服务 · Local workspace')
    api.add_middleware(TrustedHostMiddleware, allowed_hosts=['localhost','127.0.0.1'])

    @api.middleware('http')
    async def local_boundary(request: Request, call_next):
        if request.method == 'POST':
            origin = request.headers.get('origin')
            if origin and origin != 'http://' + request.headers.get('host',''):
                return JSONResponse({'error':'仅接受本站请求'},403)
            if request.headers.get('content-type','').split(';')[0].strip() != 'application/json':
                return JSONResponse({'error':'请提交 JSON'},415)
            length = request.headers.get('content-length','')
            if not length.isdecimal() or len(length)>10 or int(length)>max_bytes:
                return JSONResponse({'error':'请求过大或缺少长度'},413)
        start = time.perf_counter()
        response = await call_next(request)
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Response-Start-Ms']=str(round((time.perf_counter()-start)*1000,1))
        return response

    @api.exception_handler(RequestValidationError)
    async def validation(request, exc):
        return JSONResponse({'error':'请求参数无效，请检查字段、类型与长度。'},422)

    @api.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse({'error':str(exc)},400)

    @api.get('/health', tags=['service'])
    def health():
        return {'service':name, 'status':'ok', 'version':api.version}

    def view(file):
        def page():
            return FileResponse(ROOT/file,headers={'Cache-Control':'no-cache'})
        return page

    for path,file in assets.items():
        api.add_api_route(path,view(file),methods=['GET'],include_in_schema=False)
    return api


def launch(api,port):
    import uvicorn
    uvicorn.run(api,host=os.getenv('BIND_HOST','127.0.0.1'),port=port,proxy_headers=False,access_log=False)

