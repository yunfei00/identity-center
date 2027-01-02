# Identity Center 中文门户 · 开发版

Vue 3、TypeScript、Tailwind CSS、Element Plus 前端和 FastAPI 同源部署。后端仅监听回环。多台电脑通过[独立 HTTPS 入口](../deploy/shared/README.md)访问。使用 work 中单独的机密客户端 identity-portal。密码输入、临时密码、多因素认证、个人资料和安全设置保留在 Keycloak。门户没有用户表，不接收用户口令，不提供通用管理 API 代理。

## 本机开发环境初始登记

在仓库根目录使用全新的隔离 Compose 项目、Python 3.13 虚拟环境及 Node 24。没有其他服务占用 8180、8181、8182、8185 时，先按根目录说明运行 init.py、启动 Compose 和示例，确认 check_ready.py 通过。只使用合成账号。

```powershell
python -m pip install -r portal/requirements.txt
npm --prefix portal ci --ignore-scripts
npm --prefix portal run build
python -m portal.install
python -m portal.install --apply
python -m portal.server
```

第一条登记命令打印创建计划，第二条交互读取隔离实例的 bootstrap-admin 口令，创建客户端、明确的作用域映射和 operator 角色，不授予任何人权限。已有同名客户端或本机密钥时停止。密钥写到受保护的 portal/.runtime/client.secret，限制文件权限并禁止提交。首次登记脚本只在运维阶段使用，门户进程不加载管理凭据。不要在共享环境运行初始登记脚本。

在 work 管理台另建合成操作员，仅赋予 identity-portal 的 operator 以及 realm-management 的 query-users、view-users、manage-users 和 view-clients。不要将这些权限授予应用管理员。新用户初始停用，在原生控制台配置临时凭据后再启用。普通账号只需业务客户端角色。用不同浏览器窗口访问 [本机门户](http://127.0.0.1:8185/)。

## 权限和边界

- 服务端使用授权码、S256 PKCE、state、nonce、签名和受众校验。每次访问通过 UserInfo 复核会话和角色。管理调用携带操作员本人的令牌。浏览器只接收 HttpOnly 会话标识和防跨站请求令牌。5 分钟令牌到期后重新走单点登录。退出门户后在身份页确认退出统一会话。
- 应用清单位于 apps.json。按现有客户端及固定回环网址配置。启用新应用需独立登记、审核作用域和实时角色映射。门户可查看应用、分配直接 access/manager 角色。不能新增任意客户端、修改回调、授予管理角色或操作服务账号。管理员本人及持有门户或域管理角色的目标受保护。
- 部门是带标记的顶级 Keycloak 组。当前显示前 200 个顶级组中的门户部门。仅操作没有附加角色的部门。拒绝将部门直接变成授权策略。
- 审计 SQLite 仅存操作时间、主体和目标标识、操作类型及状态。用户创建和部门创建记录域标识。写入前记录意图，中断时保留待核实状态，另可查 Keycloak 管理事件。原生管理员可绕过门户直接使用自己获授的权限。上线需独立细化权限和审计留存。
- 仅单进程试用。配置 `IC_PUBLIC_ORIGIN` 后仅接受明确的 HTTPS 来源，使用 Secure、HttpOnly 和 __Host- 前缀的会话 Cookie，默认不加载回环示例应用。同一主机不同端口共享 Cookie 边界，应使用专用主机。正式环境须复核会话恢复、MFA 策略、独立存储、日志与权限范围。禁止向公网转发开发端口。
- 隔离验收运行 `python -m pip install -r tests/browser-requirements.txt` 后执行 `python -m tests.portal_check`。需 Chrome、Docker、已构建的前端，测试会新建并移除独立的 Compose 项目。

## 在线许可试验

在用户管理中选择普通成员的「软件授权」，指定应用、定期或订阅、有效天数和设备名额。每个成员每个应用只保留一份未撤销许可。订阅支持手动续期，基于现有到期时间防止重复提交，过期后从续期日重新计时。定期许可到期需撤销后重新签发。授权数据保存在本地 SQLite，按签发者、主体和应用隔离。

普通账号在个人中心选择「绑定当前浏览器」后可验证或解绑。设备以浏览器本地生成的安装 ID 表示，只适合演示。在线检查同时核对当前会话、主体、最新应用角色、有效期和绑定记录。角色与许可分开授予。数据库事务保证并发申请不突破名额。撤销许可后清除对应绑定。

这里没有硬件指纹、防复制、离线许可证、自动扣费或支付接入。两个 Web 示例仍仅用于单点登录和权限验收，不强制许可。业务服务接入前需在自身后端完成身份与授权校验，单独设计服务端的许可检查和计费策略。用 `python -m unittest tests.license_check` 验证并发与时间边界。
