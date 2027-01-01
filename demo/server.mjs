import http from 'node:http';
import {readFileSync} from 'node:fs';
import {createRemoteJWKSet,jwtVerify} from 'jose';
import {decide,confirmManagement} from './policy.mjs';
const client = process.env.APP_ID;
if(!['catalog','records'].includes(client)) throw Error('Unknown client');
const url = 'http://127.0.0.1:8180', realm='work';
const issuer = url+'/realms/'+realm;
const keys = createRemoteJWKSet(new URL('http://identity:8080/realms/work/protocol/openid-connect/certs'));
const userinfo = 'http://identity:8080/realms/work/protocol/openid-connect/userinfo';
const html = readFileSync('index.html'), script = readFileSync('app.js');
http.createServer(async (req,res)=>{
  res.setHeader('Cache-Control','no-store');
  res.setHeader('Referrer-Policy','no-referrer');
  res.setHeader('X-Content-Type-Options','nosniff');
  res.setHeader('X-Frame-Options','DENY');
  function send(code,data){res.writeHead(code,{'Content-Type':'application/json'});res.end(JSON.stringify(data));}
  if(req.method!=='GET')return send(405,{});
  const path = req.url.split('?')[0];
  if(path==='/' || path==='/app.js'){
    res.writeHead(200,{'Content-Type':path==='/'?'text/html; charset=UTF-8':'text/javascript'});
    return res.end(path==='/'?html:script);
  }
  if(path==='/config')return send(200,{url,realm,clientId:client,name:process.env.APP_NAME});
  if(!['/read','/manage'].includes(path))return send(404,{});
  const token = /^Bearer (\S+)$/i.exec(req.headers.authorization||'')?.[1];
  if(!token)return send(401,{});
  try {
    const {payload}=await jwtVerify(token,keys,{issuer,audience:client+'-api',algorithms:['RS256'],
        requiredClaims:['exp','iat','sub']});
    let status=decide(payload,client,path.slice(1));
    if(status===200 && path==='/manage'){
      status=await confirmManagement(payload,client,()=>fetch(userinfo,{
        headers:{Authorization:'Bearer '+token},redirect:'error',
        cache:'no-store',signal:AbortSignal.timeout(3000)
      }));
    }
    return send(status,{allowed:status===200});
  }catch(e){
    const unavailable = e.code==='ERR_JWKS_TIMEOUT'||e instanceof TypeError;
    return send(unavailable?503:401,{});
  }
}).listen(3000,'0.0.0.0');
