import axios from 'axios'

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
  timeout: 10000,
})

/** 上传接口超时延长，支持大文件 */
const uploadClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
  timeout: 120000,
})

export const getHealth = async () => {
  const response = await apiClient.get('/health')
  return response.data
}

export interface FileListItem {
  id: number
  original_filename: string
  size: number
  status: string
  created_at: string
}

export const getFiles = async (): Promise<FileListItem[]> => {
  const response = await apiClient.get<FileListItem[]>('/files')
  return response.data
}

export interface UploadResponse {
  id: number
  original_filename: string
  size: number
  status: string
  stored_path: string
  text_preview?: string
}

export const uploadFile = async (
  file: File,
  onProgress?: (percent: number) => void
): Promise<UploadResponse> => {
  const formData = new FormData()
  formData.append('file', file)
  const response = await uploadClient.post<UploadResponse>('/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (e) => {
      if (e.total && e.total > 0 && onProgress) {
        onProgress(Math.round((e.loaded / e.total) * 100))
      }
    },
  })
  return response.data
}

export interface ConfigStatus {
  configured: boolean
  vendor?: string
}

export const getConfigStatus = async (): Promise<ConfigStatus> => {
  const response = await apiClient.get<ConfigStatus>('/api/config/status')
  return response.data
}

export interface ConfigVerifyRequest {
  vendor: string
  api_key: string
  secret_key?: string
}

export interface ConfigResponse {
  success: boolean
  message: string
}

export const verifyConfig = async (body: ConfigVerifyRequest): Promise<ConfigResponse> => {
  const response = await apiClient.post<ConfigResponse>('/api/config/verify', body)
  return response.data
}

export const saveConfig = async (body: ConfigVerifyRequest): Promise<ConfigResponse> => {
  const response = await apiClient.post<ConfigResponse>('/api/config', body)
  return response.data
}

// RAG 查询相关类型与接口
export interface QuerySource {
  file_name: string
  snippet: string
}

export interface QueryResponse {
  status: 'done' | 'error' | string
  answer: string
  sources: QuerySource[]
  elapsed_seconds: number
  message: string
}

export const runQuery = async (query: string): Promise<QueryResponse> => {
  const response = await apiClient.post<QueryResponse>('/query', { query })
  return response.data
}

// 查询历史
export interface QueryHistoryItem {
  id: number
  query: string
  status: string
  answer_preview: string
  created_at: string
}

export interface QueryHistoryResponse {
  items: QueryHistoryItem[]
}

export const getQueryHistory = async (limit = 10): Promise<QueryHistoryItem[]> => {
  const response = await apiClient.get<QueryHistoryResponse>('/query/history', {
    params: { limit },
  })
  return response.data.items
}

export const clearQueryHistory = async (): Promise<void> => {
  await apiClient.delete('/query/history')
}

export default apiClient
