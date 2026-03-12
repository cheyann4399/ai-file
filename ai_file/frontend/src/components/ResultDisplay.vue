<script setup lang="ts">
import { computed } from 'vue'
import { ElMessage } from 'element-plus'
import type { QuerySource } from '../api'

const props = defineProps<{
  status: 'idle' | 'searching' | 'processing' | 'done' | 'error'
  answer: string
  sources: QuerySource[]
  elapsedSeconds: number | null
  message: string
}>()

const hasResult = computed(() => props.status === 'done' && !!props.answer)

async function handleCopy() {
  try {
    await navigator.clipboard.writeText(props.answer || '')
    ElMessage.success('已复制查询结果')
  } catch {
    ElMessage.error('复制失败，请手动选择文本复制')
  }
}
</script>

<template>
  <section class="result-section">
    <h3 class="section-title">查询结果与溯源</h3>

    <!-- 初始空状态 -->
    <div v-if="status === 'idle'" class="placeholder">
      <p>在右侧输入你的问题并点击查询，这里将展示分析结果和数据来源。</p>
    </div>

    <!-- 检索中 / 处理中状态 -->
    <div v-else-if="status === 'searching' || status === 'processing'" class="loading-wrap">
      <el-result
        :icon="'info'"
        :title="status === 'searching' ? '检索中…' : '处理中…'"
        :sub-title="
          status === 'searching'
            ? '正在为你匹配文档中的相关片段，请稍候…'
            : '已完成检索，正在结合参考片段生成精准答案…'
        "
      >
        <template #icon>
          <el-icon class="spinner">
            <i class="el-icon-loading" />
          </el-icon>
        </template>
      </el-result>
    </div>

    <!-- 错误状态 -->
    <div v-else-if="status === 'error'" class="error-wrap">
      <el-result
        icon="error"
        title="查询失败"
        :sub-title="message || answer || '查询过程中出现错误，请稍后重试。'"
      />
    </div>

    <!-- 成功结果 -->
    <div v-else-if="hasResult" class="result-wrap">
      <div class="answer-header">
        <h4>核心答案</h4>
        <div class="answer-meta">
          <span v-if="elapsedSeconds !== null" class="elapsed">耗时：{{ elapsedSeconds.toFixed(2) }} 秒</span>
          <el-button size="small" type="primary" text @click="handleCopy">复制结果</el-button>
        </div>
      </div>
      <div class="answer-content">
        <p class="answer-text">
          {{ answer }}
        </p>
      </div>

      <div class="sources-wrap" v-if="sources && sources.length">
        <h4>数据来源与相关片段</h4>
        <el-timeline>
          <el-timeline-item
            v-for="(s, idx) in sources"
            :key="idx"
            :timestamp="s.file_name"
            placement="top"
          >
            <div class="snippet-card">
              <pre class="snippet">{{ s.snippet }}</pre>
            </div>
          </el-timeline-item>
        </el-timeline>
      </div>
    </div>

    <!-- done 但无答案的兜底状态 -->
    <div v-else class="placeholder">
      <p>未生成有效答案，请尝试调整查询表述，或检查是否已上传并处理相关文档。</p>
    </div>
  </section>
</template>

<style scoped>
.result-section {
  padding: 1.5rem;
  border-radius: 8px;
  background: #ffffff;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.section-title {
  margin: 0 0 1rem;
  font-size: 18px;
}

.placeholder {
  padding: 1.5rem;
  border-radius: 8px;
  background: #f5f7fa;
  color: #909399;
  font-size: 14px;
}

.loading-wrap,
.error-wrap {
  padding: 1rem 0;
}

.spinner {
  font-size: 32px;
  color: var(--el-color-primary);
}

.result-wrap {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.answer-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.answer-header h4 {
  margin: 0;
  font-size: 16px;
}

.answer-meta {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  font-size: 13px;
  color: #909399;
}

.answer-content {
  padding: 1rem;
  border-radius: 6px;
  background: #f8f9fb;
}

.answer-text {
  margin: 0;
  font-size: 14px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.sources-wrap h4 {
  margin: 0 0 0.75rem;
  font-size: 15px;
}

.snippet-card {
  padding: 0.75rem 1rem;
  border-radius: 6px;
  background: #f9fafc;
  border: 1px solid #ebeef5;
}

.snippet {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  font-size: 13px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', 'Courier New',
    monospace;
}

.elapsed {
  color: #909399;
}
</style>

