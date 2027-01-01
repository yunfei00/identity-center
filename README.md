# Identity Center · 统一用户管理中心

此仓库为 0.1.0-dev 本机开发原型。身份中心提供 Keycloak 原生管理台、用户自助中心、独立 PostgreSQL 库及 work 身份域。两个演示站点使用不同的 OIDC 客户端和独立 API 受众。关闭示例后仍可管理用户。第三个应用见 [Python 报表与 Windows 系统浏览器示例](examples/reports/README.md)。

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

## 开发边界

compose.yaml 只供回环地址调试，使用 start-dev、HTTP 及本地开发凭据。不得作为生产部署或对局域网开放。引导文件只用于首次创建 work 域，已有域不会通过重启自动更新。升级计划、生产要求和接入说明见 docs/DESIGN.md。运行记录见 docs/VERIFICATION.md，后续 Agent 工作见 AGENTS.md。
