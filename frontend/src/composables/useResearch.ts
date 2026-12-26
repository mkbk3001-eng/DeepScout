import { ref, computed, onMounted } from "vue";

import { json, stream, message } from "../http";
type Source = "demo" | "papers" | "web" | "both";
type Entry = { stage: string; message: string };
type Reference = {
  id: number;
  title: string;
  url: string;
  body: string;
  provider: string;
  selected: boolean;
};
type Job = {
  id: string;
  topic: string;
  terms: string[];
  revision: string;
  next: string;
  source: Source;
  ai: boolean;
  refs?: Reference[];
  log: Entry[];
  answer?: string;
  limits?: string;
  warnings?: string[];
  round: number;
  tokens: number;
};
type Config = {
  topic: string;
  ai: boolean;
  stages: Record<string, string>;
  jobs: { id: string; topic: string; stage: string; stamp: string }[];
};

export function useResearch() {
  const config = ref<Config>(),
    job = ref<Job>(),
    source = ref<Source>("demo"),
    q = ref(""),
    terms = ref(""),
    ai = ref(false);
  const busy = ref(false),
    error = ref(""),
    stop = ref(false),
    running = ref(false),
    history = ref(""),
    status = ref(""),
    timer = ref("就绪");
  const viewing = ref(false),
    log = ref<Entry[]>([]);
  const refs = computed(() => job.value?.refs || []);
  const stage = (id: string) => config.value?.stages[id] || "已完成";
  async function refresh() {
    config.value = await json<Config>("/api/jobs");
  }
  function fresh(reset = true) {
    job.value = undefined;
    history.value = "";
    error.value = "";
    log.value = [];
    terms.value = "";
    status.value = "";
    timer.value = "就绪";
    viewing.value = false;
    if (reset) {
      source.value = "demo";
      ai.value = false;
    }
    if (source.value === "demo") q.value = config.value?.topic || "";
    else if (q.value === config.value?.topic) q.value = "";
  }
  function render(s: Job) {
    job.value = s;
    history.value = s.id;
    source.value = s.source;
    q.value = s.topic;
    ai.value = s.ai;
    terms.value = s.terms.join("\n");
    log.value = [...s.log];
    viewing.value = false;
  }
  async function restore() {
    if (!history.value) return fresh();
    busy.value = true;
    error.value = "";
    try {
      render(await json<Job>("/api/jobs/" + history.value));
      timer.value = "已恢复";
      status.value = "已加载最近一次保存的进度";
    } catch (e) {
      history.value = job.value?.id || "";
      error.value = message(e);
    } finally {
      busy.value = false;
    }
  }
  async function run(planOnly: boolean) {
    if (busy.value || !q.value.trim()) return;
    busy.value = true;
    running.value = true;
    error.value = "";
    stop.value = false;
    status.value = "";
    viewing.value = false;
    const start = performance.now();
    const tick = () =>
      (timer.value = ((performance.now() - start) / 1000).toFixed(1) + " 秒");
    const clock = setInterval(tick, 120);
    try {
      do {
        const prior: Job | undefined = job.value;
        const endpoint = prior
          ? "/api/jobs/" + prior.id + "/next"
          : "/api/jobs";
        const body = prior
          ? {
              revision: prior.revision,
              ...(prior.next === "collect" && source.value !== "demo"
                ? { terms: terms.value }
                : {}),
            }
          : {
              source: source.value,
              q: q.value,
              terms: terms.value,
              ai: ai.value,
            };
        let complete = false;
        await stream<Entry & { result?: Job }>(endpoint, body, (event) => {
          if (event.result) {
            render(event.result);
            complete = true;
          } else log.value.push(event);
        });
        if (!complete) throw Error("连接中断，请从历史任务恢复。");
      } while (job.value?.next && !planOnly && !stop.value);
      status.value = job.value?.next
        ? "进度已保存，可以稍后继续。"
        : "报告已完成";
    } catch (e) {
      error.value = message(e);
    } finally {
      clearInterval(clock);
      tick();
      running.value = false;
      try {
        await refresh();
      } catch (e) {
        error.value = message(e);
      }
      busy.value = false;
    }
  }
  function download() {
    const s = job.value;
    if (!s?.answer) return;
    const text = [
      "# " + s.topic,
      "## 研究方向",
      ...s.terms,
      "## 报告",
      s.answer,
      "## 证据与局限",
      s.limits,
      ...(s.warnings || []),
      "## 参考来源",
      ...refs.value.map(
        (r) =>
          "[" +
          r.id +
          "] " +
          r.title +
          " · " +
          r.provider +
          "\n\n" +
          r.url +
          "\n\n" +
          r.body,
      ),
    ].join("\n\n");
    const a = document.createElement("a");
    a.download = "DeepScout-" + s.id + ".md";
    a.href = URL.createObjectURL(
      new Blob([text], { type: "text/markdown;charset=utf-8" }),
    );
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  onMounted(async () => {
    try {
      await refresh();
      fresh();
    } catch (e) {
      error.value = message(e);
    }
  });

  return {
    config,
    job,
    source,
    q,
    terms,
    ai,
    busy,
    error,
    stop,
    running,
    history,
    status,
    timer,
    viewing,
    log,
    refs,
    fresh,
    restore,
    run,
    download,
    stage,
  };
}
