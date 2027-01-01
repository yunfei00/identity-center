<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { BadgeCheck, Monitor, Plus } from '@lucide/vue'
import { call, failure, type Application } from './api'

type Device = {installation:string; created:number}
type License = {
  id:string; name:string; application:string; seats:number; plan:'term'|'subscription'
  expires:number; days:number; expired:boolean; devices:Device[]
}
const props = defineProps<{ apps: Application[]; userId?: string }>()
const path = props.userId ? 'users/'+props.userId+'/licenses' : 'me/licenses'
const items = ref<License[]>([])
const busy = ref(false)
const ready = ref(false)
const localId = ref('')
const terms = ref({application:props.apps[0]?.id,plan:'subscription',seats:1,days:30})
async function refresh() {
  items.value=await call<License[]>(path)
  ready.value=true
}
onMounted(async()=>{
  try {
    if (!props.userId) {
      const saved=localStorage.getItem('ic-installation')
      localId.value=saved || crypto.randomUUID()
      if (!saved) localStorage.setItem('ic-installation',localId.value)
    }
    await refresh()
  } catch(e) { failure(e) }
})
const available = (item:License) => props.apps.some(a=>a.id===item.application) && !item.expired
const bound = (item:License) => item.devices.some(d=>d.installation===localId.value)
async function send(action:string,suffix:string,body?:object) {
  if (busy.value) return
  busy.value=true
  try {
    if (action!=='验证许可') {
      await ElMessageBox.confirm('确认'+action+'？','软件授权',{confirmButtonText:'确定',cancelButtonText:'取消'})
    }
    await call(path+suffix,'POST',body)
    ElMessage.success(action==='验证许可'?'当前浏览器许可有效':'操作已完成')
    await refresh()
  } catch(e) {
    if (e!=='cancel' && e!=='close') failure(e)
  } finally {
    busy.value=false
  }
}
</script>

<template>
  <section class="licences">
    <p v-if="userId" class="muted">在线试用许可与应用角色分别管理。订阅由管理员手动续期。</p>
    <p v-else class="muted">仅标记当前浏览器，不读取硬件信息。切换浏览器或清除站点数据后可手动解绑旧设备。</p>
    <p v-if="!ready" class="empty">正在读取许可…</p>
    <p v-else-if="!items.length" class="empty">尚未分配软件许可</p>
    <article v-for="item in items" :key="item.id">
      <div class="flex items-center gap-2">
        <BadgeCheck/><strong>{{item.name}}</strong>
        <span class="tag ml-auto" :class="{disabled:item.expired}">{{item.expired?'已到期':item.plan==='term'?'定期许可':'订阅许可'}}</span>
      </div>
      <p>{{new Date(item.expires*1000).toLocaleString('zh-CN',{hour12:false})}} 到期 · 设备 {{item.devices.length}} / {{item.seats}}</p>
      <div class="flex items-center gap-2" v-for="d in item.devices" :key="d.installation">
        <Monitor/>{{d.installation===localId?'当前浏览器':'设备 '+d.installation.slice(0,8)}}
        <small>{{new Date(d.created*1000).toLocaleDateString('zh-CN')}} 绑定</small>
        <button v-if="!userId" class="action ml-auto" :disabled="busy"
          @click="send('解除此设备绑定','/'+item.id+'/devices/'+d.installation+'/remove')">解绑</button>
      </div>
      <div class="actions mt-3" v-if="userId">
        <button v-if="item.plan==='subscription'" :disabled="busy"
          @click="send('续期 '+item.days+' 天','/'+item.id+'/renew',{expires:item.expires})">续期 {{item.days}} 天</button>
        <button class="danger" :disabled="busy" @click="send('撤销许可并清除绑定','/'+item.id+'/revoke',{expires:item.expires})">撤销许可</button>
      </div>
      <div v-else class="mt-3">
        <small v-if="!available(item)">请检查有效期和应用权限</small>
        <button v-else-if="bound(item)" :disabled="busy" class="action"
          @click="send('验证许可','/'+item.id+'/devices/'+localId+'/check')">验证许可</button>
        <button v-else class="action" :disabled="busy || item.devices.length>=item.seats"
          @click="send('绑定当前浏览器','/'+item.id+'/devices/'+localId+'/bind')">
          {{item.devices.length>=item.seats?'设备名额已满':'绑定当前浏览器'}}
        </button>
      </div>
    </article>
    <form v-if="userId && ready" class="editor" @submit.prevent="send('签发 '+terms.days+' 天的软件许可','',terms)">
      <div class="flex gap-4">
        <label>应用<select v-model="terms.application" required>
          <option v-for="a in apps" :key="a.id" :value="a.id" :disabled="items.some(i=>i.application===a.id)">{{a.name}}</option>
        </select></label>
        <label>方案<select v-model="terms.plan"><option value="term">定期</option><option value="subscription">订阅</option></select></label>
      </div>
      <div class="flex gap-4">
        <label>有效天数<input required type="number" min="1" max="3660" v-model.number="terms.days"></label>
        <label>设备名额<input required type="number" min="1" max="50" v-model.number="terms.seats"></label>
      </div>
      <button class="primary mt-3" :disabled="busy || !terms.application || items.some(i=>i.application===terms.application)"><Plus/>签发许可</button>
    </form>
  </section>
</template>

<style scoped>
article{padding:16px 0;border-bottom:1px solid var(--line);margin-bottom:8px}
article p{color:var(--soft);margin:8px 0;font-size:13px}
article>div{flex-wrap:wrap}
select{display:block;border:1px solid #d7dfea;border-radius:8px;width:100%;padding:9px;margin-top:6px}
</style>
