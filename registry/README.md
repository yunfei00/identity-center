# 本机应用登记

每个文件管理一个 `work` 域里的公开 OIDC 客户端。当前只允许精确的本机回环地址、授权码和 S256 PKCE。配置中必须给出应用标识、web 或 desktop 类型、负责人代号、登录及退出回调、API 受众和完整客户端角色列表。仓库里的两份示例对应 Python 报表应用。请在独立测试域使用登记工具或手动导入其中一种途径。

## 一次性配置

身份域管理员在测试域建立专用机密客户端 `client-registry`，只启用服务账号，关闭标准、隐式和密码流程以及 Full scope allowed。保留 basic、roles 范围，添加 [kc-admin-api 可选范围](https://www.keycloak.org/docs/latest/server_admin/index.html#_admin_permissions)，由工具申请管理 API 专用受众。为其服务账号分配 work 域 realm-management 的 manage-clients，在专属 Scope 中只映射该管理角色。不要授予 realm-admin、用户管理或 master 权限。自动化创建过程可参考 [tests/s3.py](../tests/s3.py) 的 provision 函数。

Keycloak 26.8.4 还限制客户端管理员能创建的协议映射器。仅在独立测试域，由身份域管理员将域属性 `allowedProtocolMapperTypesForClientAdministrators` 设为 `oidc-audience-mapper`。这项设置影响该域内所有客户端管理员。登记服务本身不得修改该白名单。未经评审不得沿用到共享环境。详见 [Keycloak 映射器权限检查](https://github.com/keycloak/keycloak/blob/26.8.4/services/src/main/java/org/keycloak/services/resources/admin/ProtocolMappersResource.java)。

此权限可管理整个 work 域的客户端，包含其他客户端的敏感配置。工具内的标记检查仅限制正常执行路径。凭据只能交给受控的测试执行进程，生产前须按目标客户端进一步限制权限并独立保护审批记录。参见 [Keycloak 管理权限说明](https://www.keycloak.org/docs/latest/server_admin/index.html#_fine_grain_permissions)。

## 审查与执行

从仓库根目录运行。validate 可离线执行。其余命令需要由密钥管理工具向当前进程注入 `REGISTRY_SECRET`。不要将值写入清单、命令行或日志。

```powershell
python -m registry.register validate registry/reports.json
python -m registry.register plan registry/reports.json
$approval = Read-Host '输入审查通过的摘要'
python -m registry.register apply registry/reports.json --approve $approval
python -m registry.register plan registry/reports.json
```

先阅读计划中的目标配置及 changes，再将 approval 字段的值用于执行。摘要绑定当前目标、客户端内部标识及计划差异，只用于检测计划变化。请一次只运行一个写入进程。管理 API 的多次写入没有跨请求事务，失败后应重新预览再决定是否继续。成功后 changes 应为空。登记桌面客户端时换用 reports-desktop.json。

只更新带有本工具标记的客户端，允许新增角色及其范围映射，回调和负责人变化需重新预览。已有未托管客户端、禁用客户端、变更客户端类型、替换受众和删除角色需专项迁移。不登记用户授权，不自动接管已有实例，也不修改启动导入文件。
