<!-- src/components/TagInput.vue -->
<template>
  <div class="tag-input">
    <div class="tags">
      <span
          v-for="(tag, index) in localTags"
          :key="index"
          class="tag"
      >
        {{ tag }}
        <button @click="removeTag(index)">×</button>
      </span>
    </div>
    <input
        v-model="inputValue"
        @keyup.enter="addTag"
        @blur="addTag"
        placeholder="输入标签后按回车"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'

const props = defineProps<{
  modelValue: string[]
}>()

const emit = defineEmits(['update:modelValue'])

const inputValue = ref('')
const localTags = ref<string[]>([])

// 同步外部值
watch(() => props.modelValue, (val) => {
  localTags.value = [...val]
}, { immediate: true })

const addTag = () => {
  const tag = inputValue.value.trim()
  if (tag && !localTags.value.includes(tag)) {
    localTags.value.push(tag)
    emit('update:modelValue', [...localTags.value])
  }
  inputValue.value = ''
}

const removeTag = (index: number) => {
  localTags.value.splice(index, 1)
  emit('update:modelValue', [...localTags.value])
}
</script>

<style scoped>
.tag-input {
  display: flex;
  flex-direction: column;
}

.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-bottom: 4px;
}

.tag {
  padding: 2px 6px;
  background: #007acc;
  color: white;
  border-radius: 4px;
  font-size: 12px;
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.tag button {
  background: none;
  border: none;
  color: white;
  font-weight: bold;
  cursor: pointer;
  font-size: 12px;
  padding: 0 0 0 4px;
}

input {
  padding: 8px;
  border: 1px solid #ddd;
  border-radius: 4px;
  font-size: 14px;
}
</style>