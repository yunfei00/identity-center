# Identity Center 1.0.0

首个正式源码版本提供独立身份服务、OIDC 接入契约 v1、应用登记工具和可重复执行的隔离验收。身份引擎固定为 Keycloak 26.8.4，数据存储使用 PostgreSQL 17，演示应用使用 Node.js 24。

**生产风险提示**　[隔离验收](https://github.com/yunfei00/identity-center/actions/runs/53152048783)的 7 个作业均完成。镜像扫描报告 3 条严重、87 条高危匹配。条目可能重复，尚未逐项确认运行时影响。交付包不包含这些镜像，但部署和验收配置会拉取它们。实际部署前请审查[依赖风险清单](https://github.com/yunfei00/identity-center/blob/v1.0.0/docs/DEPENDENCIES.md)，完成修补或风险处置并重新验收。请勿直接将示例配置用于生产。

## 交付内容

- 支持原生简体中文登录、账号自助和应用级角色管理。身份服务可在不启动任何演示应用时独立运行。
- 两个网页客户端使用独立受众。管理检查在线复核当前会话和角色，普通读取保留本地验签。提供独立 Python 报表和 Windows 系统浏览器授权码示例。
- 登记变更先生成预览及摘要。日常维护按单个客户端 UUID 委派，重复执行不产生额外写入。初次批量登记只开放给独立测试域。
- 提供 HTTPS 部署模板、数据库运行角色与迁移角色分离示例、证书轮换、旧客户端兼容、备份恢复及回退演练。

## 从 0.1.0-dev 升级

1. 先固定原镜像和配置，在隔离库验证备份可恢复。保留原签发地址、用户和客户端内部 ID。请勿删除旧数据卷或重复导入覆盖 work。
2. 新建 work 已包含在线复核映射器。已有测试域需在 catalog、records 各自的专属客户端范围内增加名为 live-roles 的 User Client Role 映射器。Client ID 选择本客户端，Token Claim Name 填 live_roles，类型 String，开启 Multivalued 和 Add to userinfo，关闭写入 ID Token、Access Token 和 Introspection。完整配置见 bootstrap/work-realm.json。此操作须由获授权管理员审核执行。
3. 使用新会话验证管理检查。缺少映射器或角色时管理请求会被拒绝。先部署映射器，再更新示例服务。旧应用仍须在各自后端落实高影响操作检查。
4. 旧登记命令须明确选择 --target 或 --isolated-bootstrap。目标 UUID 由管理员单独提供。清单文件不存放凭据。
5. 升级前的完整测试矩阵和回退步骤见[部署检查表](https://github.com/yunfei00/identity-center/blob/v1.0.0/deploy/README.md)。下载后可用 Get-FileHash 核对源码包的 SHA-256。

## 运行边界

根目录 Compose 只用于回环开发。普通只读请求接受未过期的已签发访问令牌，示例期限为 300 秒。真实部署需另行核对域名、生产证书、管理网络、管理员 MFA 与恢复策略、容量及实际应用清单。源码包不含数据库、凭据、镜像或已编译依赖。此版本不自动部署或迁移任何真实账号。
