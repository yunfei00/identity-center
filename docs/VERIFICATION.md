# 验证记录

## 共享 HTTPS 试用

从 `9af8e38` 开始，新建的[独立试用实例](../deploy/shared/README.md)支持配置固定 HTTPS 入口。浏览器侧使用同一个站点进行登录、回调、退出和账号管理。后台仍走本机回环。默认不带演示客户端。根目录开发栈仍仅供本机使用。

| 项目 | 验收范围 |
|---|---|
| `python -m unittest tests.https_check` | 地址规范化、非法输入、IP 和 DNS 虚拟主机、端口、授权码回调、PKCE、Secure Cookie 与本机示例隔离 |
| 合成身份浏览器检查 | 在信任证书链的 Edge 中测试普通账号及一次性操作员，检查首次绑定动态口令、第二次登录、权限、个人资料和安全页返回及退出 |
| 实例边界 | Keycloak 以 start 运行。数据库只在专用容器网络内使用，门户与身份后端只监听主机回环。临时引导身份移除后重新创建身份容器，验证原数据仍在 |
| 尚未验证 | 公司现场 DNS、内网证书下发、正式用户、容量、容灾时限、长期续期及商业授权。首次绑定与再次登录检查不覆盖完整的组织 MFA 策略 |

## 稳定版评估

2027-01-02 · 以下为应用提交 `9ee7abd` 的历史评估。后续共享试用入口的验收范围见上表。现有正式源码标签仍为 `v1.0.0`。

[main 的 8 项验收](https://github.com/yunfei00/identity-center/actions/runs/53234335043) 均通过。在保留旧试用库的升级中，身份域、签名公钥、两个合成账号的主体和原有角色均保持一致。试用管理员另获门户操作员角色。普通用户与管理员从资料页和安全页均返回各自首页，两个示例应用的权限仍有区分。

| 范围 | 已验证 | 稳定版前需完成 |
|---|---|---|
| 身份服务与镜像 | 服务发现、单点登录、撤权、过期、旧客户端、隔离 HTTPS 演练 | [镜像扫描](https://github.com/yunfei00/identity-center/actions/runs/53234335043/job/164854613532) 在四个镜像中报告 3 条严重、87 条高危匹配，其中 Keycloak 各 1 条。匹配可能重复，扫描通过只表示运行完成。按实际交付组件评估影响、处置并重测 |
| 中文门户 | 回环访问、应用权限与门户权限分离、账号页返回、部门及操作记录 | 门户仍依赖本机回调、单进程内存会话和本地 SQLite。发布可部署版本前需支持受信 HTTPS 地址和 Secure Cookie，验证管理入口隔离、管理员 MFA、授权边界、会话恢复策略及审计留存 |
| 备份与升级 | 试用库的升级前归档已在独立临时数据库完整恢复，两名合成用户和两个客户端均可核对 | 验证身份库与门户状态的一致备份、独立恢复、升级后新增写入的回退策略及目标环境容量 |
| 在线许可 | 门户内签发、续期、设备名额及撤销 | 保持实验标记。浏览器安装 ID 用于演示，两个示例应用未强制许可。商业交付前另行验证业务后端的许可校验 |

发布基础登录和中文门户无需等待支付或离线许可。生产部署仍须按[部署清单](../deploy/README.md)独立验收。隔离 HTTPS 测试覆盖身份服务模板，未覆盖门户全链路。

## 中文门户历次验收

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
