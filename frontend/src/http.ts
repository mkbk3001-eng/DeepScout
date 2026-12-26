async function request(url: string, body?: unknown) {
  const r = await fetch(
    url,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  if (!r.ok)
    throw new Error(
      (await r.json().catch(() => null))?.error || "请求失败 " + r.status,
    );
  return r;
}
export async function json<T>(url: string, body?: unknown): Promise<T> {
  return (await request(url, body)).json();
}
export async function stream<T>(
  url: string,
  body: unknown,
  receive: (event: T) => void,
) {
  const r = await request(url, body);
  if (!r.body) throw Error("没有收到数据");
  const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  try {
    while (true) {
      const part = await reader.read();
      if (part.done) break;
      buffer += part.value;
      const blocks = buffer.split(/\r?\n\r?\n/);
      buffer = blocks.pop() || "";
      for (const block of blocks) {
        if (!block.startsWith("data:")) continue;
        const event = JSON.parse(block.slice(5));
        if (event.error || event.stage === "错误")
          throw Error(event.message || event.error);
        receive(event);
      }
    }
  } finally {
    reader.releaseLock();
  }
}
export function message(e: unknown) {
  return e instanceof Error ? e.message : "请求失败，请稍后重试";
}
