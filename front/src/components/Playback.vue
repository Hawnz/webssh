<!-- src/components/Playback.vue -->
<template>
  <div class="playback">
    <div class="header">
      <h3>会话回放</h3>
      <button @click="fetchRecordings" class="refresh-btn" :disabled="loading">
        {{ loading ? '刷新中...' : '刷新' }}
      </button>
    </div>

    <div v-if="recordings.length > 0" class="recording-list">
      <div
          v-for="rec in recordings"
          :key="rec.id"
          class="recording-item"
      >
        <div class="recording-info" @click="playRecording(rec)">
          <div class="recording-title">
            <span class="recording-host">{{ rec.host_name || '未知主机' }}</span>
            <span class="recording-dim">{{ rec.cols }}x{{ rec.rows }}</span>
          </div>
          <div class="recording-meta">
            <span>{{ formatDate(rec.created_at) }}</span>
            <span>{{ formatDuration(rec.duration_seconds) }}</span>
            <span>{{ formatSize(rec.size_bytes) }}</span>
          </div>
        </div>
        <button
            class="btn-delete"
            @click.stop="deleteRecording(rec.id)"
            title="删除"
        >
          删除
        </button>
      </div>
    </div>

    <div v-else-if="loading" class="state">正在加载录像...</div>
    <div v-else class="state">暂无录像，连接主机后自动录制。</div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useTerminalStore } from '@/stores/terminalStore'

const store = useTerminalStore()

interface Recording {
  id: number
  session_id: string
  host_id: number | null
  host_name: string | null
  filename: string
  size_bytes: number
  duration_seconds: number
  cols: number
  rows: number
  created_at: string
}

const recordings = ref<Recording[]>([])
const loading = ref(false)

onMounted(() => {
  fetchRecordings()
})

const fetchRecordings = async () => {
  loading.value = true
  try {
    const res = await fetch('/api/recordings/')
    if (!res.ok) throw new Error('获取录像失败')
    recordings.value = await res.json()
  } catch (err: any) {
    store.addLog(`❌ 获取录像失败: ${err.message}`)
    console.error('Fetch recordings error:', err)
  } finally {
    loading.value = false
  }
}

const playRecording = (rec: Recording) => {
  store.connectPlayback(rec)
}

const deleteRecording = async (id: number) => {
  if (!confirm('确定要删除这个录像吗？')) return

  try {
    const res = await fetch(`/api/recordings/${id}`, { method: 'DELETE' })
    if (!res.ok) throw new Error('删除失败')

    recordings.value = recordings.value.filter(r => r.id !== id)
    store.addLog(`✅ 删除录像: ID=${id}`)
  } catch (err: any) {
    store.addLog(`❌ 删除录像失败: ${err.message}`)
    alert('删除失败')
  }
}

const formatDate = (value: string) => {
  return new Date(value).toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

const formatDuration = (seconds: number) => {
  if (!seconds || seconds <= 0) return '0s'
  const m = Math.floor(seconds / 60)
  const s = Math.floor(seconds % 60)
  if (m > 0) return `${m}分${s}秒`
  return `${s}秒`
}

const formatSize = (bytes: number) => {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}
</script>

<style scoped>
.playback {
  padding: 12px;
  color: #444;
  height: 100%;
  display: flex;
  flex-direction: column;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.header h3 {
  margin: 0;
  font-size: 18px;
}

.refresh-btn {
  padding: 8px 12px;
  background: #0077cc;
  color: white;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-size: 14px;
}

.refresh-btn:hover:not(:disabled) {
  background: #005fa3;
}

.refresh-btn:disabled {
  opacity: 0.7;
  cursor: not-allowed;
}

.recording-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.recording-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px;
  border: 1px solid #eee;
  border-radius: 6px;
  background: white;
  cursor: pointer;
  transition: background 0.2s, border-color 0.2s;
}

.recording-item:hover {
  background: #f5f5f5;
  border-color: #0077cc;
}

.recording-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  flex: 1;
}

.recording-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
}

.recording-host {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.recording-dim {
  font-size: 12px;
  color: #666;
  background: #eee;
  padding: 1px 6px;
  border-radius: 4px;
  white-space: nowrap;
}

.recording-meta {
  font-size: 12px;
  color: #888;
  display: flex;
  gap: 12px;
}

.btn-delete {
  padding: 5px 12px;
  border-radius: 4px;
  border: 1px solid #ddd;
  background: white;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  color: #1a1a1a;
  cursor: pointer;
  font-size: 13px;
}

.btn-delete:hover {
  background: #eaeaea;
}

.state {
  text-align: center;
  color: #999;
  padding: 40px 0;
  flex: 1;
}
</style>
