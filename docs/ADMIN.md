# 简体中文委派管理台评估

## Summit 登录与账号主题

根目录 Compose 将 `themes/summit` 只读挂载到 Keycloak。新建 work 自动选用 Summit，登录页继承 keycloak.v2，个人中心继承 keycloak.v3。保留原生表单、错误提示、语言、找回密码及多因素流程。管理台和 master 不换主题。图形、样式均由本站提供。

个人资料、登录与验证、登录设备共用门户的山湖页头、卡片和导航风格。点击「返回主页」或左上角标志可回到门户，按当前会话显示个人中心或管理工作台。修改资料后先保存更改。返回地址使用主题的 `logoUrl`，不读取请求参数或浏览历史。

本机预览需要运行[中文门户](../portal/README.md)。根目录 Compose 将 `IC_PORT`（默认 8185）传入 Keycloak 的 `IC_PORTAL_URL`。用 ZIP 启动时可将 `IC_PORTAL_URL` 设为实际的门户首页，例如 `http://127.0.0.1:8185/`。仅配置受信的本机回环或 HTTPS 地址。修改环境变量后重启身份服务。重启不会代替已有域的主题选择。

已有测试域先挂载主题并重新创建 identity 容器，在 work 的 Realm settings → Themes 中记录旧值，将 Login theme 和 Account theme 改为 summit。使用独立窗口验证登录、个人资料、退出和再次登录。回退时先恢复原值、验证后再移除挂载。不要重建数据库或覆盖导入已有域。正式环境的主题交付独立评审。

## 中文门户试用范围

用户管理员可在 [中文门户](../portal/README.md) 中创建停用账号、管理状态和会话、将成员加入门户部门、授予或撤销已接入应用的普通角色、查看门户审计。许可试验增加了签发、手动续期与撤销。初始凭据、用户安全设置、客户端配置与平台管理仍使用原生界面。没有实现跨组织的委派隔离、审批或批量导入。

## 1.0.0 初始选择

2027-01-01 · 适用 Keycloak 26.8.4 及本机 work 身份域

沿用原生管理台与个人账号中心。当前验收需要创建和停用用户、授予或移除应用角色、撤销会话和查看审计事件。现有需求没有确定审批人、组织隔离规则或批量导入字段，暂不增加自定义管理后端、用户表或中文管理前端。管理员只能使用本人获授的管理权限。

| 工作 | 当前入口或处理方式 | 验收边界 |
|---|---|---|
| 用户创建、改密和停用 | work → Users，业务用户自助操作使用 Account | S1 覆盖创建和禁用，改密流程需单独验收 |
| 对应用分配 access 或 manager | 用户或组的 Role mapping，按客户端选择 | 同名角色按客户端独立。业务 manager 不产生任何身份域管理权 |
| 用户离职 | 禁用账号、注销会话并复核权限，保留业务历史引用 | 已签发的令牌仍可用于离线读取至过期，两个新版 Web 示例的管理接口在线复核 |
| 审计 | Events 中的用户事件和管理员事件 | 引导配置已开启，关闭管理员事件详情。生产前需核对留存、访问控制和外送脱敏 |
| 委派管理 | [登记服务](../registry/README.md)按单个客户端 UUID 委派 | 已验收跨客户端拒绝。人员、部门和用户组的委派仍需具体范围清单 |
| 邀请审批、批量导入 | 需求澄清后再评估受控流程 | 未实现，不提供管理员通用代理接口 |

## 语言与已有实例

此版本的[登录页](https://github.com/keycloak/keycloak/blob/26.8.4/themes/src/main/resources-community/theme/base/login/messages/messages_zh_Hans.properties)、[原生管理台](https://github.com/keycloak/keycloak/blob/26.8.4/js/apps/admin-ui/maven-resources-community/theme/keycloak.v2/admin/messages/messages_zh_Hans.properties)和[账号中心](https://github.com/keycloak/keycloak/blob/26.8.4/js/apps/account-ui/maven-resources-community/theme/keycloak.v3/account/messages/messages_zh_Hans.properties)均有简体中文资源。新建 work 使用 zh-Hans 和 en，默认 zh-Hans。浏览器语言和用户偏好也会影响显示。已有实例通过 Realm settings → Localization 审核调整，重启不会更新已存在的身份域。master 的管理账号语言单独设置。

## 何时扩大范围

先写出委派主体、可管理对象、准许操作、明确拒绝项、审批人和审计留存要求。按 [Keycloak 管理指南](https://www.keycloak.org/docs/latest/server_admin/index.html) 在隔离域验证，例如仅允许管理员为指定组添加指定应用的 access，同时拒绝跨组读取、管理其他客户端、授予身份管理员和自行提权。广泛的管理角色可能绕过细粒度限制，需用不具备这些广泛权限的合成管理员验收。

若原生能力无法满足已确认的流程，再设计独立的受限管理服务和中文界面。用户、凭据、组织和应用角色仍由 Keycloak 唯一维护，审批记录只引用已验证的主体和目标标识。禁止将服务令牌发给浏览器。
