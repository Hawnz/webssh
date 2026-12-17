<!-- TerminalHeader.vue -->
<template>
  <div class="terminal-header">
    <!-- 标签页区域 -->
    <div class="host-tabs">
      <div
          v-for="terminal in connectedTerminals"
          :key="terminal.id"
          class="host-tab"
          :class="{ active: terminal.id === activeTerminalId }"
          @click="setActiveTerminal(terminal.id)"
      >
        <span class="host-name">{{ terminal.name }}</span>
        <button
            class="btn-close-tab"
            @click.stop="disconnectTerminal(terminal.id)"
        >
          <i class="fas fa-times"></i>
        </button>
      </div>
    </div>

    <!-- 右侧控制按钮 -->
    <div class="controls">
      <button
          class="btn-toggle-theme"
          @click="toggleTheme"
          :title="`切换到 ${theme === 'light' ? '暗色' : '亮色'} 主题`"
      >
        {{ theme === 'light' ? '🌙' : '☀️' }}
      </button>
      <button v-if="activeTerminal && activeTerminal.type === 'ssh'" @click="openShareModal" class="btn-share">
        🔗
      </button>
    </div>

    <!-- 分享模态框 -->
    <div v-if="showShareModal" class="share-modal-overlay" @click="closeShareModal">
      <div class="share-modal" @click.stop>
        <div class="modal-header">
          <h3>🔗 分享终端会话</h3>
          <button class="close-btn" @click="closeShareModal">&times;</button>
        </div>

        <div v-if="!shareResult" class="modal-body">
          <div class="form-row">
            <label class="form-label">权限模式</label>
            <div class="radio-group">
              <label class="radio-option">
                <input
                    type="radio"
                    v-model="shareConfig.permission"
                    value="read_only"
                />
                <span class="radio-text">
                  <strong>只读</strong>
                  <span class="desc">观众只能查看输出</span>
                </span>
              </label>
              <label class="radio-option">
                <input
                    type="radio"
                    v-model="shareConfig.permission"
                    value="read_write"
                />
                <span class="radio-text">
                  <strong>读写</strong>
                  <span class="desc">观众可协同操作终端</span>
                </span>
              </label>
            </div>
          </div>

          <div class="form-row">
            <label class="form-label">有效期</label>
            <select v-model.number="shareConfig.ttl_minutes" class="ttl-select">
              <option :value="5">5 分钟</option>
              <option :value="15">15 分钟</option>
              <option :value="30">30 分钟</option>
              <option :value="60">1 小时</option>
              <option :value="120">2 小时</option>
              <option :value="240">4 小时</option>
            </select>
          </div>

          <div v-if="shareError" class="error-hint">
            {{ shareError }}
          </div>
        </div>

        <!-- 成功后显示链接 -->
        <div v-else class="modal-body success-view">
          <div class="success-icon">✅</div>
          <p class="success-title">分享链接已生成</p>
          <div class="link-box">
            <input
                type="text"
                :value="shareResult.url"
                readonly
                class="link-input"
            />
            <button
                @click="copyShareLink"
                class="copy-btn"
                :class="{ copied: copySuccess }"
            >
              {{ copySuccess ? '已复制' : '复制' }}
            </button>
          </div>
          <p class="hint">链接将在 {{ shareResult.ttl }} 分钟后过期</p>
        </div>

        <div class="modal-footer">
          <button
              v-if="!shareResult"
              class="btn secondary"
              @click="closeShareModal"
          >
            取消
          </button>
          <button
              v-if="!shareResult"
              class="btn primary"
              @click="confirmShare"
              :disabled="isSharing"
          >
            {{ isSharing ? '生成中…' : '生成链接' }}
          </button>
          <button
              v-else
              class="btn primary"
              @click="closeShareModal"
          >
            完成
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useTerminalStore } from '@/stores/terminalStore'
import { storeToRefs } from 'pinia'
import { toast } from 'vue-sonner'
import { computed, ref, onMounted, onUnmounted } from 'vue'

