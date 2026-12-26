<script setup lang="ts">
import Workbench from "./components/Workbench.vue";
import { useResearch } from "./composables/useResearch";
const {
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
} = useResearch();
</script>
<template>
  <Workbench name="DeepScout" title="深度调研" :busy :error>
    <template #tools
      ><button id="fresh" :disabled="busy" @click="fresh()">＋ 新任务</button>
      <select
        aria-label="历史任务"
        id="history"
        v-model="history"
        :disabled="busy"
        @change="restore"
      >
        <option value="">本机任务 · {{ config?.jobs.length || 0 }}</option>
        <option v-for="j in config?.jobs" :value="j.id" :key="j.id">
          {{ j.stamp }} · {{ stage(j.stage) }} · {{ j.topic }}
        </option>
      </select>
      <button id="save" :disabled="!job?.answer || busy" @click="download">
        ↓ Markdown
      </button></template
    >
    <template #left>
      <h2>调研设置</h2>
      <label
        >资料来源<select
          id="source"
          v-model="source"
          :disabled="busy || !!job"
          @change="fresh(false)"
        >
          <option value="demo">离线示例 · 三篇论文笔记</option>
          <option value="papers">论文 · Crossref</option>
          <option value="web">网页摘要</option>
          <option value="both">网页和论文</option>
        </select></label
      >
      <label
        >研究主题<textarea
          id="q"
          v-model="q"
          rows="3"
          placeholder="输入研究主题"
          maxlength="180"
          :readonly="source === 'demo' || !!job || busy"
        />
      </label>
      <label
        >检索方向<textarea
          id="terms"
          v-model="terms"
          rows="5"
          placeholder="留空自动规划，或每行一个方向"
          maxlength="800"
          :readonly="
            source === 'demo' || busy || !!(job && job.next !== 'collect')
          "
        />
      </label>
      <label
        ><input
          id="ai"
          type="checkbox"
          v-model="ai"
          :disabled="busy || !!job || !config?.ai"
        />
        使用 DeepSeek</label
      >
      <small>{{
        ai
          ? "主题与来源摘要将发送给模型。"
          : source === "demo"
            ? "示例使用预置笔记，无需联网。"
            : "检索词将提交给外部搜索服务。"
      }}</small>
      <div class="row">
        <button
          id="plan"
          v-if="!job && !running"
          :disabled="busy || !q.trim()"
          @click="run(true)"
        >
          仅规划
        </button>
        <button
          id="go"
          v-if="!running && (!job || job.next)"
          class="primary grow"
          :disabled="busy || !q.trim()"
          @click="run(false)"
        >
          {{ job ? "继续 · " + stage(job.next) : "开始调研" }} →
        </button>
        <button
          id="pause"
          class="full"
          v-if="running"
          :disabled="stop"
          @click="stop = true"
        >
          {{ stop ? "等待当前阶段完成…" : "阶段结束后暂停" }}
        </button>
      </div>
      <small id="status" role="status">{{ status }}</small>
    </template>
    <div class="intro">
      <small
        >{{ source === "demo" ? "离线示例" : "多来源调研" }}　/　{{
          job ? stage(job.next) : "待规划"
        }}</small
      >
      <h2>{{ q || "输入研究主题" }}</h2>
      <div class="row" id="stats">
        <span>{{ job?.terms.length || 0 }} 个方向</span
        ><span>{{ refs.length }} 条来源</span
        ><span>{{ refs.filter((r) => r.selected).length }} 条可用</span
        ><span>{{ job?.round || 0 }} 轮补搜</span
        ><span>{{ job?.tokens || 0 }} Tokens</span>
      </div>
    </div>
    <div class="row">
      <span
        v-for="(v, k) in config?.stages"
        :key="k"
        class="pill"
        :class="{ active: job?.next === k }"
        >{{
          k === "extend" &&
          job &&
          !job.round &&
          (!job.next || job.next === "write")
            ? "无需补搜"
            : v
        }}</span
      >
    </div>
    <div class="row">
      <button :class="{ selected: !viewing }" @click="viewing = false">
        研究报告</button
      ><button
        id="sources"
        :class="{ selected: viewing }"
        @click="viewing = true"
      >
        参考来源 ({{ refs.length }})
      </button>
    </div>
    <div id="report" v-if="!viewing">
      <p id="body" class="copy">
        {{
          job?.answer ||
          (job
            ? "研究方向\n" +
              job.terms.map((v, i) => i + 1 + ". " + v).join("\n")
            : "点击「仅规划」预览方向，或开始完整调研。")
        }}
      </p>
      <small class="line">{{
        job?.limits || "每完成一个阶段，系统会自动保存进度。"
      }}</small><small v-for="w in job?.warnings" :key="w">{{ w }}</small>
    </div>
    <div id="refs" v-else>
      <details v-for="r in refs" :key="r.id" :open="r.id === 1">
        <summary>[{{ r.id }}] {{ r.title }}</summary>
        <small>{{ r.provider }} · {{ r.selected ? "已采用" : "未采用" }}</small>
        <p>{{ r.body || "无摘要" }}</p>
        <a :href="r.url" target="_blank" rel="noopener noreferrer"
          >查阅来源 ↗</a
        >
      </details>
      <small v-if="!refs.length">检索结束后会在这里列出来源。</small>
    </div>
    <template #right>
      <div class="row">
        <h2 class="grow">执行记录</h2>
        <span class="pill" id="timer">{{ timer }}</span>
      </div>
      <small v-if="!log.length">任务开始后可查看每一步的检索和审核记录。</small>
      <div v-for="(entry, i) in log" :key="i" class="line">
        <strong>{{ entry.stage }}</strong
        ><small>{{ entry.message }}</small>
      </div>
    </template>
  </Workbench>
</template>
<style scoped>
#history {
  margin: 0;
  width: clamp(160px, 22vw, 370px);
}
#stats {
  margin-top: 18px;
  font-size: 14px;
}
.active {
  background: var(--accent);
  color: white;
}
@media (max-width: 740px) {
  #history {
    order: 3;
    width: 100%;
  }
}
</style>
