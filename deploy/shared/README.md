# 多电脑 HTTPS 试用

只在独立 Linux 主机或隔离测试环境使用合成账号。一个实例只有一个稳定的浏览器入口。门户、登录、账号页共用此入口，浏览器无需 SSH 或 Docker。主机使用 Nginx、Python 3.12 或 3.13、Node 24、Docker Compose v2 和 systemd。不要把根目录开发服务转发到办公网或公网。

| 环境 | 入口示例 | 证书与网络 |
|---|---|---|
| 无域名公司内网 | `https://192.168.1.20` | 固定服务器 IP，内网 CA 签发含该 IP 的 iPAddress SAN 证书。用受控方式向电脑下发根证书，仅允许公司网段 |
| 自定义端口 | `https://192.168.1.20:8443` | 证书匹配 IP，所有回调和门户链接保留端口 |
| 公网 IP | `https://203.0.113.25` | 使用可验证且由你控制的公网 IP 和匹配的受信证书。该示例地址仅用于文档 |
| DNS | `https://id.office.example` | 使用受信的 DNS 证书。内网名称由内网 DNS 解析 |

IP 通常需要成为对应 TLS 监听端口的默认站点。已有默认站点时先评估非 SNI 流量和端口占用。优先使用专用 IP 或主机名，同一 IP 的不同端口共享 Cookie 边界。只开放 HTTPS 入口，使用 HTTP-01 时另允许校验路径。后台仅监听回环，数据库不映射端口，代理拒绝原生管理台、master、健康及监控入口。

## 从空白试用库开始

先取得证书，在单独目录保存 `fullchain.pem` 和 `privkey.pem`。以下命令从仓库根目录运行。将示例地址和证书目录改为实际值。检查 `ic-edge` 项目和卷均未使用。保留系统 Python 包与项目虚拟环境的隔离。

```bash
set -eu
umask 077
keys="$HOME/.ic-edge-evaluation"
python3 -m deploy.shared.setup prepare https://192.168.1.20 /etc/identity-tls "$keys"
edge() {
  docker compose -p ic-edge --env-file "$keys/portal.env" -f deploy/shared/compose.yaml "$@"
}
edge config --quiet
edge up -d db
gateway=$(docker network inspect ic-edge_default --format '{{(index .IPAM.Config 0).Gateway}}')
printf 'IC_PROXY_IP=%s\n' "$gateway" >> "$keys/portal.env"
edge -f deploy/shared/bootstrap.yaml up -d identity
```

`prepare` 生成仅本人可进入的新目录，内含受保护的数据库口令、引导口令、门户设置及待审核的 Nginx 配置。文件按服务独立只读挂载。不要将目录复制到仓库或共享盘。网关须为本机代理在独立容器网络中的实际来源，重建网络后重新核对。身份服务首次启动需要构建和建表。等本机 18440 的 master 发现文档就绪后继续。

```bash
set -a
. "$keys/portal.env"
set +a
python3 -m deploy.shared.setup enroll-trial
```

该命令仅接受只含 master 的全新实例。它通过管理 API 创建 work、登记一个机密客户端、创建两名合成账号，初始口令在受限文件 `login.txt`。操作员首次登录需绑定动态口令。授权范围见[门户文档](../../portal/README.md)。不创建业务客户端，不复用本机演示应用。后续接入应用需单独登记、核对角色映射和 HTTPS 链接，并配置 `IC_APPS_FILE`。不得依靠重启导入覆盖已有身份域。

在受控维护窗口完成临时管理员移除。下面的命令只用于刚初始化的独立试用实例。此后需要再维护 master 时使用 Keycloak 的离线管理员恢复流程。

```bash
python3 - <<'PY'
from pathlib import Path
from os import environ
from deploy.shared.setup import Provisioner
ops = Provisioner((Path(environ['IC_KEYS']) / 'bootstrap').read_text())
user, = ops.request('/master/users?exact=true&username=setup-only')
assert user['username'] == 'setup-only'
ops.request('/master/users/' + user['id'], 'DELETE')
PY
edge up -d --no-deps identity
```

## 门户进程与 HTTPS

在全新的应用目录构建，按依赖锁安装。以下命令假定目标应用、凭据目录及 Nginx 站点尚不存在。部署后门户以独立低权限账号运行，不应接触引导口令或数据库管理员凭据。

```bash
npm --prefix portal ci --ignore-scripts
npm --prefix portal run build
dest=/opt/identity-portal/current
sudo install -d -m 0755 "$dest"
sudo python3 -m venv "$dest/venv"
sudo "$dest/venv/bin/python" -m pip install -r portal/requirements.txt
sudo install -d -m 0755 "$dest/portal"
sudo install -m 0644 portal/*.py portal/apps.json "$dest/portal/"
sudo cp -R --no-preserve=ownership,mode portal/dist "$dest/portal/"
sudo install -d -m 0700 /etc/identity-center-https
sudo install -m 0600 "$keys/client.secret" /etc/identity-center-https/client.secret
grep -E '^IC_(PUBLIC_ORIGIN|KC_PORT|PORT)=' "$keys/portal.env" | sudo tee /etc/identity-center-https/portal.env >/dev/null
sudo install -m 0644 deploy/shared/identity-portal.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now identity-portal.service
```

先检查 `edge.conf` 的监听、证书路径及代理目标。将它放入 Nginx 的 http 配置目录，在仅回环的测试入口核验后再启用公共监听。用 `nginx -t` 检查并平滑重载。内网访问还需在防火墙限制来源。公网 IP 可参考 [Let's Encrypt 的 IP 证书说明](https://letsencrypt.org/2026/03/11/shorter-certs-certbot)，配置自动续期、到期监控和成功后重载。切勿关闭浏览器或后端证书验证。

## 验收与回退

- 在另一台电脑核对证书、发现文档的 issuer、登录、退出、个人资料和安全页返回。普通账号访问用户管理接口应返回 403，未登录返回 401。检查管理账号首次绑定和再次登录的动态口令要求。
- 确认 `/admin/`、`/realms/master/`、`/metrics` 和 `/health` 不可达。验证重启、续期、日志脱敏和原站点兼容。只在测试账号中进行验收。
- 回退时首先停用本次入口并恢复上次 Nginx 配置，检查后重载。停止独立门户和身份服务，保留专用卷、设置、证书和 SQLite。身份库与门户状态须分别备份并在隔离环境验证恢复。
- 变更 IP、端口或域名会改变签发者。存量实例需要评估业务侧主体引用、客户端回调、许可记录和会话，禁止直接套用全新实例的初始化命令。生产部署另行执行[正式检查表](../README.md)。