const store = useTerminalStore()
const { connectedTerminals, activeTerminalId, theme } = storeToRefs(store)
const { disconnectTerminal, setActiveTerminal, toggleTheme } = store

const activeTerminal = computed(() => store.activeTerminal)

// --- 分享模态框状态 ---
const showShareModal = ref(false)
const isSharing = ref(false)
const shareError = ref('')
const copySuccess = ref(false)
const shareResult = ref<{ url: string; ttl: number } | null>(null)

interface ShareConfig {
  permission: 'read_only' | 'read_write'
  ttl_minutes: number
}

const shareConfig = ref<ShareConfig>({
  permission: 'read_only',
  ttl_minutes: 30
})

function openShareModal() {
  showShareModal.value = true
  shareError.value = ''
  copySuccess.value = false
  shareResult.value = null
  shareConfig.value = { permission: 'read_only', ttl_minutes: 30 }
}

function closeShareModal() {
  if (!isSharing.value) {
    showShareModal.value = false
  }
}

// 支持按 Esc 关闭
onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
})
onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown)
})

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && showShareModal.value) {
    closeShareModal()
  }
}

async function confirmShare() {
  if (!activeTerminal.value) return

  const sessionId = activeTerminal.value.realSessionId || activeTerminal.value.id
  isSharing.value = true
  shareError.value = ''

  try {
    const url = new URL(`/api/ssh/${activeTerminal.value.hostId}/share`, window.location.origin)
    url.searchParams.set('session_id', sessionId)

    const res = await fetch(url.toString(), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        permission: shareConfig.value.permission,
        ttl_minutes: shareConfig.value.ttl_minutes
      })
    })

    if (!res.ok) {
      const errorText = await res.text()
      throw new Error(errorText || '生成失败')
    }

    const { token } = await res.json()
    const shareUrl = `${window.location.origin}/terminal?share=${token}`
    shareResult.value = { url: shareUrl, ttl: shareConfig.value.ttl_minutes }
  } catch (err) {
    const msg = err instanceof Error ? err.message : '未知错误'
    console.error('[Share] Error:', err)
    shareError.value = msg
    toast.error(`分享失败: ${msg}`)
  } finally {
    isSharing.value = false
  }
}

async function copyShareLink() {
  if (!shareResult.value) return
  try {
    await navigator.clipboard.writeText(shareResult.value.url)
    copySuccess.value = true
    toast.success('链接已复制到剪贴板')
    setTimeout(() => copySuccess.value = false, 2000)
  } catch (err) {
    toast.error('复制失败，请手动复制')
  }
}
</script>

<style scoped>
.terminal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 12px;
  background: #f0f0f0;
  border-bottom: 1px solid #ddd;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  user-select: none;
  height: 40px;
}

.host-tabs {
  display: flex;
  gap: 6px;
  flex: 1;
  overflow-x: auto;
  padding-right: 12px;
  scrollbar-width: thin;
}

.host-tab {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 6px 12px;
  font-size: 14px;
  color: #333;
  cursor: pointer;
  transition: all 0.2s;
  min-width: 100px;
  white-space: nowrap;
  border: 1px solid transparent;
  box-sizing: border-box;
}

.host-tab.active {
  border: #ccc 1px solid;
  border-radius: 4px;
  background-color: #fff;
}

