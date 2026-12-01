"""Standalone 防空营长 public API: credentials, relay, speech and WeChat only."""
import asyncio
from contextlib import asynccontextmanager, suppress
import os
from pathlib import Path
import uuid

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .credentials import Credentials
from .vision_relay import register_vision
from .visibot_speech import VisibotSpeechAdapter


class ApiProblem(HTTPException):
    def __init__(self, status_code, detail, code):
        super().__init__(status_code, detail)
        self.error_code = code


def create_app(store=None, providers=None, *, vision_transport=None):
    if store is None:
        store = Credentials(os.environ.get('AIRFORCE_CREDENTIAL_DB',
            str(Path(os.environ.get('STATE_DIRECTORY', '/var/lib/airforce-bot-server')) / 'credentials.sqlite3')))

    @asynccontextmanager
    async def lifespan(app):
        app.state.visibot_speech_pool = True
        notifications = asyncio.create_task(app.state.vision_notifications_loop())
        try:
            yield
        finally:
            notifications.cancel()
            with suppress(asyncio.CancelledError):
                await notifications
            speech = getattr(app.state, 'visibot_speech', None)
            if isinstance(speech, VisibotSpeechAdapter):
                await speech.aclose()

    app = FastAPI(title='防空营长', version='1.0.0', docs_url=None, redoc_url=None,
                  openapi_url=None, lifespan=lifespan)
    app.state.store = store
    app.state.providers = providers

    @app.middleware('http')
    async def request_id(request, call_next):
        request.state.request_id = uuid.uuid4().hex
        response = await call_next(request)
        response.headers['X-Request-ID'] = request.state.request_id
        return response

    def failure(request, detail, status, code):
        return JSONResponse({'detail': detail, 'error_code': code,
            'request_id': request.state.request_id}, status_code=status)

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        code = getattr(exc, 'error_code', None) or {401: 'Unauthorized', 403: 'Forbidden',
            404: 'NotFound', 422: 'InvalidRequest', 429: 'RateLimit', 503: 'ServiceUnavailable'}.get(exc.status_code, 'RequestFailed')
        return failure(request, exc.detail, exc.status_code, code)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        detail = [{k: e[k] for k in ('loc', 'type', 'msg')} for e in exc.errors()]
        return failure(request, detail, 422, 'InvalidRequest')

    @app.exception_handler(ValueError)
    async def value_error(request, exc):
        return failure(request, '请求参数或配置无效', 422, 'InvalidRequest')

    def principal(request: Request, student_id: str = Query(min_length=2, max_length=32),
                  authorization: str | None = Header(default=None)):
        if not authorization or not authorization.startswith('Bearer '):
            raise HTTPException(401, '缺少用户连接凭证')
        token = authorization[7:]
        who = store.authenticate(token)
        if not who:
            who = getattr(app.state, 'vision_mp_auth', lambda _: None)(token)
        if not who:
            raise HTTPException(401, '用户连接凭证无效')
        if who['student_id'] != student_id:
            raise HTTPException(403, '凭证不属于这个用户')
        return who

    def operator(who=Depends(principal)):
        if who['role'] != 'parent':
            raise HTTPException(403, '此凭证不允许控制设备')
        return who

    @app.get('/health')
    def health():
        with store.connect() as con:
            con.execute('SELECT 1')
        return {'ok': True, 'project': '防空营长', 'service': 'public', 'version': '1.0.0'}

    register_vision(app, operator, ApiProblem, transport=vision_transport,
                    authenticate=store.authenticate, credential_valid=store.authenticate_digest)
    return app
