<!-- src/components/HostModal.vue -->
<template>
  <Teleport to="body">
    <div class="modal" v-show="modelValue" @click.self="close">
      <div class="modal-overlay"></div>
      <div class="modal-content">
        <div class="modal-header">
          <h3>{{ isEdit ? '编辑主机' : '添加主机' }}</h3>
          <button class="modal-close" @click="close" aria-label="关闭">&times;</button>
        </div>
        <div class="modal-body">
          <HostForm :host="host" @save="onSave" />
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted } from 'vue'
import HostForm from './AddHost.vue'

const props = defineProps<{
  modelValue: boolean
  host?: any
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
  (e: 'save', host: any): void
}>()

const isEdit = computed(() => !!props.host)

const onSave = (savedHost: any) => {
  emit('save', savedHost)
  emit('update:modelValue', false)
}

const close = () => {
  emit('update:modelValue', false)
}

const handleKeydown = (e: KeyboardEvent) => {
  if (e.key === 'Escape' && props.modelValue) {
    close()
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown)
})
</script>

<style scoped>
.modal {
  position: fixed;
  inset: 0;
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 1050;
  cursor: pointer;
}

.modal-overlay {
  position: absolute;
  inset: 0;
  background: rgba(0, 0, 0, 0.4);
  backdrop-filter: blur(3px);
  -webkit-backdrop-filter: blur(3px);
}

.modal-content {
  position: relative;
  width: 480px;
  max-width: 95vw;
  max-height: 85vh;
  background: #fff;
  border-radius: 14px;
  box-shadow: 0 12px 40px -8px rgba(0, 0, 0, 0.25);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  animation: modalFadeIn 0.2s cubic-bezier(0.25, 0.46, 0.45, 0.94);
}

@keyframes modalFadeIn {
  from {
    opacity: 0;
    transform: scale(0.96);
  }
  to {
    opacity: 1;
    transform: scale(1);
  }
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px 24px 16px;
  border-bottom: 1px solid #f1f1f1;
  background: #fafafa;
}

.modal-header h3 {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: #1f1f1f;
}

.modal-close {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  background: none;
  border: none;
  font-size: 24px;
  color: #888;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s ease;
}
.modal-close:hover {
  background: #f0f0f0;
  color: #333;
}

.modal-body {
  padding: 10px 0px 24px 24px;
  margin-right: 10px;
  overflow-y: auto;
  flex: 1;
  scrollbar-width: thin;
  scrollbar-color: #ccc transparent;
}
.modal-body::-webkit-scrollbar {
  width: 6px;
}
.modal-body::-webkit-scrollbar-thumb {
  background: #ccc;
  border-radius: 3px;
}
</style>