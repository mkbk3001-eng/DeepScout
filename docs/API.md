# DeepScout HTTP API

在服务运行期间执行下面的 Python 示例。容器访问端口需在原端口前加 1。交互文档位于 /docs，离线可读 [openapi.json](openapi.json)。Swagger UI 资源需要联网加载。

```python
from urllib.request import Request, urlopen
import json


def post(path, data):
    req = Request(
        base + path, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"}
    )
    with urlopen(req, timeout=120) as response:
        if response.headers.get_content_type() == "text/event-stream":
            for line in response:
                if line.startswith(b"data: "):
                    event = json.loads(line[6:])
                    print(event)
                    if event.get("stage") == "错误":
                        raise RuntimeError(event["message"])
                    if "result" in event:
                        return event["result"]
        else:
            return json.load(response)


base = "http://127.0.0.1:8312"
job = post("/api/jobs", {"q": "RAG 与稠密检索如何配合？", "source": "demo"})
while job["next"]:
    job = post("/api/jobs/" + job["id"] + "/next", {"revision": job["revision"]})
```

- GET /api/jobs 列出任务。GET /api/jobs/{id} 读取最近的检查点。
- POST /api/jobs 创建任务，demo 只支持示例题。web、papers、both 会将检索词发给外部服务。
- POST /api/jobs/{id}/next 只推进一个阶段。传入最新 revision，采集前可用 terms 调整检索方向。
- 流式响应中 stage 和 message 表示进度。完成帧的 result 包含 id、revision 和 next。next 为空时结束。遇到版本冲突时重新读取检查点。

所有 POST 均提交 JSON。ai 默认为 false。流式调用按 SSE 的 data 行解析 JSON，HTTP 200 后仍需检查 stage 为错误或 error 字段。400 表示业务校验失败，403 表示来源不匹配，413 表示长度不合规，415 表示格式错误，422 表示字段无效。

## 重复提交与断线恢复

两个标签页同时打开一个任务时，如果第一个标签页已推进任务，第二个标签页再用原来的 revision 提交，事件流会返回「错误」。已保存的版本和下一阶段保持不变。

如果提交后连接中断，先用 GET /api/jobs/{id} 读取检查点。若 revision 已变化，展示最新结果，让用户确认是否继续。直接用新版本自动重试可能多执行一个阶段。
