// src/main.ts
import {createApp} from 'vue'
import {createPinia} from 'pinia'
import App from './App.vue'
import router from './router'
import './assets/styles/theme.css'
import '@xterm/xterm/css/xterm.css'
import 'vue-sonner/style.css'
import {useTerminalStore} from './stores/terminalStore'
import {toast} from "vue-sonner";

// 创建 Pinia 实例
const pinia = createPinia()

// 创建应用实例
const app = createApp(App)

// 使用插件
app.use(router)
app.use(pinia) // ✅ 必须使用 Pinia
// 挂载到 DOM
app.mount('#app')

// 初始化终端 Store（加载主机）
const terminalStore = useTerminalStore()
terminalStore.init()