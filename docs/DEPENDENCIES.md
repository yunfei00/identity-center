# 1.0.0 依赖记录

源码包只交付源码、依赖声明、构建文件与文档。部署时从各自上游获取二进制文件。原仓库没有指定项目开源许可证，本次发行未替所有者选择许可证。下表记录依赖自身的许可标识。

| 用途 | 组件 | 许可或核对入口 |
|---|---|---|
| 身份服务 | Keycloak 26.8.4 | [Apache-2.0](https://github.com/keycloak/keycloak/blob/26.8.4/LICENSE.txt) |
| 数据库 | PostgreSQL 17 | [PostgreSQL License](https://www.postgresql.org/about/licence/) |
| 反向代理 | Nginx | [上游许可证](https://nginx.org/LICENSE) |
| 演示环境 | Node.js 24 | [Node 及其随附依赖](https://github.com/nodejs/node/blob/v24.x/LICENSE) |
| 浏览器与 API | keycloak-js、jose、esbuild 和平台包 | [npm 锁文件](../demo/package-lock.json) 中分别记录 Apache-2.0 和 MIT |
| Python 报表 | Authlib、joserfc、idna、pycparser、requests、PyJWT、urllib3、charset-normalizer、certifi、cffi、cryptography | [版本清单](../examples/reports/requirements.txt)。本机包元数据列出 BSD-3-Clause、Apache-2.0、MIT、MPL-2.0、MIT-0，cryptography 为 Apache-2.0 或 BSD-3-Clause |
| 验收 | Playwright、greenlet、PyOTP | Apache-2.0、MIT 与 PSF-2.0、MIT |

## 发行时风险

2027-01-02（北京时间）复核 [Linux 上的 Grype 结果](https://github.com/yunfei00/identity-center/actions/runs/53152048783/job/164593241375)。同一公告可能匹配多个包或镜像。此次按扫描器原始匹配数记录，未评估可达性。

| 镜像 | 严重 | 高 | 中 | 低 | 用途 |
|---|---:|---:|---:|---:|---|
| Keycloak 26.8.4 | 1 | 1 | 44 | 32 | 身份服务 |
| PostgreSQL 17 Alpine | 1 | 14 | 6 | 0 | 开发与隔离数据库 |
| Nginx stable-alpine | 1 | 35 | 9 | 0 | HTTPS 模板验收 |
| Node 24 Alpine | 0 | 37 | 20 | 5 | 演示客户端 |

复核时已选用的三个 Docker Hub 标签摘要与上游一致，Keycloak 官方最新稳定发布为 26.8.4。版本一致不能排除风险。上线前对目标架构重新扫描，逐项确认严重及高危项的适用性、受影响组件与修复状态，优先采用有修复的上游镜像或经评审的替代构建，更新摘要后重做回归。未解决的风险需由发布负责人记录处置意见。未将扫描结果解释为生产安全通过。

同一次 npm audit 报告 0 项。按本机隔离环境和 PyOTP 共 14 个固定版本查询 PyPI，版本元数据的漏洞列表均为空。两项检查都不能覆盖镜像内的全部系统组件。

## 复核方式

1. 核对 Compose、Dockerfile 与 TLS 验收文件中的多平台镜像摘要。镜像升级需要重做兼容性、备份恢复与漏洞复核。
2. 用 npm ci 按锁安装。用 npm audit 检查依赖公告。对 Python 使用独立虚拟环境并执行 pip check，再对照 PyPI 同版本的安全公告和许可证元数据。
3. Linux 验收用 [Grype 脚本](../tests/audit_images.py) 更新一次漏洞库，将所选平台的固定镜像逐个导出，在断网扫描容器中分析，公开日志只列严重程度和匹配数。匹配数按组件及公告计，可包含重复或不适用项。作业成功表示扫描完成，风险判断还需结合修复状态与实际部署范围。
4. 正式部署和二进制再分发前，按目标平台复核所有基础镜像、系统包、附带许可证和适用的声明保留义务。检查结果具有时效性。
