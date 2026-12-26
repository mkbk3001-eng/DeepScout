from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


def register(api):
    @api.exception_handler(RequestValidationError)
    async def validation(request, exc):
        return JSONResponse({"error": "请求参数无效，请检查字段、类型与长度。"}, 422)

    @api.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse({"error": str(exc)}, 400)
