<script setup lang="ts">
defineProps<{ name: string; title: string; busy: boolean; error: string }>();
</script>
<template>
  <header>
    <div class="row bar">
      <strong class="brand"><i></i>{{ name }}</strong
      ><span class="version">4.0</span><span class="grow"></span
      ><a href="/docs" target="_blank">接口文档 ↗</a><a href="/v3">旧版</a>
    </div>
  </header>
  <main>
    <div class="row heading">
      <h1>{{ title }}</h1>
      <span class="grow"></span><slot name="tools" />
    </div>
    <div role="alert" v-if="error" class="alert">{{ error }}</div>
    <div class="layout" :aria-busy="busy">
      <aside class="panel"><slot name="left" /></aside>
      <section class="panel center"><slot /></section>
      <aside class="panel side"><slot name="right" /></aside>
    </div>
  </main>
</template>
