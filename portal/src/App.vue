<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElDialog, ElMessage, ElMessageBox } from 'element-plus'
import {
  LayoutDashboard, Users, Blocks, Building2, ScrollText, LogOut, UserRound,
  Plus, Search, ChevronLeft, ChevronRight, ArrowUpRight, ShieldCheck, RefreshCw,
  Menu, PanelLeftClose, Link2, Fingerprint, SlidersHorizontal, KeyRound, Check
} from '@lucide/vue'
import mark from '../../themes/summit/login/resources/mark.svg'
import Licenses from './Licenses.vue'
import { call, failure } from './api'
import type { Person, Application, Department, Profile, RecordItem, Mapping } from './api'

const me = ref<Profile>()
const problem = ref('')
const page = ref('home')
const open = ref(false)
const loading = ref(false)
const saving = ref(false)
const navigation = [
  { key:'home', label:'工作台', icon:LayoutDashboard },
  { key:'users', label:'用户管理', icon:Users },
  { key:'groups', label:'部门管理', icon:Building2 },
  { key:'apps', label:'接入应用', icon:Blocks },
  { key:'audit', label:'操作审计', icon:ScrollText }
]
const title = computed(() => me.value?.admin ? navigation.find(n => n.key===page.value)?.label : '个人中心')
const accounts = ref<Person[]>([])
const total = ref(0)
const offset = ref(0)
const keyword = ref('')
const applications = ref<Application[]>([])
const departments = ref<Department[]>([])
const log = ref<RecordItem[]>([])
const dialog = ref('')
const selected = ref<Person>()
const map = ref<Mapping>({roles:{}, departments:[]})
const groupName = ref('')
const fields = { username:'', firstName:'', lastName:'', email:'' }
const person = ref({...fields})
const roles = [{id:'access', title:'访问'}, {id:'manager', title:'管理'}]
const auditNames:Record<string,string> = {
  'license.issue':'签发许可','license.revoke':'撤销许可','license.renew':'订阅续期',
  'device.bind':'绑定设备','device.remove':'解绑设备','device.check':'验证许可',
  'user.enable':'启用用户','user.disable':'停用用户','user.logout':'注销会话',
  'user.create':'创建账号','department.create':'创建部门','department.join':'加入部门',
  'department.leave':'移出部门'
}
function eventName(action:string) {
  const [kind,type,key,role] = action.split('.')
  if (kind !== 'role') return auditNames[action] || action
  const app = applications.value.find(a=>a.id===key)
  return (type==='grant'?'授予':'撤销')+' · '+(app?.name || key)+' · '+(role==='manager'?'管理':'访问')
}
const format = (t:number) => t ? new Date(t).toLocaleString('zh-CN',{hour12:false}) : '—'
const display = (p:Person) => [p.lastName, p.firstName].filter(Boolean).join(' ') || p.username
const metrics = computed(()=>[
  {name:'用户总数',value:total.value,to:'users',icon:Users},
  {name:'已接入应用',value:applications.value.length,to:'apps',icon:Blocks},
  {name:'组织部门',value:departments.value.length,to:'groups',icon:Building2}
])
async function list() {
  const data=await call<{rows:Person[],total:number}>('users?offset='+offset.value+'&q='+encodeURIComponent(keyword.value))
  accounts.value=data.rows
  total.value=data.total
}
async function refresh() {
  if (loading.value) return
  loading.value=true
  problem.value=''
  try {
    me.value=await call<Profile>('me')
    if (me.value.admin) {
      const [apps,groups,events]=await Promise.all([
        call<Application[]>('apps'), call<Department[]>('departments'), call<RecordItem[]>('audit'), list()
      ])
      applications.value=apps
      departments.value=groups
      log.value=events
    } else {
      page.value='home'
      accounts.value=[]; applications.value=[]; departments.value=[]; log.value=[]
      dialog.value=''
    }
  } catch (e) { problem.value=e instanceof Error?e.message:'加载失败，请重试' }
  finally { loading.value=false }
}
async function navigate(key:string) {
  if (loading.value) return
  page.value=key; open.value=false
  keyword.value=''; offset.value=0
  await refresh()
}
async function find(start=0) {
  offset.value=start
  await refresh()
}
async function logout() {
  try {
    const data=await call<{redirect:string}>('logout','POST')
    location.assign(data.redirect)
  } catch(e) { failure(e) }
}
async function operation(fn:()=>Promise<void>, text:string) {
  if (saving.value) return
  saving.value=true
  try {
    await fn()
    ElMessage.success(text)
    await refresh()
  } catch(e) { failure(e) }
  finally { saving.value=false }
}
async function confirm(text:string) {
  return ElMessageBox.confirm(text,'确认操作',{confirmButtonText:'确定',cancelButtonText:'取消',type:'warning'})
    .then(()=>true).catch(()=>false)
}
async function userAction(p:Person, logoutOnly=false) {
  const verb=logoutOnly?'注销所有会话':p.enabled?'停用并注销会话':'启用账号'
  if (!await confirm(p.username+' · '+verb+'？')) return
  await operation(async()=>{
    await call('users/'+p.id+(logoutOnly?'/logout':'/status'),logoutOnly?'POST':'PUT',
              logoutOnly?undefined:{enabled:!p.enabled})
  },'已完成'+verb)
}
async function configure(p:Person) {
  try {
    const data=await call<Mapping>('users/'+p.id+'/access')
    selected.value=p; map.value=data; dialog.value='access'
  } catch(e) { failure(e) }
}
async function change(path:string, was:boolean, label:string) {
  const p=selected.value!
  if (!await confirm(p.username+' · '+(was?'移除':'添加')+'「'+label+'」？')) return
  await operation(async()=>{
    await call('users/'+p.id+'/'+path,'PUT',{enabled:!was})
    map.value=await call<Mapping>('users/'+p.id+'/access')
  },'已保存，新登录后权限生效')
}
async function submit() {
  const group=dialog.value==='group'
  await operation(async()=>{
    await call(group?'departments':'users','POST',group?{name:groupName.value}:person.value)
    keyword.value=''; offset.value=0; dialog.value=''
  },group?'已创建部门':'账号已创建，初始为停用状态')
}
onMounted(refresh)
</script>

