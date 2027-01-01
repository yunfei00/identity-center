# 验证记录

## 中文门户开发分支

在 [分支验收](https://github.com/yunfei00/identity-center/actions/runs/53184343467) 中使用代码提交 `bb2d2a6`、一次性凭据、隔离数据卷和合成账号。试用边界见 [门户说明](../portal/README.md)。

| 状态 | 验证项 | 结果 |
|---|---|---|
| PASS | [门户与在线授权](https://github.com/yunfei00/identity-center/actions/runs/53184343467/job/164695068746) | Vue 构建、名额竞争、到期、普通用户越权拒绝、本人操作限制、CSRF 防护、直接角色、部门、管理撤权、停用、订阅续期、换绑与撤销 |
| PASS | [Windows Edge](https://github.com/yunfei00/identity-center/actions/runs/53184343467/job/164695068954) | 登录页品牌、手机宽度布局、个人中心免重复登录、报表及桌面回调 |
| PASS | [隔离 HTTPS](https://github.com/yunfei00/identity-center/actions/runs/53184343467/job/164695069018) | 使用独立测试端口验证上下游 TLS、数据库运行权限、管理入口隔离、日志标记、换证和并发读取 |
| PASS | [升级回退](https://github.com/yunfei00/identity-center/actions/runs/53184343467/job/164695069277) | 隔离恢复、两个老客户端、合成管理账号 TOTP、回退至旧版本 |
| PASS | [真实令牌时间边界](https://github.com/yunfei00/identity-center/actions/runs/53184343467/job/164695069137) | 撤权后管理操作立即拒绝。两个客户端过期前最后一次读取成功，过期后一秒读取遭拒 |
| PASS | [启动及持久化](https://github.com/yunfei00/identity-center/actions/runs/53184343467/job/164695069061)、[登记](https://github.com/yunfei00/identity-center/actions/runs/53184343467/job/164695069233)、[依赖清单](https://github.com/yunfei00/identity-center/actions/runs/53184343467/job/164695069148) | 仅表示任务执行通过，镜像扫描结果仍须单独评审 |
| NOT_RUN | 正式环境、收费与硬件许可 | 未接入支付、硬件设备识别或线下授权。门户仅限本机单进程开发 |

## 1.0.0

2027-01-02 复核。Windows 本机使用 Python 3.13.5 与 Node.js 24.14.0。[发布前完整验收](https://github.com/yunfei00/identity-center/actions/runs/53152048783) 覆盖代码提交 `9943b72`，镜像匹配风险另见[依赖清单](DEPENDENCIES.md)。详见[开发记录](PROGRESS.md)。

| 状态 | 验证项 | 结果 |
|---|---|---|
| PASS | python -m unittest discover -s tests -v | 15 项，覆盖凭据不覆盖、无预置普通用户、客户端配置、来源、受众、发现、测试隔离、登记限制和目标绑定 |
| PASS | python -m unittest examples.reports.test_example -v | 2 项，覆盖回调绑定和跨客户端角色隔离 |
| PASS | node --test tests/policy.test.mjs | 17 项，含跨应用角色隔离、在线角色核对、主体一致性和服务不可用时拒绝操作 |
| PASS | Node 语法与 YAML 基础结构 | 解析通过，所有发布端口绑定本机回环地址 |
| PASS | npm ci、打包、容器启动、身份域导入、PostgreSQL 持久化 | [S0 容器验收](https://github.com/yunfei00/identity-center/actions/runs/53146873638) 检查了重建前后的身份域设置、签名密钥标识、用户和授权 |
| PASS | 真实 OIDC 登录、验签、密钥轮换、会话撤销、撤权、禁用与跨应用 SSO | [S1 浏览器验收](https://github.com/yunfei00/identity-center/actions/runs/53152048783/job/164593241169) 完整等待 300 秒，管理操作实时复核，断网时拒绝 |
| PASS | Python 报表应用与 Windows 回环登录 | [S2 Windows Edge](https://github.com/yunfei00/identity-center/actions/runs/53147878163/job/164580153077) 验证授权码、角色隔离和 API 访问 |
| PASS | 登记与幂等迁移 | [S3 受限服务](https://github.com/yunfei00/identity-center/actions/runs/53151385401/job/164591132135) 已验证单客户端委派、跨应用写入拒绝、去重与用户查询拒绝 |
| PASS | 简体中文与管理台评估 | [Edge 验收](https://github.com/yunfei00/identity-center/actions/runs/53148641980/job/164582554587) 确认登录按钮中文，[评估记录](ADMIN.md) 说明原生管理台适用范围 |
| PASS | 配置、备份恢复、补丁升级、旧客户端与回退 | [S5 隔离演练](https://github.com/yunfei00/identity-center/actions/runs/53151131485/job/164590333036) 从 26.8.3 升至 26.8.4 并切回。两个旧客户端、合成只读管理员 MFA 及审计正文检查通过 |
| PASS | python -m tests.windows_browser | 本机默认浏览器打开 HTTP 测试地址并到达 8184 回环路径。完整登录单独在托管 Windows 验证 |
| PASS | 生产模式 HTTPS、数据库连接与权限 | [TLS 验收](https://github.com/yunfei00/identity-center/actions/runs/53151765521/job/164592341781) 通过证书轮换、公网及管理网隔离、日志标记检查与 4 并发共 40 次发现请求 |
| NOT_RUN | 生产站点验收、容量达标、真实账号迁移 | 见[部署检查表](../deploy/README.md) |

首次联调遵循 README.md。若发现角色映射、受众、签发地址或协议库版本不符，应修复配置并补回归测试。通过单元测试不代表通过集成验收。
