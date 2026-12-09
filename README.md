# Lucky 快捷入口（飞牛 NAS 应用）

<img src="luckylaunch/ICON_256.PNG" width="96" align="right" alt="icon">

给 **Docker 版 Lucky** 用的小启动器：飞牛桌面点一下，直接在应用窗口里打开 Lucky 后台。
设置了「安全入口」之后记不住那串路径的问题，这个应用帮你解决。

> 第三方社区应用，非飞牛官方、非 Lucky 官方。仅在你自己的 NAS 上运行。

## 它解决什么

Lucky 的后台可以设一个「安全入口」（比如 `/docker/lucky`），设完之后直接访问 `http://IP:16601` 是 404，
每次都要翻书签或者翻记事本。这个应用把「地址 + 端口 + 安全入口」存进飞牛的应用设置，
桌面点图标 = 直接进后台。

## 特性

- **桌面一键进后台**：飞牛窗口里直接内嵌 Lucky 页面，不用记端口、不用记安全入口。
- **右下角有个显眼的「↗ 在新标签页打开」**：想在浏览器标签页里用，点它就行（用户手势触发，不会被弹窗拦截）；
  旁边圆形 `✕` 可以把它临时收起，只留一个小圆点，怕挡住 Lucky 页面右下角内容时用，再点一下恢复。
- **地址不通时说人话**：先探测一次目标地址，失败时显示「连不上这个地址」+ 具体 URL + 检查提示 + 重试，
  而不是浏览器那句「拒绝了我们的连接请求」。
- **配置极简**：只有地址、端口、安全入口三项，端口默认 `16601`。
- **不会手滑丢配置**：设置页留空保存＝沿用上次的值（飞牛的表单不会回显已保存内容，这点很坑）；
  真要清空，在地址里填一个 `-`。
- 纯 Python3 标准库实现，无第三方依赖，常驻内存约 20MB。

## 安装

### 方式一：直接装 `.fpk`（推荐）

1. 从 [Releases](../../releases) 下载 `luckylaunch.fpk`；
2. 飞牛「应用中心 → 手动安装」选择该文件；
3. 装完在「应用中心 → Lucky 快捷入口 → 设置」里填 Lucky 容器的 IP（例如 `192.168.1.100`）、
   端口（默认 16601）、安全入口（例如 `docker/lucky`）；
4. 回到桌面，图标点一下即可。

### 方式二：自己构建

构建依赖：Python 3 + `paramiko`；NAS 上有官方打包工具 `fnpack`（一般位于 `/usr/local/bin/fnpack`）。

```bash
pip install paramiko

# 凭据：环境变量，或当前目录 .fnos_env（FNOS_HOST / FNOS_USER / FNOS_PASS）
python build_fpk.py pack      # 在 NAS 上打包并取回 luckylaunch.fpk
python build_fpk.py install   # 打包 + 卸载旧版 + 安装 + 自检
python build_fpk.py verify    # 只看运行状态
```

## 配置项

| 配置项 | 字段 | 默认 | 说明 |
| --- | --- | --- | --- |
| Docker Lucky 地址 | `wizard_lucky_host` | 空 | `IP` 或 `IP:端口`；留空保存＝沿用上次，填 `-`＝清空 |
| 端口 | `wizard_lucky_port` | `16601` | Lucky 后台端口 |
| 安全入口 | `wizard_lucky_entry` | 空 | 如 `docker/lucky`，前后斜杠可省略 |

保存后写入 `/vol2/@appdata/luckylaunch/luckylaunch.conf`，**即时生效，不用重启**：

```ini
host=192.168.1.100
port=16601
entry=docker/lucky
```

想用纯文本改也行，改完刷新页面即可（服务每次请求都重新读这个文件）。

## 为什么固定「飞牛窗口」打开

试过让桌面入口开新标签页（`type: "url"`、去掉 `gatewaySocket`，完全照抄系统相册的写法），
在带 `service_port` / `app.sock` 的第三方应用上飞牛仍然会内嵌到窗口里——这条路走不通。
所以最终把「新标签页」做成窗口里的按钮：点击属于用户手势，`target="_blank"` 一定生效。

## 目录结构

```
.
├── luckylaunch/                # fpk 源目录
│   ├── manifest                # 应用元信息（appname / 版本 / 端口）
│   ├── ICON.PNG / ICON_256.PNG
│   ├── cmd/                    # 生命周期钩子（start/stop/安装/改配置）
│   ├── config/                 # privilege（以独立用户运行）、resource
│   ├── wizard/                 # 安装向导 + 应用设置页
│   └── app/
│       ├── bin/luckylaunch     # 单文件 Python 服务（Unix socket + 127.0.0.1:18110）
│       └── ui/                 # 桌面入口 config + 图标
├── build_fpk.py                # 打包 / 安装 / 自检
├── gen_icon.py                 # 生成 RGBA 圆角图标
└── docs/使用说明.md
```

## 实现要点

- 一个 Python 文件同时监听 `target/app.sock`（飞牛统一网关，桌面入口走这里）和 `127.0.0.1:18110`（`/healthz`）。
- 网关会把 `/app/luckylaunch` 前缀带进来，服务端做了剥离。
- 地址解析兼容 `192.168.1.100`、`192.168.1.100:16601`、`http://192.168.1.100:16601/lucky`、`[IPv6]`。
- 连通性探测放在浏览器端 `fetch(mode:"no-cors")`：服务跑在 NAS 宿主上，如果 Lucky 容器用 macvlan 独立 IP，
  宿主是访问不到容器的，服务端探测没有意义。

## 兼容性

- 飞牛 fnOS 1.x（x86_64），应用中心可识别。
- Lucky v3（Docker 部署，`gdy666/lucky:v3`）。

## License

[MIT](LICENSE)
