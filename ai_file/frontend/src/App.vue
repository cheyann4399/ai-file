<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  getHealth,
  getConfigStatus,
  runQuery,
  getQueryHistory,
  clearQueryHistory as apiClearQueryHistory,
  type QuerySource,
  type QueryHistoryItem,
} from './api'
import FileUpload from './components/FileUpload.vue'
import ApiConfig from './components/ApiConfig.vue'
import QueryInput from './components/QueryInput.vue'
import ResultDisplay from './components/ResultDisplay.vue'

const backendStatus = ref<'unknown' | 'ok' | 'error'>('unknown')
const backendMessage = ref('后端连通性检测中...')
const apiConfigured = ref(false)
const apiConfigVisible = ref(false)

type QueryStatus = 'idle' | 'searching' | 'processing' | 'done' | 'error'
const queryStatus = ref<QueryStatus>('idle')
const querying = ref(false)
const answer = ref('')
const sources = ref<QuerySource[]>([])
const elapsedSeconds = ref<number | null>(null)
const errorMessage = ref('')

interface HistoryItem {
  query: string
  time: string
}

const history = ref<HistoryItem[]>([])

async function loadHistory() {
  try {
    const items: QueryHistoryItem[] = await getQueryHistory(10)
    history.value = items.map((it) => ({
      query: it.query,
      time: new Date(it.created_at).toLocaleString('zh-CN'),
    }))
  } catch (e) {
    console.error('加载历史查询失败', e)
  }
}

async function fetchApiStatus() {
  try {
    const data = await getConfigStatus()
    apiConfigured.value = data.configured
  } catch {
    apiConfigured.value = false
  }
}

async function handleQuerySubmit(text: string) {
  if (!apiConfigured.value) {
    ElMessage.warning('请先完成大模型 API 配置')
    return
  }
  queryStatus.value = 'searching'
  querying.value = true
  answer.value = ''
  sources.value = []
  elapsedSeconds.value = null
  errorMessage.value = ''

  // 前端模拟状态流转：先显示检索中，再显示处理中，最终根据后端结果展示 done/error
  setTimeout(() => {
    if (querying.value && queryStatus.value === 'searching') {
      queryStatus.value = 'processing'
    }
  }, 1500)

  try {
    const res = await runQuery(text)
    // 后端目前只返回 done / error；前端维持自己的 searching/processing 过渡状态
    if (res.status === 'error') {
      queryStatus.value = 'error'
      errorMessage.value = res.message || res.answer || '查询失败'
      answer.value = res.answer
    } else {
      queryStatus.value = 'done'
      answer.value = res.answer
      sources.value = res.sources || []
      elapsedSeconds.value = typeof res.elapsed_seconds === 'number' ? res.elapsed_seconds : null
    }
    // 查询结束后重新拉取一次历史记录（后端已记录）
    await loadHistory()
  } catch (e: any) {
    queryStatus.value = 'error'
    const msg = e?.response?.data?.detail ?? e?.message ?? '查询失败'
    errorMessage.value = typeof msg === 'string' ? msg : JSON.stringify(msg)
    ElMessage.error(errorMessage.value)
  } finally {
    querying.value = false
  }
}

async function clearHistory() {
  try {
    await apiClearQueryHistory()
    history.value = []
    ElMessage.success('历史记录已清空')
  } catch (e) {
    console.error(e)
    ElMessage.error('清空历史记录失败')
  }
}

onMounted(async () => {
  try {
    const data = await getHealth()
    backendStatus.value = 'ok'
    backendMessage.value = `后端已连通：${data.status ?? 'ok'}`
    ElMessage.success('后端 /health 接口访问成功')
  } catch (error) {
    backendStatus.value = 'error'
    backendMessage.value = '后端 /health 接口访问失败，请确认后端已启动'
    ElMessage.error('后端 /health 接口访问失败')
    console.error(error)
  }
  await fetchApiStatus()
  await loadHistory()
})
</script>

