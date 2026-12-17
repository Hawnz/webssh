<template>
  <!-- 多容器：每个终端一个 div -->
  <div class="terminals-wrapper" style="width:100%;height:100%;position:relative">
    <!-- SSH 终端：每个会话一个容器 -->
    <div
        v-for="session in sshSessions"
        :key="session.id"
        class="single-terminal"
        v-show="props.mode !== 'shared_viewer' && session.id === store.activeTerminalId"
        :style="{ width: '100%', height: '100%' }"
        :ref="el => setContainerRef(session.id, el)"
    ></div>

    <!-- 回放终端：嵌入 Asciinema Player -->
    <div
        v-for="session in playbackSessions"
        :key="session.id"
        class="single-terminal playback-terminal"
        v-show="props.mode !== 'shared_viewer' && session.id === store.activeTerminalId"
        :style="{ width: '100%', height: '100%' }"
        :ref="el => setPlaybackContainerRef(session.id, el)"
    ></div>

    <!-- 共享终端：单独处理 -->
    <div
        v-if="props.mode === 'shared_viewer'"
        ref="sharedContainerRef"
        class="single-terminal"
        style="width:100%;height:100%"
    ></div>
  </div>
</template>

<script setup lang="ts">
import {
  ref,
  onMounted,
  onUnmounted,
  nextTick,
  onBeforeUnmount,
  watch
} from 'vue'
import { Terminal } from '@xterm/xterm'
import { FitAddon } from '@xterm/addon-fit'
import { useTerminalStore } from '@/stores/terminalStore'
import { toast } from 'vue-sonner'
import { connectWebSocket } from '@/utils/ssh'
import * as AsciinemaPlayer from 'asciinema-player'
import 'asciinema-player/dist/bundle/asciinema-player.css'
import { computed } from 'vue'

const props = defineProps<{
  mode?: 'normal' | 'shared_viewer'
  shareToken?: string
}>()

const store = useTerminalStore()

// ==============================
// 🔗 共享模式
// ==============================
const sharedContainerRef = ref<HTMLDivElement | null>(null)
let sharedSocket: WebSocket | null = null

function initSharedTerminal(token: string) {
  const container = sharedContainerRef.value
  if (!container || sharedSocket) return // 防止重复初始化

  const term = new Terminal({
    fontSize: 16,
    fontFamily: 'Cascadia Mono, Consolas, "Courier New", monospace',
    cursorBlink: true,
    lineHeight: 1.2,
    theme: {
      background: '#ffffff',
      foreground: '#000000',
      cursor: '#0F8FFF',
      selectionBackground: '#cfe6fc',
      selectionForeground: '#000000'
    }
  })

  const fitAddon = new FitAddon()
  term.loadAddon(fitAddon)
  term.open(container)
  fitAddon.fit()

  term.write(`\x1b[36m👁️ 正在连接共享会话...\r\n\x1b[0m`)

  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const host = window.location.host
  const wsUrl = `${protocol}//${host}/ws/share/${token}`
  sharedSocket = new WebSocket(wsUrl)
  sharedSocket.binaryType = 'arraybuffer'

  let currentPermission: 'read_only' | 'read_write' = 'read_only'

  const handleTermInput = (data: string) => {
    if (currentPermission === 'read_write' && sharedSocket?.readyState === WebSocket.OPEN) {
      const encoder = new TextEncoder()
      sharedSocket.send(encoder.encode(data).buffer)
    }
  }

  sharedSocket.onopen = () => {
    term.write('\r\n\x1b[32m✅ 已加入共享会话\r\n\x1b[0m')
    fitAddon.fit()
    sharedSocket?.send(JSON.stringify({ type: 'resize', cols: term.cols, rows: term.rows }))
  }

  sharedSocket.onmessage = (event) => {
    if (event.data instanceof ArrayBuffer) {
      const text = new TextDecoder().decode(new Uint8Array(event.data))
      term.write(text)
    } else if (typeof event.data === 'string') {
      try {
        const msg = JSON.parse(event.data)
        if (msg.type === 'share_joined') {
          currentPermission = msg.permission || 'read_only'
          if (currentPermission === 'read_write') {
            term.onData(handleTermInput)
            term.focus()
            term.write('\r\n\x1b[33m💡 你拥有写入权限，可协同操作。\x1b[0m\r\n')
          } else {
            term.onData(() => {})
          }
        } else if (msg.type === 'share_ended') {
          term.write(`\r\n\x1b[35m🛑 ${msg.reason || '分享已结束'}\x1b[0m\r\n`)
        }
      } catch (e) {
        console.warn('[Shared] 非法消息:', event.data)
      }
    }
  }

  sharedSocket.onclose = () => {
    term.write('\r\n\x1b[33m🔌 共享会话已结束\r\n\x1b[0m')
    term.onData(() => {})
  }

  const resizeHandler = () => requestAnimationFrame(() => {
    if (term.element?.parentElement && sharedSocket?.readyState === WebSocket.OPEN) {
      fitAddon.fit()
      sharedSocket.send(JSON.stringify({ type: 'resize', cols: term.cols, rows: term.rows }))
    }
  })
  window.addEventListener('resize', resizeHandler)

  onBeforeUnmount(() => {
    window.removeEventListener('resize', resizeHandler)
    term.onData(undefined as any)
    sharedSocket?.close()
  })
}

