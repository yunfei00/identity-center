# 报表接入示例

此目录可独立复制到空白 Python 项目中，保持 `examples/reports` 路径。示例只依赖公开 OIDC 端点，运行时无需管理账号、其他业务项目或身份库访问权。仅用于本机测试。Python 3.11 以上版本可用。

## 准备

在仓库根目录创建独立环境并生成两份客户端登记文件。请在新建的测试身份域中操作，只使用合成用户。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r examples/reports/requirements.txt
.\.venv\Scripts\python.exe -m examples.reports.registration reports | Set-Content -Encoding ascii "$env:TEMP\reports.json"
.\.venv\Scripts\python.exe -m examples.reports.registration reports-desktop | Set-Content -Encoding ascii "$env:TEMP\reports-desktop.json"
```

在本机 `work` 域使用 Clients → Import client 分别导入两份配置。为每个客户端各创建一个名为 `access` 的客户端角色，在各自专属客户端范围的 Scope 中明确映射自己的 `access` 角色。保持 Full scope allowed 关闭。先只给合成账号分配网页客户端的角色。自动化示例见 [tests/s2.py](../../tests/s2.py) 的 register 函数。

| 客户端 | 精确回调 | API 受众 | 所需角色 |
|---|---|---|---|
| reports | http://127.0.0.1:8183/callback | reports-api | reports 的 access |
| reports-desktop | http://127.0.0.1:8184/callback | reports-api | reports-desktop 的 access |

## 验收

1. 启动身份中心后运行 `.\.venv\Scripts\python.exe -m examples.reports.server`。浏览器打开 <http://127.0.0.1:8183/>。使用合成账号登录，应显示“报表访问已授权”。
2. 在第二个终端运行 `.\.venv\Scripts\python.exe -m examples.reports.desktop`。程序会打开系统浏览器并等待本机回调，限时 120 秒。登录成功后，桌面端首次请求应返回 403。
3. 分配桌面客户端的 access，重新运行桌面程序，应获授权。撤掉网页客户端角色，重新打开网页入口，网页请求应返回 403。

示例用 Authlib 执行授权码与 S256 PKCE 流程，校验 state、nonce 与 ID Token。API 只接受通过签名、签发者、受众、时间、令牌类型和来源客户端校验的访问令牌。身份引用为 `(iss, sub)`。令牌仅用于一次检查，不落盘。网页端只保存短时登录事务，单进程回环 HTTP 服务不能用于生产。Windows 自动验收通过 Playwright 把授权地址交给系统安装的 Edge。另可用 `python -m tests.windows_browser` 检查本机默认浏览器与 8184 回环通信，该探测不发起登录。
