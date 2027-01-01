# 0.1.0-dev 验证记录

2027-01-01。Windows 本机使用 Python 3.13.5 与 Node.js 24.14.0。Linux 容器测试运行于 GitHub Actions，详见 [开发记录](PROGRESS.md)。

| 状态 | 验证项 | 结果 |
|---|---|---|
| PASS | python -m unittest discover -s tests -v | 13 项，覆盖凭据不覆盖、无预置普通用户、客户端配置、来源、受众、发现、测试隔离及登记限制 |
| PASS | python -m unittest examples.reports.test_example -v | 2 项，覆盖回调绑定和跨客户端角色隔离 |
| PASS | node --test tests/policy.test.mjs | 10 项，使用模拟且假定已完成签名验证的声明测试策略函数，含跨应用角色隔离 |
| PASS | Node 语法与 YAML 基础结构 | 解析通过，所有发布端口绑定本机回环地址 |
| PASS | npm ci、打包、容器启动、身份域导入、PostgreSQL 持久化 | [S0 容器验收](https://github.com/yunfei00/identity-center/actions/runs/53146873638) 检查了重建前后的身份域设置、签名密钥标识、用户和授权 |
| PASS | 真实 OIDC 登录、验签、会话撤销、角色映射、禁用与跨应用 SSO | [S1 浏览器验收](https://github.com/yunfei00/identity-center/actions/runs/53147332785/job/164578445796) 完整等待了 300 秒令牌寿命 |
| PASS | Python 报表应用与 Windows 回环登录 | [S2 Windows Edge](https://github.com/yunfei00/identity-center/actions/runs/53147878163/job/164580153077) 验证授权码、角色隔离和 API 访问 |
| PASS | 登记与幂等迁移 | [S3 受限服务](https://github.com/yunfei00/identity-center/actions/runs/53148946881/job/164583498157) 已验证去重、变更摘要及用户查询拒绝 |
| PASS | 简体中文与管理台评估 | [Edge 验收](https://github.com/yunfei00/identity-center/actions/runs/53148641980/job/164582554587) 确认登录按钮中文，[评估记录](ADMIN.md) 说明原生管理台适用范围 |
| PASS | 配置、备份恢复、补丁升级、旧客户端与回退 | [S5 隔离演练](https://github.com/yunfei00/identity-center/actions/runs/53149544111/job/164585376068) 从 26.8.3 升至 26.8.4 并切回。合成只读管理员 MFA 及审计正文检查通过 |
| NOT_RUN | 本机默认浏览器关联、容量与目标环境生产安全验收 | 见[部署检查表](../deploy/README.md) |

首次联调遵循 README.md。若发现角色映射、受众、签发地址或协议库版本不符，应修复配置并补回归测试。通过单元测试不代表通过集成验收。