// ==============================
// 🖥️ 普通模式：多容器管理
// ==============================
const containerRefs = new Map<string, HTMLElement>()

function setContainerRef(id: string, el: any) {
  if (el && el instanceof HTMLElement) {
    containerRefs.set(id, el)
    // 如果该终端尚未初始化，则创建
    if (!store.getTerminalInstance(id)) {
      createNormalTerminal(id, el)
    }
  } else {
    containerRefs.delete(id)
  }
}

function createNormalTerminal(sessionId: string, container: HTMLElement) {
  const session = store.getTerminalById(sessionId)
  if (!session) return

  const term = new Terminal({
    fontSize: 16,
    fontFamily: 'Cascadia Mono, Consolas, "Courier New", monospace',
    cursorBlink: true,
    lineHeight: 1.2,
    theme: {
      background: '#ffffff',
      foreground: '#000000',
      cursor: '#0F8FFF',
      selectionBackground: '#cfe6fc',
      selectionForeground: '#000000'
    }
  })

  const fitAddon = new FitAddon()
  term.loadAddon(fitAddon)
  term.open(container) // ✅ 只调用一次！
  fitAddon.fit()

  store.setTerminalInstance(sessionId, term)
  store.setTerminalAddon(sessionId, fitAddon)

  connectWebSocket(session, term, fitAddon)
}

// ==============================
// 📼 回放模式：Asciinema Player
// ==============================
const sshSessions = computed(() => store.connectedTerminals.filter(s => s.type === 'ssh'))
const playbackSessions = computed(() => store.connectedTerminals.filter(s => s.type === 'playback'))

const playbackContainerRefs = new Map<string, HTMLElement>()
const playbackPlayers = new Map<string, any>()

function setPlaybackContainerRef(id: string, el: any) {
  if (el && el instanceof HTMLElement) {
    playbackContainerRefs.set(id, el)
  } else {
    playbackContainerRefs.delete(id)
  }
}

function disposePlaybackPlayer(sessionId: string) {
  const player = playbackPlayers.get(sessionId)
  if (player) {
    try {
      player.dispose()
    } catch (e) {
      console.warn('释放播放器失败:', e)
    }
    playbackPlayers.delete(sessionId)
  }
}

async function createPlaybackPlayer(sessionId: string) {
  const session = store.getTerminalById(sessionId)
  const container = playbackContainerRefs.get(sessionId)
  if (!session || !container || session.type !== 'playback') return

  // 避免重复创建
  if (playbackPlayers.has(sessionId)) return

  try {
    const res = await fetch(`/api/recordings/${session.recording.id}/cast`)
    if (!res.ok) throw new Error('加载录像失败')
    const { content } = await res.json()

    const player = AsciinemaPlayer.create(
        { data: content },
        container,
        {
          cols: session.recording.cols,
          rows: session.recording.rows,
          autoPlay: true,
          fit: 'none',
          theme: 'asciinema',
          controls: true,
          terminalFontSize: 16,
          terminalFontFamily: 'Cascadia Mono, Consolas, "Courier New", monospace',
          terminalLineHeight: 1.2,
        } as any
    )
    playbackPlayers.set(sessionId, player)
  } catch (err: any) {
    container.innerHTML = `<div style="color:#f56c6c;padding:16px;">播放失败: ${err.message}</div>`
    store.addLog(`❌ 播放录像失败: ${err.message}`)
  }
}

// ==============================
// 🧩 生命周期
// ==============================
onMounted(async () => {
  await nextTick()
  if (props.mode === 'shared_viewer') {
    if (props.shareToken) {
      initSharedTerminal(props.shareToken)
    } else {
      toast.error('无效的分享链接')
    }
  }
})

// 切换标签页后，让当前终端获得焦点；回放标签则挂载 Asciinema Player
watch(
    () => store.activeTerminalId,
    async (activeId) => {
      if (!activeId || props.mode === 'shared_viewer') return
      await nextTick()

      const session = store.getTerminalById(activeId)
      if (session?.type === 'playback') {
        await createPlaybackPlayer(activeId)
      } else {
        const term = store.getTerminalInstance(activeId)
        if (term) term.focus()
      }
    }
)

// 清理已关闭回放标签的播放器
watch(
    () => store.connectedTerminals.map(t => t.id),
    (newIds, oldIds) => {
      if (!oldIds) return
      const removed = oldIds.filter(id => !newIds.includes(id))
      removed.forEach(id => disposePlaybackPlayer(id))
    }
)

onUnmounted(() => {
  if (props.mode === 'shared_viewer') {
    sharedSocket?.close()
  }
  playbackPlayers.forEach((_, id) => disposePlaybackPlayer(id))
})
</script>

<style scoped>
.terminals-wrapper {
  width: 100%;
  height: 100%;
  position: relative;
}
.single-terminal {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  overflow: hidden;
  padding: 5px;
}

.playback-terminal {
  padding: 0;
  display: flex;
  align-items: flex-start;
  justify-content: flex-start;
  background: #1a1a1a;
  overflow: auto;
}

.playback-terminal :deep(.asciinema-player) {
  display: block;
}
</style>