.host-name {
  margin-right: 8px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.btn-close-tab {
  width: 18px;
  height: 18px;
  border: none;
  background: none;
  cursor: pointer;
  opacity: 0.7;
  transition: opacity 0.2s;
  display: flex;
  align-items: center;
  justify-content: center;
  padding-top: 5px;
}

.btn-close-tab:hover .fas {
  color: #ff1800;
}

.controls {
  display: flex;
  gap: 8px;
  margin-left: 12px;
}

.controls button {
  width: 32px;
  height: 32px;
  border: 1px solid #ddd;
  background: white;
  border-radius: 4px;
  cursor: pointer;
  font-size: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
}

.controls button:hover {
  background: #e0e0e0;
  border-color: #999;
}

.btn-share {
  padding: 4px 8px;
  margin-left: 8px;
  font-size: 14px;
  background: #e0e0e0;
  border: none;
  border-radius: 4px;
  cursor: pointer;
}

/* --- 优化版分享模态框 --- */
.share-modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  width: 100vw;
  height: 100vh;
  background: rgba(0, 0, 0, 0.6);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 2000;
  animation: fadeIn 0.2s ease;
}

.share-modal {
  background: #ffffff;
  border-radius: 12px;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
  width: 480px;
  max-width: 95vw;
  overflow: hidden;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px 24px 16px;
  border-bottom: 1px solid #eee;
}

.modal-header h3 {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: #222;
}

.close-btn {
  background: none;
  border: none;
  font-size: 24px;
  cursor: pointer;
  color: #999;
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  transition: background 0.2s;
}

.close-btn:hover {
  background: #f0f0f0;
  color: #333;
}

.modal-body {
  padding: 24px;
}

.form-row {
  margin-bottom: 24px;
}

.form-label {
  display: block;
  margin-bottom: 10px;
  font-weight: 600;
  color: #333;
  font-size: 14px;
}

.radio-group {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.radio-option {
  display: flex;
  align-items: flex-start;
  cursor: pointer;
  padding: 12px;
  border: 1px solid #ddd;
  border-radius: 8px;
  transition: all 0.2s;
}

.radio-option:hover {
  border-color: #0F8FFF;
  background: #f9fbff;
}

.radio-option input[type="radio"] {
  margin-top: 4px;
  margin-right: 12px;
  accent-color: #0F8FFF;
}

.radio-text {
  display: flex;
  flex-direction: column;
}

.radio-text .desc {
  font-size: 13px;
  color: #666;
  margin-top: 2px;
}

.ttl-select {
  width: 100%;
  padding: 10px 12px;
  border: 1px solid #ddd;
  border-radius: 8px;
  font-size: 15px;
  background: white;
}

.ttl-select:focus {
  outline: none;
  border-color: #0F8FFF;
  box-shadow: 0 0 0 2px rgba(15, 143, 255, 0.2);
}

.error-hint {
  color: #d32f2f;
  font-size: 14px;
  margin-top: -12px;
  margin-bottom: 12px;
}

.success-view {
  text-align: center;
}

.success-icon {
  font-size: 48px;
  margin-bottom: 16px;
  color: #4caf50;
}

.success-title {
  font-size: 18px;
  font-weight: 600;
  margin: 0 0 20px;
  color: #222;
}

.link-box {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
}

.link-input {
  flex: 1;
  padding: 10px 12px;
  border: 1px solid #ddd;
  border-radius: 6px;
  font-size: 14px;
  background: #f8f9fa;
  color: #333;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.copy-btn {
  padding: 10px 16px;
  border: none;
  border-radius: 6px;
  background: #0F8FFF;
  color: white;
  font-weight: 500;
  cursor: pointer;
  transition: background 0.2s;
}

.copy-btn:hover:not(.copied) {
  background: #0d7ae0;
}

.copy-btn.copied {
  background: #4caf50;
}

.hint {
  color: #666;
  font-size: 13px;
  margin-top: 8px;
}

.modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 0 24px 24px;
}

.btn {
  padding: 8px 20px;
  border-radius: 6px;
  font-size: 15px;
  font-weight: 500;
  cursor: pointer;
  border: none;
  transition: all 0.2s;
}

.btn.secondary {
  background: #f0f0f0;
  color: #333;
}

.btn.secondary:hover {
  background: #e0e0e0;
}

.btn.primary {
  background: #0F8FFF;
  color: white;
}

.btn.primary:hover:not(:disabled) {
  background: #0d7ae0;
}

.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

@keyframes fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}
</style>