<template>
  <div class="app-wrapper">
    <header class="navbar">
      <div class="nav-left">
        <span class="logo">智能文档数据分析</span>
      </div>
      <div class="nav-right">
        <el-tag :type="apiConfigured ? 'success' : 'info'" size="small" class="api-status">
          {{ apiConfigured ? 'API 已配置' : 'API 未配置' }}
        </el-tag>
        <el-button type="primary" size="small" @click="apiConfigVisible = true">
          API 配置
        </el-button>
      </div>
    </header>

    <main class="app">
      <section class="hero">
        <h1 class="title">智能文档数据分析查询</h1>
        <p class="subtitle">上传文档 · 配置 API · 自然语言查询 · 可溯源结果</p>
      </section>

      <section class="main-grid">
        <div class="left-column">
          <FileUpload />

          <section class="status-card">
            <h2>后端健康检查</h2>
            <p :class="['status-text', backendStatus]">
              {{ backendMessage }}
            </p>
            <p class="hint">
              如需验证：请在终端运行 <code>uvicorn main:app --reload</code> 并确保监听在
              <code>http://localhost:8000</code>。
            </p>
          </section>
        </div>

        <div class="right-column">
          <QueryInput :api-configured="apiConfigured" :loading="querying" @submit="handleQuerySubmit" />

          <ResultDisplay
            :status="queryStatus"
            :answer="answer"
            :sources="sources"
            :elapsed-seconds="elapsedSeconds"
            :message="errorMessage"
          />

          <section class="history-card">
            <div class="history-header">
              <h3>历史查询</h3>
              <el-button size="small" text type="danger" @click="clearHistory" :disabled="!history.length">
                清空
              </el-button>
            </div>
            <div v-if="!history.length" class="history-empty">
              暂无历史查询，将自动保留最近 10 条问题。
            </div>
            <el-timeline v-else class="history-list">
              <el-timeline-item
                v-for="(item, idx) in history"
                :key="idx"
                :timestamp="item.time"
                placement="top"
              >
                <div class="history-item">
                  {{ item.query }}
                </div>
              </el-timeline-item>
            </el-timeline>
          </section>
        </div>
      </section>
    </main>

    <ApiConfig v-model="apiConfigVisible" @success="fetchApiStatus" />
  </div>
</template>

<style scoped>
.app-wrapper {
  min-height: 100vh;
  background: #f5f7fa;
}

.navbar {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  height: 56px;
  padding: 0 1.5rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #fff;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.06);
  z-index: 100;
}

.nav-left .logo {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.nav-right {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.api-status {
  margin-right: 0.25rem;
}

.app {
  padding: calc(56px + 2rem) 2rem 2rem;
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
  background: #f5f7fa;
  box-sizing: border-box;
}

.hero .title {
  margin: 0;
  font-size: 24px;
  font-weight: 600;
}

.hero .subtitle {
  margin-top: 0.5rem;
  color: #909399;
}

.main-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, 1.4fr);
  gap: 1.5rem;
  align-items: flex-start;
}

.left-column,
.right-column {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.status-card {
  padding: 1.5rem;
  border-radius: 8px;
  background: #ffffff;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.status-card h2 {
  margin: 0 0 1rem;
  font-size: 18px;
}

.status-text {
  margin: 0 0 0.5rem;
}

.status-text.ok {
  color: #67c23a;
}

.status-text.error {
  color: #f56c6c;
}

.hint {
  margin: 0;
  font-size: 13px;
  color: #a8abb2;
}

code {
  background: #f2f2f3;
  padding: 0.1rem 0.25rem;
  border-radius: 3px;
}

.history-card {
  padding: 1.25rem 1.5rem;
  border-radius: 8px;
  background: #ffffff;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.history-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 0.75rem;
}

.history-header h3 {
  margin: 0;
  font-size: 16px;
}

.history-empty {
  font-size: 13px;
  color: #909399;
}

.history-list {
  max-height: 220px;
  overflow: auto;
}

.history-item {
  font-size: 13px;
  color: #606266;
}

@media (max-width: 1200px) {
  .main-grid {
    grid-template-columns: 1fr;
  }
}
</style>
