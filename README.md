# Identity Center · 统一用户管理中心

**main · 未发布的试用功能**　[中文门户](portal/README.md)、[Summit 登录与账号主题](docs/ADMIN.md) 和在线许可试验仅用于隔离环境及合成账号。单机试用参照下文。多台电脑访问请用[独立 HTTPS 试用部署](deploy/shared/README.md)，可配置内网 IP、公网 IP 或域名。不要公开根目录的开发端口。

**1.0.0 · 接入契约 v1**　身份中心提供 Keycloak 原生管理台、用户自助中心、独立 PostgreSQL 库和 work 身份域。两个验收站点各自使用独立的 OIDC 客户端和 API 受众。关闭所有示例后仍可管理用户。版本范围与历史实例升级步骤见[发行说明](CHANGELOG.md)。

**部署前请阅读[依赖风险清单](docs/DEPENDENCIES.md)。** 本次固定镜像的扫描含严重和高危匹配。公开发行内容为源码、示例及部署模板，生产上线仍需单独验收。

| 使用场景 | 入口 |
|---|---|
| 为新应用登记客户端、回调和角色 | [应用登记与预览](registry/README.md) |
| 复用登录并在后端校验令牌 | [接入契约](docs/DESIGN.md) 与 [Python 示例](examples/reports/README.md) |
| 开通或停用账号、分配应用权限 | [原生管理台与简体中文配置](docs/ADMIN.md) |
| 查阅验收结果和已知限制 | [验证记录](docs/VERIFICATION.md) 与 [开发进度](docs/PROGRESS.md) |
| 评估 HTTPS、升级和回退方案 | [部署模板与发布检查](deploy/README.md) |

## 在本机启动

需要 Python 3.10+、Docker Compose v2 和 Linux 容器环境。第一次需拉取镜像，演示站点构建还需访问 npm。将压缩包解压，在含 compose.yaml 的目录中执行。Windows 如果 Python 命令为 py，可用 py -3 替换 python。

```powershell
python init.py
docker compose config --quiet
docker compose up -d
python check_ready.py
# 需要两个示例应用时再执行下一条
docker compose --profile demo up -d --build
```

- 本机管理台 <http://127.0.0.1:8180/admin/>。临时管理员为 bootstrap-admin，初始口令在本地 .env 的 ADMIN_PASS。不要提交或分享该文件。用 master 建立个人管理账号并验证后移除临时管理员。正式部署另行配置安全引导。
- 选择左上角的 work 身份域。打开 Users → Create new user，创建演示用户，填写用户名、姓名与邮箱。进入 Credentials 设置密码。请勿使用真实业务数据。master 仅用于平台管理。
- 在用户的 Role mapping 中分配客户端角色 catalog 的 manager 和 records 的 access。区域中两个应用都定义同名角色。一定要按客户端区分。
- 个人账号中心 <http://127.0.0.1:8180/realms/work/account/>。分别打开 [工具目录](http://127.0.0.1:8181/) 和 [测试记录](http://127.0.0.1:8182/)，在同一浏览器点击统一登录，使用刚才的 work 用户。地址统一用 127.0.0.1。
- 预期工具目录两项检查均返回 200。测试记录允许访问，管理返回 403。移除 records 的 access 并退出再登录，两项均应返回 403。两个站点仅演示授权，不读取业务数据。已有访问令牌可能保留旧角色至过期。
- 新版示例的 `/read` 使用本地验签，已签发的令牌最长有效 300 秒。`/manage` 每次都用同一访问令牌向身份中心复核会话、主体及当前客户端的 manager 角色。撤权、停用、注销或无法确认时拒绝访问。已有 work 域须先[配置 live-roles 映射器](CHANGELOG.md)。
- 停止并保留数据库可执行 `docker compose --profile demo down`。请保留 .env 与数据卷。init.py 不覆盖已有口令。数据库存在时修改 .env 不会重置库内密码。

## 隔离验收

在仓库根目录执行以下命令。最后一项需要本机 Linux 容器引擎和空闲的 8180 至 8182 端口。先停止占用端口的开发实例并保留其数据卷。

```powershell
python -m unittest discover -s tests -v
node --test tests/policy.test.mjs
python -m tests.s0
```

S0 使用随机 Compose 项目、临时凭据、合成用户及独立数据库卷，无需运行 init.py。脚本先在没有示例应用的情况下检查发现文档、签名公钥和引导管理员令牌刷新，再写入身份域标记和用户授权。重建两个容器后检查持久化结果，最后构建示例并验证匿名访问被拒绝。结束时移除本次测试资源。GitHub Actions 中的 Identity acceptance 使用相同入口。

S1 需要 Chrome、Python 虚拟环境和 Docker。用虚拟环境中的 Python 执行 `python -m pip install -r tests/browser-requirements.txt` 和 `python -m tests.s1`。脚本使用浏览器授权码和实际签名令牌，完整等待 300 秒有效期。S2 使用 Windows 托管机、临时身份域和系统安装的 Edge，详见示例说明。

S3 使用 `python -m tests.s3` 验证登记服务的权限、只读预览和重复执行。登记客户端和授予用户访问权限分别进行。S5 在托管环境检出旧客户端基线并演练恢复和升级，步骤见[自动化工作流](.github/workflows/acceptance.yml)。

## 上线边界

根目录 compose.yaml 只供回环地址调试，使用 start-dev、HTTP 及本地开发凭据。独立 HTTPS 试用栈使用 Keycloak 的 start 模式、全新数据库和限于回环的后端。正式部署采用独立[HTTPS 模板与发布流程](deploy/README.md)，另行验收管理网络、证书、数据库、审计与恢复。GitHub 发布源码不会执行部署或迁移真实数据。
