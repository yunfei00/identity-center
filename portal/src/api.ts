import { ElMessage } from 'element-plus'

export type Person = {
  id: string; username: string; firstName: string; lastName: string
  email: string; enabled: boolean; createdTimestamp: number
}
export type Application = {
  id: string; name: string; url: string; enabled: boolean; protocol: string
  redirects: string[]; roles: string[]
}
export type Profile = {
  username: string; name: string; admin: boolean; csrf: string
  email: string; account: string; apps: Application[]
}
export type Department = { id: string; name: string }
export type RecordItem = { time:number; actor:string; target:string; action:string; status:number }
export type Mapping = { roles: Record<string, string[]>; departments:string[] }

let csrf = ''
export async function call<T>(path: string, method='GET', body?: unknown): Promise<T> {
  const response = await fetch('/api/' + path, {
    method, headers: { 'Content-Type':'application/json', 'X-IC-CSRF': csrf },
    body: body === undefined ? undefined : JSON.stringify(body), redirect:'error'
  })
  if (response.status === 401) {
    if (location.search !== '?error=login') location.assign('/login')
    throw new Error('登录未完成，请重试')
  }
  if (!response.ok) {
    const errors:Record<number,string> = {
      400:'请检查填写的信息', 403:'没有操作权限，或目标是受保护的账号',
      404:'记录不存在，请刷新', 409:'信息已存在或状态已改变，请刷新',
      422:'请检查输入格式和长度', 503:'身份服务暂时不可用'
    }
    throw new Error(errors[response.status] || '操作失败，请刷新后确认状态')
  }
  const result = await response.json()
  if (path === 'me') csrf = result.csrf
  return result
}

export function failure(e: unknown) {
  ElMessage.error(e instanceof Error ? e.message : '操作失败')
}
