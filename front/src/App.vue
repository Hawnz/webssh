<template>
  <router-view />
</template>

<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
/* 全局字体设置 */
html {
  font-family:
      'PingFang SC',      /* Apple 设备优先 */
      'Hiragino Sans GB',
      'Microsoft YaHei',   /* Windows */
      'Source Han Sans CN', /* 开源替代 */
      'Noto Sans SC',
      'Helvetica Neue',
      Helvetica,
      Arial,
      sans-serif;

  /* 可选：统一字体平滑渲染 */
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  text-rendering: optimizeLegibility;
}
</style>