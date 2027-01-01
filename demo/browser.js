import Keycloak from 'keycloak-js';
const el = id=>document.getElementById(id);
const message = text=>{el('result').textContent=text;};
async function main(){
  const {name,...config} = await (await fetch('/config')).json();
  el('name').textContent=name;
  const kc = new Keycloak(config);
  const redirectUri=location.origin+'/';
  const active = await kc.init({flow:'standard',pkceMethod:'S256',redirectUri,checkLoginIframe:false});
  el('auth').disabled=false;
  el('auth').textContent=active?'退出统一会话':'统一登录';
  el('auth').onclick=()=> (active ? kc.logout({redirectUri}) : kc.login({redirectUri}))
    .catch(()=>message('请求失败，请确认身份中心已就绪。'));
  if(!active) return message('请使用 work 域中的演示账号登录。');
  el('user').textContent=kc.tokenParsed?.preferred_username || kc.subject;
  message('身份已确认。请选择一项权限进行验证。');
  for(const id of ['read','manage']){
    el(id).disabled=false;
    el(id).onclick=async()=>{
      try{
        await kc.updateToken(30);
        const r=await fetch('/'+id,{headers:{Authorization:'Bearer '+kc.token}});
        const status={200:'允许',403:'该账号未获此权限',401:'身份校验失败，请重新登录',503:'暂时无法验证身份'};
        message(el(id).textContent+' · '+r.status+' · '+(status[r.status]||'未完成'));
      }catch{message('会话或网络不可用，请重新登录。');}
    };
  }
}
main().catch(()=>message('连接失败。确认身份中心已启动，使用 127.0.0.1 访问后重试。'));
