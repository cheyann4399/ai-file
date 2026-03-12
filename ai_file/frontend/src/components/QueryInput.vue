<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage } from 'element-plus'

const props = defineProps<{
  apiConfigured: boolean
  loading: boolean
}>()

const emit = defineEmits<{
  (e: 'submit', query: string): void
}>()

const query = ref('')

function handleSubmit() {
  const text = query.value.trim()
  if (!text) {
    ElMessage.warning('请输入查询内容，例如：九月销量最高的产品')
    return
  }
  if (!props.apiConfigured) {
    ElMessage.warning('请先完成大模型 API 配置')
    return
  }
  emit('submit', text)
}
</script>

<template>
  <section class="query-section">
    <h3 class="section-title">自然语言查询</h3>
    <div class="input-row">
      <el-input
        v-model="query"
        class="query-input"
        size="large"
        placeholder="例如：九月销量最高的产品、第三季度回款金额和销售额、找出所有超过100万的交易"
        :maxlength="200"
        show-word-limit
        @keyup.enter="handleSubmit"
      />
      <el-button
        class="query-button"
        type="primary"
        size="large"
        :disabled="!apiConfigured || loading"
        :loading="loading"
        @click="handleSubmit"
      >
        查询
      </el-button>
    </div>
    <p class="hint">
      {{ apiConfigured ? '支持中文自然语言查询，将自动结合已处理文档进行分析。' : '请先在右上角完成 API 配置后再进行查询。' }}
    </p>
  </section>
</template>

<style scoped>
.query-section {
  padding: 1.5rem;
  border-radius: 8px;
  background: #ffffff;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.section-title {
  margin: 0 0 1rem;
  font-size: 18px;
}

.input-row {
  display: flex;
  gap: 0.75rem;
  align-items: center;
}

.query-input {
  flex: 1;
}

.query-button {
  white-space: nowrap;
}

.hint {
  margin-top: 0.75rem;
  font-size: 13px;
  color: #909399;
}
</style>