<template>
<div v-if="!me || problem" class="splash">
  <img :src="mark" width="48" alt="">
  <h1>Identity Center</h1>
  <p>{{ problem || '正在连接身份中心…' }}</p>
  <a v-if="problem" class="primary" href="/login">重新登录</a>
</div>
<div v-else class="shell">
  <button v-if="open" class="veil" aria-label="关闭侧栏" @click="open=false"></button>
  <aside :class="{open}">
    <div class="brand"><img :src="mark" width="34" alt="">Identity Center
      <button class="mobile" aria-label="收起" @click="open=false"><PanelLeftClose/></button>
    </div>
    <nav>
      <span v-if="me.admin" class="section">管理空间</span>
      <template v-if="me.admin">
        <button v-for="n in navigation" :key="n.key" :class="{active:page===n.key}" @click="navigate(n.key)">
          <component :is="n.icon"/>{{n.label}}
        </button>
      </template>
      <span class="section">我的账号</span>
      <button v-if="!me.admin" class="active" @click="navigate('home')"><LayoutDashboard/>个人中心</button>
      <a :href="me.account"><UserRound/>个人资料<ArrowUpRight class="ml-auto"/></a>
      <a :href="me.account+'#/account-security/signing-in'"><ShieldCheck/>账号安全<ArrowUpRight class="ml-auto"/></a>
    </nav>
    <div class="identity">
      <span class="avatar">{{me.username[0].toUpperCase()}}</span>
      <div class="min-w-0 flex-1"><strong class="block truncate">{{me.username}}</strong>
        <small>{{ me.admin ? '用户管理员' : '个人账号' }}</small>
      </div>
      <button title="退出登录" aria-label="退出登录" @click="logout"><LogOut/></button>
    </div>
  </aside>
  <div class="content">
    <header>
      <button class="mobile" aria-label="菜单" @click="open=true"><Menu/></button>
      <span class="breadcrumb">统一身份中心</span><ChevronRight class="breadcrumb"/>
      <strong>{{title}}</strong>
      <div class="flex-1"></div>
      <span class="realm"><span></span>work</span>
      <button aria-label="刷新" title="刷新" @click="refresh"><RefreshCw :class="{'animate-spin':loading}"/></button>
    </header>
    <main>
      <template v-if="page==='home'">
        <div class="hero">
          <div class="flex items-center gap-2 mb-3"><Fingerprint/>Identity Center</div>
          <h1>你好，{{me.username}}</h1>
          <p>{{me.admin?'管理组织成员、应用与访问权限':'查看你的应用，管理个人资料与账号安全'}}</p>
        </div>
        <div v-if="me.admin" class="metrics">
          <button v-for="m in metrics" :key="m.to" class="box" @click="navigate(m.to)">
            <span class="icon"><component :is="m.icon"/></span>
            <div><small>{{m.name}}</small><b>{{m.value}}</b></div>
            <ChevronRight class="ml-auto"/>
          </button>
        </div>
        <template v-else>
          <h2>我的应用</h2>
          <div class="cards">
            <a v-for="a in me.apps" :key="a.id" :href="a.url" class="box app-link">
              <span class="icon"><Blocks/></span>
              <div><strong>{{a.name}}</strong><small>{{a.roles.includes('manager')?'可管理':'可访问'}}</small></div>
              <ArrowUpRight class="ml-auto"/>
            </a>
            <p v-if="!me.apps.length">尚未分配应用，请联系管理员。</p>
          </div>
          <h2>软件许可</h2>
          <Licenses :apps="me.apps" class="box panel"/>
          <h2>账号信息</h2>
          <section class="box panel">
            <p>用户名　{{ me.username }}</p><p>邮箱　　{{ me.email || '尚未填写' }}</p>
            <a class="action" :href="me.account">修改资料 <ArrowUpRight/></a>
          </section>
        </template>
      </template>
      <div v-else class="bar">
        <h1>{{title}}</h1>
        <button class="primary" v-if="page==='users'" @click="person={...fields};dialog='create'"><Plus/>添加用户</button>
        <button class="primary" v-if="page==='groups'" @click="groupName='';dialog='group'"><Plus/>新建部门</button>
      </div>
      <section class="box people" v-if="me.admin && ['home','users'].includes(page)">
        <div class="bar panel-head">
          <h2>用户列表 <small>{{total}}</small></h2>
          <button v-if="page==='home'" class="action" @click="navigate('users')">全部用户 <ChevronRight/></button>
          <form v-else class="search" @submit.prevent="find()">
            <Search/><input type="search" aria-label="搜索用户" v-model="keyword" placeholder="用户名、姓名或邮箱" maxlength="80" @search="find()">
            <button type="submit">搜索</button>
          </form>
        </div>
        <div class="scroll"><table>
          <thead><tr><th>用户</th><th>邮箱</th><th>状态</th><th>创建日期</th><th>操作</th></tr></thead>
          <tbody><tr v-for="(p,i) in (page==='home'?accounts.slice(0,5):accounts)" :key="p.id">
            <td><div class="flex items-center gap-3"><span class="avatar" :class="'tone'+i%4">{{p.username[0].toUpperCase()}}</span>
              <div><strong>{{p.username}}</strong><small>{{display(p)}}</small></div></div></td>
            <td>{{p.email || '—'}}</td>
            <td><span class="tag" :class="{disabled:!p.enabled}">{{p.enabled?'启用中':'已停用'}}</span></td>
            <td>{{format(p.createdTimestamp).split(' ')[0]}}</td>
            <td><div class="actions">
              <span v-if="p.username===me.username" class="muted">当前账号</span>
              <template v-else>
                <button @click="configure(p)"><SlidersHorizontal/>权限</button>
                <template v-if="page==='users'">
                  <button @click="selected=p; dialog='licence'">软件授权</button>
                  <button @click="userAction(p)" :class="{danger:p.enabled}">{{p.enabled?'停用':'启用'}}</button>
                  <button v-if="p.enabled" @click="userAction(p,true)">注销会话</button>
                </template>
              </template>
            </div></td>
          </tr></tbody>
        </table></div>
        <p v-if="!accounts.length" class="empty">没有符合条件的用户</p>
        <div v-if="page==='users'" class="pages">
          <span>共 {{total}} 人</span>
          <button :disabled="!offset" @click="find(offset-20)" aria-label="上一页"><ChevronLeft/></button>
          {{offset/20+1}}
          <button :disabled="offset+20>=total" @click="find(offset+20)" aria-label="下一页"><ChevronRight/></button>
        </div>
      </section>
      <section v-if="page==='groups'" class="box panel">
        <p class="muted">在用户管理的「权限」中分配部门。部门只用于组织成员，不授予应用权限。</p>
        <div class="row" v-for="group in departments" :key="group.id">
          <span class="icon"><Building2/></span>
          <strong>{{group.name}}</strong>
          <button class="action ml-auto" @click="navigate('users')">管理成员 <ChevronRight/></button>
        </div>
        <p v-if="!departments.length" class="empty">暂无部门</p>
      </section>
      <div class="cards" v-if="page==='apps'">
        <section class="box panel" v-for="a in applications" :key="a.id">
          <div class="flex items-center gap-3"><span class="icon"><Blocks/></span><h3>{{a.name}}</h3>
            <span class="tag ml-auto" :class="{disabled:!a.enabled}">{{a.enabled?'已启用':'已停用'}}</span>
          </div>
          <p>客户端　{{a.id}}</p>
          <p>协议　　{{a.protocol}}</p>
          <div class="muted">回调地址</div>
          <code class="block" v-for="url in a.redirects" :key="url">{{url}}</code>
          <a :href="a.url" class="action"><Link2/>打开应用</a>
        </section>
      </div>
      <section v-if="page==='audit'" class="box">
        <div class="panel-head"><h2>最近 100 次门户操作</h2></div>
        <div class="scroll"><table>
          <thead><tr><th>时间</th><th>操作</th><th>操作人 ID</th><th>目标 ID</th><th>结果</th></tr></thead>
          <tbody><tr v-for="(event,i) in log" :key="i">
            <td>{{format(event.time*1000)}}</td><td>{{eventName(event.action)}}</td>
            <td :title="event.actor">{{event.actor.slice(0,8)}}</td>
            <td :title="event.target">{{event.target.slice(0,8)}}</td>
            <td><span class="tag" :class="{disabled:event.status!==200}">
              {{event.status===200?'成功':event.status?'失败 '+event.status:'待核实'}}
            </span></td>
          </tr></tbody>
        </table></div>
        <p class="empty" v-if="!log.length">暂无操作记录</p>
      </section>
    </main>
  </div>
  <ElDialog :model-value="!!dialog" width="530px" align-center destroy-on-close
    :close-on-click-modal="false" @close="dialog=''"
    :title="dialog==='group'?'新建部门':dialog==='create'?'添加用户':(dialog==='licence'?'软件授权':'权限设置')+' · '+selected?.username">
    <Licenses v-if="dialog==='licence' && selected" :key="selected.id" :apps="applications" :user-id="selected.id"/>
    <template v-else-if="dialog==='access'">
      <h3 class="flex items-center gap-2"><KeyRound/>直接授予的应用权限</h3>
      <p class="muted">管理角色同时允许访问。继承的权限需由身份管理员调整。</p>
      <div class="row" v-for="a in applications" :key="a.id">
        <strong class="flex-1">{{a.name}}</strong>
        <button v-for="r in roles" :key="r.id" :disabled="saving"
          class="toggle" :aria-pressed="map.roles[a.id]?.includes(r.id)"
          @click="change('apps/'+a.id+'/'+r.id,map.roles[a.id]?.includes(r.id),a.name+' · '+r.title)">
          <Check v-if="map.roles[a.id]?.includes(r.id)"/><Plus v-else/>{{r.title}}
        </button>
      </div>
      <h3 class="mt-6 mb-3">所属部门</h3>
      <div class="flex flex-wrap gap-2">
        <button class="toggle" v-for="g in departments" :key="g.id" :disabled="saving"
          :aria-pressed="map.departments.includes(g.id)"
          @click="change('departments/'+g.id,map.departments.includes(g.id),g.name)">
          <Check v-if="map.departments.includes(g.id)"/><Plus v-else/>{{g.name}}
        </button>
        <span class="muted" v-if="!departments.length">尚未创建部门</span>
      </div>
    </template>
    <form v-else @submit.prevent="submit" class="editor">
      <label v-if="dialog==='group'">部门名称<input required v-model.trim="groupName" maxlength="50"></label>
      <template v-else>
        <label>用户名<input required v-model.trim="person.username" minlength="2" maxlength="64" pattern="[a-zA-Z0-9][a-zA-Z0-9._\-]{1,63}" placeholder="字母、数字、点、下划线或连字符"></label>
        <div class="flex gap-4">
          <label>姓<input required maxlength="64" v-model.trim="person.lastName"></label>
          <label>名<input required maxlength="64" v-model.trim="person.firstName"></label>
        </div>
        <label>邮箱<input required type="email" maxlength="180" v-model.trim="person.email"></label>
        <p class="muted">新建账号默认停用，请在原生管理台设置临时密码再启用。</p>
      </template>
      <div class="flex justify-end gap-4 mt-4">
        <button type="button" @click="dialog=''">取消</button>
        <button class="primary" type="submit" :disabled="saving">创建</button>
      </div>
    </form>
  </ElDialog>
</div>
</template>
