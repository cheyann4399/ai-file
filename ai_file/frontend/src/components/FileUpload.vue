<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElUpload } from 'element-plus'
import type { UploadRequestOptions } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import { getFiles, uploadFile, type FileListItem } from '../api'

const fileList = ref<FileListItem[]>([])
const loading = ref(false)
const uploadProgress = ref(0)
const isUploading = ref(false)

const statusText: Record<string, string> = {
  done: '处理完成',
  uploaded: '处理完成',
  processing: '处理中',
  pending: '待处理',
  failed: '处理失败',
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function formatTime(iso: string): string {
  if (!iso) return '-'
  try {
    const d = new Date(iso)
    return d.toLocaleString('zh-CN')
  } catch {
    return iso
  }
}

async function fetchFileList() {
  loading.value = true
  try {
    fileList.value = await getFiles()
  } catch (e) {
    ElMessage.error('获取文件列表失败')
    console.error(e)
  } finally {
    loading.value = false
  }
}

async function customUpload(options: UploadRequestOptions) {
  const file = options.file as File
  isUploading.value = true
  uploadProgress.value = 0

  try {
    await uploadFile(file, (percent) => {
      uploadProgress.value = percent
    })
    ElMessage.success(`文件 ${file.name} 上传成功`)
    await fetchFileList()
    options.onSuccess?.({} as any)
  } catch (e: any) {
    const msg = e?.response?.data?.detail ?? e?.message ?? '上传失败'
    ElMessage.error(typeof msg === 'string' ? msg : JSON.stringify(msg))
    options.onError?.(e)
  } finally {
    isUploading.value = false
    uploadProgress.value = 0
  }
}

const ALLOWED_EXT = ['.txt', '.pdf', '.docx', '.xlsx', '.xls', '.csv']

function beforeUpload(file: File): boolean {
  const ext = '.' + (file.name.split('.').pop() ?? '').toLowerCase()
  if (!ALLOWED_EXT.includes(ext)) {
    ElMessage.error('支持格式：TXT、PDF、Word、Excel、CSV')
    return false
  }
  if (file.size > 100 * 1024 * 1024) {
    ElMessage.error('单文件最大 100MB')
    return false
  }
  return true
}

onMounted(() => {
  fetchFileList()
})
</script>

<template>
  <section class="file-upload-section">
    <h3 class="section-title">文档上传与管理</h3>

    <ElUpload
      class="upload-area"
      drag
      :auto-upload="true"
      :show-file-list="false"
      :http-request="customUpload"
      :before-upload="beforeUpload"
      :disabled="isUploading"
      accept=".txt,.pdf,.docx,.xlsx,.xls,.csv"
    >
      <div class="upload-inner">
        <el-icon class="upload-icon"><UploadFilled /></el-icon>
        <p class="upload-text">将文件拖到此处，或<em>点击上传</em></p>
        <p class="upload-hint">支持 TXT、PDF、Word、Excel、CSV，单文件最大 100MB</p>
      </div>
    </ElUpload>

    <div v-if="isUploading" class="progress-wrap">
      <el-progress :percentage="uploadProgress" :stroke-width="8" />
    </div>

    <div class="file-list-wrap">
      <h4>已上传文件</h4>
      <el-table
        v-loading="loading"
        :data="fileList"
        stripe
        style="width: 100%"
        max-height="280"
      >
        <el-table-column prop="original_filename" label="文件名" min-width="180" />
        <el-table-column label="大小" width="100">
          <template #default="{ row }">
            {{ formatSize(row.size) }}
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'done' || row.status === 'uploaded' ? 'success' : row.status === 'failed' ? 'danger' : 'warning'" size="small">
              {{ statusText[row.status] ?? row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="上传时间" width="180">
          <template #default="{ row }">
            {{ formatTime(row.created_at) }}
          </template>
        </el-table-column>
      </el-table>
    </div>
  </section>
</template>

<style scoped>
.file-upload-section {
  padding: 1.5rem;
  border-radius: 8px;
  background: #fff;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.section-title {
  margin: 0 0 1rem;
  font-size: 18px;
}

.upload-area {
  width: 100%;
}

.upload-area :deep(.el-upload) {
  width: 100%;
}

.upload-area :deep(.el-upload-dragger) {
  width: 100%;
}

.upload-inner {
  padding: 2rem;
}

.upload-icon {
  font-size: 48px;
  color: #909399;
  margin-bottom: 0.5rem;
}

.upload-text {
  margin: 0 0 0.25rem;
  font-size: 14px;
  color: #606266;
}

.upload-text em {
  color: var(--el-color-primary);
  font-style: normal;
}

.upload-hint {
  margin: 0;
  font-size: 12px;
  color: #909399;
}

.progress-wrap {
  margin-top: 1rem;
  padding: 0 0.5rem;
}

.file-list-wrap {
  margin-top: 1.5rem;
}

.file-list-wrap h4 {
  margin: 0 0 0.75rem;
  font-size: 14px;
  color: #606266;
}
</style>
