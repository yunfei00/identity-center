# 开发记录

## 2027-01-01 · S0 独立启动与持久化

基线为 `f8e0f86` 及工作区已有的未提交原型。开发分支为 `dev/s0-bootstrap`。按本次授权保留公开仓库，仅提交检查过的源码及脱敏验收结果。生产配置、账号、凭据、日志、数据卷均不入库。

- `2a0792e` 收录原型，固定 PostgreSQL、Keycloak、Node 多平台镜像摘要与 npm 依赖树。增加服务发现、独立 Compose 项目、身份域标记、合成用户授权、重建容器及清理测试。
- PASS · Windows 上 `npm --prefix demo ci --no-audit --no-fund` 与 `npm --prefix demo run build` 完成。Node 24.14.0，npm 11.9.0。
- PASS · `python -m unittest discover -s tests -v` 10 项，含新增的发现文档与隔离防护回归测试。`node --test tests/policy.test.mjs` 10 项。
- BLOCKED · 本机缺少 Docker CLI，未创建本地服务和开发数据卷。容器验收使用 GitHub 托管的 Linux 环境。
- PASS · [GitHub Actions 53146873638](https://github.com/yunfei00/identity-center/actions/runs/53146873638) 在 Ubuntu 24.04 运行 `python3 -m tests.s0`。独立启动、OIDC 发现、签名公钥、引导管理员令牌刷新均成功。只保留数据库卷重建后，身份域标记、用户、客户端角色映射及签名密钥标识均保持。两示例构建、匿名请求拒绝、测试卷清理均通过。
- 剩余风险为现有开发实例与其他架构平台未验收。下一项为 S1 浏览器会话与授权测试，S2 的依赖也已满足。
