# 开发记录

## 2027-01-01 · S0 独立启动与持久化

基线为 `f8e0f86` 及工作区已有的未提交原型。开发分支为 `dev/s0-bootstrap`。按本次授权保留公开仓库，仅提交检查过的源码及脱敏验收结果。生产配置、账号、凭据、日志、数据卷均不入库。

- `2a0792e` 收录原型，固定 PostgreSQL、Keycloak、Node 多平台镜像摘要与 npm 依赖树。增加服务发现、独立 Compose 项目、身份域标记、合成用户授权、重建容器及清理测试。
- PASS · Windows 上 `npm --prefix demo ci --no-audit --no-fund` 与 `npm --prefix demo run build` 完成。Node 24.14.0，npm 11.9.0。
- PASS · `python -m unittest discover -s tests -v` 10 项，含新增的发现文档与隔离防护回归测试。`node --test tests/policy.test.mjs` 10 项。
- BLOCKED · 本机缺少 Docker CLI，未创建本地服务和开发数据卷。容器验收使用 GitHub 托管的 Linux 环境。
- PASS · [GitHub Actions 53146873638](https://github.com/yunfei00/identity-center/actions/runs/53146873638) 在 Ubuntu 24.04 运行 `python3 -m tests.s0`。独立启动、OIDC 发现、签名公钥、引导管理员令牌刷新均成功。只保留数据库卷重建后，身份域标记、用户、客户端角色映射及签名密钥标识均保持。两示例构建、匿名请求拒绝、测试卷清理均通过。
- 剩余风险为现有开发实例与其他架构平台未验收。下一项为 S1 浏览器会话与授权测试，S2 的依赖也已满足。

## 2027-01-01 · S1 浏览器与实际令牌

基线 `dd1e3c5`，实现 `571a3c4`。加入独立 Chrome 会话、真实授权码交换、受众负例、角色切换和到期前后请求。保留原始 300 秒有效期及 API 校验规则。

- PASS · [GitHub Actions 53147332785](https://github.com/yunfei00/identity-center/actions/runs/53147332785/job/164578445796) 运行 `python -m tests.s1`。一次输入凭据，两客户端获得相同的主体和会话。两个应用分别验证 manager 的 200/200、access 的 200/403、无授权的 403/403。跨应用、ID Token 和正确 azp 但错误受众的实际签名令牌均被拒绝。
- PASS · 本次抽样中撤权后 0.10 秒内刷新验证了新权限，撤销会话和禁用账号后分别在 0.06 秒、0.01 秒内观测到刷新被拒。旧访问令牌在到期前约 2 秒仍获准，到期后约 1 秒两端均返回 401。这些是单次观测，不能用作时延保证。
- 残留风险为离线验签的旧访问令牌可继续使用至过期。生产高影响操作仍需在线会话和最新授权复核。S3 与 S4 的前置验收已通过。

## 2027-01-01 · S2 第三方应用与 Windows

基线 `571a3c4`，实现 `bf21732`。在 examples/reports 新增独立的 Authlib 网页和桌面客户端、只读 API 与登记文件生成器。未改动身份中心、域引导文件和两个原有客户端。

- PASS · 本机虚拟环境 `python -m pip check` 和 `python -m unittest examples.reports.test_example -v`，2 项覆盖 PKCE、回调绑定和角色隔离。
- PASS · [Windows 2025 托管机](https://github.com/yunfei00/identity-center/actions/runs/53147878163/job/164580153077) 使用官方 Keycloak 26.8.4 压缩包、临时开发数据库与已安装的 Edge 执行 `python -m tests.s2`。通过管理 API 登记两个客户端，同一合成用户的网页访问获准，桌面回调后 API 先返回 403，单独授权后返回 200。撤销网页权限后网页返回 403。
- NOT_RUN · 自动化将地址交给 Edge，未检验用户电脑的默认浏览器关联。示例没有持久保存刷新凭据。后续需在目标 Windows 版本验收默认浏览器启动和企业浏览器策略。

## 2027-01-01 · S3 声明式登记

基线 `e64f295`，首版 `7cbf7d1`。新增登记清单、离线校验、只读预览、变更摘要、受限服务执行和执行后核对，拒绝接管未标记客户端。

- PASS · `python -m unittest discover -s tests -v` 13 项。两份清单分别通过 `python -m registry.register validate`。
- FAIL · [第一次联调](https://github.com/yunfei00/identity-center/actions/runs/53148373128/job/164581718311) 未得到预期的用户读取拒绝状态。依据官方管理接口规范，在 `bc1955e` 为执行服务添加可选 kc-admin-api 范围并在申请令牌时显式请求。
- FAIL · [第二次联调](https://github.com/yunfei00/identity-center/actions/runs/53148641980/job/164582554252) 确认用户读取返回 403，但后续登记收到 403。`8998d8f` 仅在隔离验收域中由管理员放行 oidc-audience-mapper，保持管理服务无身份域管理权。

- PASS · [第三次联调](https://github.com/yunfei00/identity-center/actions/runs/53148946881/job/164583498157) 运行 `python -m tests.s3`，用户查询被拒、变更摘要不匹配被拒，两客户端的预览、新建、更新、角色映射与重复执行零写入均通过。仍需限制服务可以管理的客户端范围，测试域的映射器白名单不能直接部署到共享环境。下一项为 S5。

## 2027-01-01 · S4 管理台评估

基线 `7cbf7d1`，评估及变更见 `bc1955e`、`8998d8f`。

- PASS · [原生管理台评估](ADMIN.md) 决定继续使用 Keycloak，不增加自建身份表或管理后端。按 26.8.4 版本资源将新 work 域的简体中文标识调整为 zh-Hans。[Windows Edge 测试](https://github.com/yunfei00/identity-center/actions/runs/53148641980/job/164582554587) 运行 `python -m tests.s2` 确认原生中文登录按钮和后续授权。
- NOT_RUN · 未执行全部管理台翻译覆盖、跨部门委派和审批流程测试。未收到具体委派范围，不给业务管理员分配身份域权限。若确认委派对象与操作范围，再以合成管理员验收。

## 2027-01-01 · S5 发布前演练

基线 `8998d8f`，实现 `c124f0d`、`c6042f0`。新增 HTTPS Compose 与 Nginx 模板、部署检查表及 PostgreSQL 备份、升级、旧客户端、管理员动态口令与回退演练。使用临时证书、合成账号与独立数据库卷，不上传备份和凭据。

- PASS · 本机复核 `python -m unittest discover -s tests -v` 13 项，`python -m unittest examples.reports.test_example -v` 2 项，`node --test tests/policy.test.mjs` 10 项。`python -m pip check` 和 `npm --prefix demo run build` 通过，`npm --prefix demo audit --json` 本次报告 0 项。
- FAIL · [首次配置测试](https://github.com/yunfei00/identity-center/actions/runs/53149433750/job/164585025207) 的 Nginx 无法在隔离容器绑定示例地址。改为在临时副本使用两个回环监听地址。
- PASS · [模板验收](https://github.com/yunfei00/identity-center/actions/runs/53149544111/job/164585376068) 经 `docker compose -f deploy/compose.https.yaml config --quiet` 和容器内 `nginx -t` 检查。
- PASS · 同一任务执行 `python -m tests.s5`。停止 26.8.3 后用 pg_dump 导出，pg_restore 在新卷恢复并用 26.8.4 启动。签名密钥标识、用户与授权保留。检出 `2a0792e` 的 catalog 客户端，Chrome 登录和两项 API 授权通过。管理事件无请求正文，合成只读管理员完成 TOTP 注册并在新会话中使用密码和动态口令。原卷重新配合 26.8.3 通过回退检查，两个临时卷均已移除。
- NOT_RUN · 目标环境的端到端 HTTPS、外部数据库角色、完整日志脱敏、正式管理员 MFA 策略及恢复预案、容量和旧客户端全量矩阵未验收。未执行真实迁移、生产部署、打标签或对外发布。
- BLOCKED · 正式候选版本需要目标环境验证和发布流程。继续保留 0.1.0-dev。下一步由发布流程核对[待解决风险](../deploy/README.md)，并在隔离预发布环境复测。

## 2027-01-01 · 1.0.0 源码发布

基线 `b40ec7f`。本轮已取得合并 main 并公开发布 v1.0.0 的授权。S5 的源码发布阻塞解除，真实站点部署、业务数据迁移及生产放行仍由独立流程负责。

- `5a8aa57` 增加 UserInfo 实时授权复核、密钥轮换、邮箱变化后的主体检查与两个基线客户端的登录回归。FAIL · [首次边界复测](https://github.com/yunfei00/identity-center/actions/runs/53150881891/job/164589561137) 中断网管理请求的超时挤占了到期前读取窗口。`37c845e` 将离线管理测试提前，保持真实 300 秒寿命及过期前后的独立断言。
- `7f907d8` 增加生产模式的 TLS 和独立数据库角色测试。FAIL · [冷启动复测](https://github.com/yunfei00/identity-center/actions/runs/53151385401/job/164591131933) 提前退出，旧诊断信息不足。改用明确的容器状态和退出码。PASS · [重新运行](https://github.com/yunfei00/identity-center/actions/runs/53151765521/job/164592341781) 的受信链、入口隔离、数据库 TLS 与角色、日志标记、证书轮换、并发读取全部通过。
- PASS · `9fdbac2` 在 `python -m tests.s3` 中验证按单一 UUID 配置的细粒度权限。实际服务账号不能新建客户端、修改其他客户端或读取用户。两个旧客户端在 `python -m tests.s5` 中经过升级后的实际认证和授权检查。
- PASS · Windows 本机 `python -m tests.windows_browser` 验证了默认浏览器关联。Python 主测试 15 项、报表示例 2 项、Node 策略 17 项均通过，pip check 和 npm 构建通过。核对了 14 个 Python 依赖版本的 PyPI 公告，当次返回均为零。依赖及许可见[清单](DEPENDENCIES.md)。
- FAIL · 首次容器审计未能启动扫描。`87f0ab8` 将数据库更新单独执行，定位到非 root 容器无法写入临时目录。`9943b72` 提供私有临时空间，保留非 root 和离线扫描限制。
- PASS · 2027-01-02 北京时间复核 [完整候选代码验收](https://github.com/yunfei00/identity-center/actions/runs/53152048783)，7 个作业全部成功。两个客户端的原令牌在只读到期前仍可用，管理检查在撤权、停用、注销后立即拒绝，身份服务停机返回 503。签名密钥轮换保留旧公钥，邮箱变更后主体保持不变。
- PASS · `python3 -m tests.audit_images` 完成固定镜像清单扫描。仍有 3 条严重、87 条高危匹配，见[依赖清单](DEPENDENCIES.md)。扫描完成不等于风险解除。
- NOT_RUN · 未对生产域名、证书、客户业务、真实管理员、恢复时限或负载指标执行现场验收。下一步按目标环境的独立发布流程处置镜像风险并复核[上线条件](../deploy/README.md)。

## 2027-01-02 · 1.5 品牌界面开发

基线 `9576107`。新增 Summit 登录和账号主题，保留上游认证模板与脚本。新建 work 使用只读挂载，存量域手动切换与回滚见 [管理说明](ADMIN.md)。Windows 工作流增加移动端布局与账号中心断言。

- PASS · `python -m unittest discover -s tests` 15 项、`python -m unittest examples.reports.test_example` 2 项、`node --test tests/policy.test.mjs` 17 项。
- PASS · 本地 Keycloak 26.8.4 ZIP、便携 JRE 21、独立 H2 库和 Edge Playwright 验证中英文登录标题、390 和 1360 像素布局、合成账号登录和个人中心品牌资源。
- NOT_RUN · 生产部署和存量域变更。上游界面升级须复测样式。下一步开发独立管理门户和受限管理接口。

## 2027-01-02 · 2.0 中文门户开发

基线 `30265c9`。增加独立门户、受限管理 API、服务端会话、用户状态、应用角色分配、部门、操作审计。身份数据继续由 Keycloak 保存。登记和回环限制见 [门户文档](../portal/README.md)。

- PASS · `npm --prefix portal run build`、`npm --prefix portal audit --audit-level=high`、`python -m pip check` 和 15 项 Python 测试。Vue 构建通过，npm 检查无已知匹配。
- PASS · 本机隔离域使用 Edge 调用 `tests.portal_check.exercise`。检查普通业务管理员越权拒绝、CSRF 拒绝、管理人员自修改拒绝、权限分配、实时权限读取、部门加入退出、停用并注销、恢复、审计及撤销操作员权限。检查 1440 和 390 像素布局。
- NOT_RUN · 生产环境、跨节点会话和真实业务接入。本机没有 Docker，完整隔离卷及其他版本回归交给分支工作流。下一步评估在线软件许可和设备名额。

## 2027-01-02 · 3.0 在线授权试验和 Windows 回归

基线 `3ae3349`。加入在线许可、手动订阅续期、按浏览器安装 ID 绑定和解绑、容量限制、撤销与审计。独立许可表仅通过签发者、主体和应用引用用户。

- FAIL · [首次 Windows 回归](https://github.com/yunfei00/identity-center/actions/runs/53183413857/job/164692089048) 在新的第二个标签页检查中退出。Edge 本地复现单页快捷方式无法继续创建同一上下文中的标签页。
- PASS · 显式创建浏览器上下文并等待品牌图加载后，本机 Edge 复验第二页单点登录。首次 [Chrome 门户作业](https://github.com/yunfei00/identity-center/actions/runs/53183413857/job/164692089156) 通过。
- PASS · `npm --prefix portal run build`、`python -m unittest tests.license_check` 和本机独立测试域 `tests.portal_check.exercise`。覆盖四个请求争一份名额、到期边界、角色撤回、跨账号拒绝、绑定幂等、换绑、续期防重复和许可撤销。
- NOT_RUN · 硬件识别、离线校验、真实支付、正式部署。当前只提供门户内在线试用，不改写演示客户端的业务逻辑。下一步检查完整分支 CI。

## 2027-01-02 · 开发分支回归

基线 `c679f30`。在 `bb2d2a6` 修正个人中心安全设置链接，增加第二标签页的路径断言。HTTPS 演练改用专用回环端口 19443，保留 HTTPS 地址、证书链验证和管理入口隔离断言，并仅补充错误类别。

- PASS · [Windows 复测](https://github.com/yunfei00/identity-center/actions/runs/53183862458/job/164693504519) 与 [门户验收](https://github.com/yunfei00/identity-center/actions/runs/53183862458/job/164693504632)。
- FAIL · [该轮 HTTPS 作业](https://github.com/yunfei00/identity-center/actions/runs/53183862458/job/164693504612) 显示数据库和身份服务运行中，测试代理以状态 1 退出。最初日志没有给出根因。
- PASS · 本机 `bash -n tests/tls.sh`、`npm --prefix portal run build`、Edge 隔离验收及单独预览复核。签发合成订阅、绑定、验证和解绑、两个应用 SSO 和权限差异、安全设置页均符合预期。
- PASS · [完整回归](https://github.com/yunfei00/identity-center/actions/runs/53184343467) 八个作业全部通过。S1 保留真实 300 秒寿命，两个示例在过期前仍可读取，在到期后一秒复测均拒绝旧令牌。测试端口调整后 HTTPS 演练通过，旧失败具体原因未证实。
- NOT_RUN · 未合并主分支、发布正式版本、升级已有试用服务器或接入真实用户。下一阶段需按发布范围复核依赖风险、正式部署约束和商业授权策略。

## 2027-01-02 · 账号页风格与返回入口

基线 `696d21a`。沿用原生账号表单和安全操作，统一 Summit 账户页与门户的页头、侧栏、输入控件、安全卡片及移动端布局。新增中英文首页链接，使用部署配置的固定门户地址。账号资料刷新和安全页跳转加入门户回归测试。

- PASS · `python -m unittest discover -s tests` 15 项、`python -m unittest examples.reports.test_example tests.license_check` 4 项、`node --test tests/policy.test.mjs` 17 项及 `node --check themes/summit/account/resources/js/navigation.js`。
- PASS · 本机隔离预览调用 `tests.portal_check.account_roundtrip`。普通账号和管理账号在 1360 像素资料页刷新后、390 像素安全页均可返回各自首页。核对两个页面的桌面与移动渲染。
- FAIL · 首次补充检查在 320 像素的英文设备页等待桌面列表标识超时。PASS · 核对原生小屏布局的实际标题、列表和返回动作后，确认设备页无横向溢出，并成功回到门户。
- PASS · [开发分支隔离验收](https://github.com/yunfei00/identity-center/actions/runs/53217564639) 覆盖提交 `c093a32`，8 项均通过，包含账号页返回、门户权限、单点登录和令牌过期检查。
- NOT_RUN · 未调整腾讯云或生产实例。主题依赖 Keycloak 26.8.4 的界面结构，下次升级时需复核返回入口和移动端布局。

## 2027-01-02 · 合并主分支、试用升级与发布评估

基线 `9576107`。获授权将 `dev/identity-portal` 快进合并至 main 的 `9ee7abd`，在已有隔离试用实例升级主题并增加中文门户。保留原始配置、数据库卷和回环访问方式。已有域通过管理 API 单独登记门户和切换主题。

- PASS · `git diff --check`、`npm --prefix portal ci --ignore-scripts`、`npm --prefix portal run build`、离线依赖检查和 `python -m unittest tests.license_check` 通过。[主分支回归](https://github.com/yunfei00/identity-center/actions/runs/53234335043) 8 项通过。
- PASS · `pg_dump -Fc`、摘要核对和断网临时库 `pg_restore --exit-on-error --single-transaction` 通过。已复核原有两个合成账号和应用。身份容器重建后 `python3 check_ready.py` 通过，域标识、签名公钥、账号主体与原有角色均保留。
- PASS · 隔离 Edge 会话调用 `tests.portal_check.authenticate`、`account_roundtrip` 及 `tests.s1.login`、`check_api`。两种身份登录、管理接口权限、资料页刷新、移动安全页返回及两个应用的单点登录通过。管理接口对普通用户返回 403。门户开机自启配置、回环监听及 SQLite 完整性检查通过。
- NOT_RUN · 生产部署、真实数据迁移、跨存储联合恢复、商业许可强制执行和新稳定版发布。下一步按[稳定版评估](VERIFICATION.md#稳定版评估)处置镜像匹配项并验证门户正式部署和升级流程。

## 2027-01-02 · 公网与内网 HTTPS 试用入口

基线 `04429ef`。分支 `dev/https-portal` 的应用提交 `9af8e38` 将固定 HTTPS 入口与本机后端分离，提供 IP、域名及自定义端口的[试用部署步骤](../deploy/shared/README.md)。使用独立 Compose 项目、全新卷、合成账号及原生 MFA。旧试用实例保持原有入口，两个实例不共用身份与口令。已获合并 main 与部署公网试用授权。

- PASS · `npm --prefix portal run build`、`python -m unittest discover -s tests` 15 项、`python -m unittest tests.https_check tests.license_check examples.reports.test_example` 8 项和 `node --test tests/policy.test.mjs` 17 项。检查了固定来源、HTTPS 回调、Cookie 和错误配置拒绝。
- FAIL · 备选高端口的公网连通性检查超时。PASS · 标准 HTTPS 端口可达，HTTP-01 校验路径通过。初次按本机平台解析证书依赖时包含 Windows 专属包，改用 Linux 目标环境生成锁定清单。改用 Certbot 的命令入口后 IP 证书签发、链校验和独立续期检查通过。
- PASS · `docker compose config --quiet`、`python3 -m deploy.shared.setup` 与 `nginx -t`。回环预验收使用真实 IP 证书，管理台、master、健康和指标均不可访问。受限操作员在独立 Edge 中完成首次 TOTP 绑定和二次登录。两类账号的资料、安全页、退出、接口权限均通过。已删除一次性验收身份与引导管理员，身份容器卸载引导凭据后重启，保留两名试用用户。已校验初始 PostgreSQL 归档与 SQLite 快照。
- PASS · [分支验收](https://github.com/yunfei00/identity-center/actions/runs/53237774781) 8 项通过，包括 SSO、真实过期边界、Windows、HTTPS、升级与回退。镜像扫描完成，Keycloak 仍有 1 条严重和 1 条高危匹配，需进一步评估实际影响。
- PASS · 快进合并后，[main 验收](https://github.com/yunfei00/identity-center/actions/runs/53238546012) 覆盖部署提交 `137dced`，8 项通过。切换前核对了源码和前端产物。Windows 外网直接连接 HTTPS，证书、签发者、登录跳转、普通账号权限、资料和安全页返回及退出均通过。原生管理入口对外返回 404，未登录访问用户接口返回 401。原域名证书指纹未变，旧 HTTP 首页和 SSH 试用入口仍返回 200。
- PASS · 证书检查定时器已启用，续期检查和单独的重载动作执行成功。复核时门户异常重启次数为 0。公网试用域与旧试用域分别管理，不含旧示例应用及授权。
- NOT_RUN · 未接入真实业务用户，未在公司网络安装内网证书，未等待首次证书实际续签。下一步在正式上线前评估镜像匹配项、管理员恢复和双库联合恢复，现场核验网络边界与证书更新。
