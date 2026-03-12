<script setup lang="ts">
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { verifyConfig, saveConfig } from '../api'

const visible = defineModel<boolean>({ default: false })

const vendor = ref('qwen')
const apiKey = ref('')
const secretKey = ref('')
const showApiKey = ref(false)
const showSecretKey = ref(false)
const verifying = ref(false)
const saving = ref(false)

const vendorOptions = [
  { label: '阿里云通义千问', value: 'qwen' },
  { label: '百度文心一言', value: 'wenxin' },
]

const needSecretKey = computed(() => vendor.value === 'wenxin')

const apiKeyPlaceholder = computed(() =>
  vendor.value === 'qwen' ? '请输入 DashScope API Key（sk-xxx）' : '请输入 API Key'
)

const emit = defineEmits<{
  success: []
}>()

async function handleVerify() {
  if (!apiKey.value.trim()) {
    ElMessage.warning(vendor.value === 'qwen' ? '请填写 API Key' : '请填写 API Key 和 Secret Key')
    return
  }
  if (vendor.value === 'wenxin' && !secretKey.value.trim()) {
    ElMessage.warning('文心一言需填写 Secret Key')
    return
  }
  verifying.value = true
  try {
    const res = await verifyConfig({
      vendor: vendor.value,
      api_key: apiKey.value.trim(),
      secret_key: secretKey.value.trim(),
    })
    if (res.success) {
      ElMessage.success(res.message)
    } else {
      ElMessage.error(res.message)
    }
  } catch (e: unknown) {
    const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? '校验失败'
    ElMessage.error(typeof msg === 'string' ? msg : JSON.stringify(msg))
  } finally {
    verifying.value = false
  }
}

async function handleSave() {
  if (!apiKey.value.trim()) {
    ElMessage.warning(vendor.value === 'qwen' ? '请填写 API Key' : '请填写 API Key 和 Secret Key')
    return
  }
  if (vendor.value === 'wenxin' && !secretKey.value.trim()) {
    ElMessage.warning('文心一言需填写 Secret Key')
    return
  }
  saving.value = true
  try {
    const res = await saveConfig({
      vendor: vendor.value,
      api_key: apiKey.value.trim(),
      secret_key: secretKey.value.trim(),
    })
    if (res.success) {
      ElMessage.success('API 配置成功')
      visible.value = false
      apiKey.value = ''
      secretKey.value = ''
      emit('success')
    } else {
      ElMessage.error(res.message)
    }
  } catch (e: unknown) {
    const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? '保存失败'
    ElMessage.error(typeof msg === 'string' ? msg : JSON.stringify(msg))
  } finally {
    saving.value = false
  }
}

function handleClose() {
  apiKey.value = ''
  secretKey.value = ''
}
</script>

<template>
  <el-dialog
    v-model="visible"
    title="大模型 API 配置"
    width="480px"
    :close-on-click-modal="false"
    @close="handleClose"
  >
    <el-form label-width="100px">
      <el-form-item label="厂商">
        <el-select v-model="vendor" placeholder="请选择" style="width: 100%">
          <el-option
            v-for="opt in vendorOptions"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </el-select>
      </el-form-item>

      <el-form-item :label="vendor === 'qwen' ? 'API Key' : 'API Key'">
        <el-input
          v-model="apiKey"
          :placeholder="apiKeyPlaceholder"
          :type="showApiKey ? 'text' : 'password'"
          show-password
          clearable
          maxlength="200"
          show-word-limit
        />
      </el-form-item>

      <el-form-item v-if="needSecretKey" label="Secret Key">
        <el-input
          v-model="secretKey"
          placeholder="请输入 Secret Key"
          :type="showSecretKey ? 'text' : 'password'"
          show-password
          clearable
          maxlength="200"
          show-word-limit
        />
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" :loading="verifying" @click="handleVerify">
        校验配置
      </el-button>
      <el-button type="success" :loading="saving" @click="handleSave">
        保存配置
      </el-button>
    </template>
  </el-dialog>
</template>
