# 德州练习

一个纯单机的德州扑克练习程序：Pygame 2D 界面、完整下注轮与边池结算、可配置盲注升级，以及按「蒙特卡洛胜率 + 分数凯利 + 85/10/5 行为分布」行动的电脑对手。

无需联网、无需账号；支持 2–8 人牌桌，可打包成单个 Windows exe。

![主菜单](docs/screenshot-menu.png)

| 牌桌 | 翻牌圈行动 |
| --- | --- |
| ![牌桌](docs/screenshot-table.png) | ![翻牌圈](docs/screenshot-flop.png) |

| 摊牌结算 | 暂停 |
| --- | --- |
| ![结算](docs/screenshot-result.png) | ![暂停](docs/screenshot-pause.png) |

5 人桌的防重叠布局：

![5 人桌](docs/layout-5.png)

## 功能

- **完整牌局流程**：发牌、翻牌前/翻牌/转牌/河牌、弃牌/过牌/跟注/加注/全下、摊牌比牌。
- **边池与短码全下**：支持多人全下、主池/边池结算、奇数筹码分配。
- **可配置开局**：初始筹码、1–7 名电脑玩家、小盲（大盲自动为小盲的 2 倍）、是否升盲及升盲参数。
- **两种升盲触发**：按时间（分钟）或按手数；也可同时启用，任一条件先到即升级。升级在下一手生效，暂停时停止计时。
- **AI 对手**：每次行动前做 1500 次蒙特卡洛胜率模拟，分数凯利计算下注额，再按 85% 最优 / 10% 诈唬 / 5% 随机分支行动。所有参数都在 `poker/config.py`。
- **自适应座位**：2–8 人环形布局，人类固定在底部；5 人桌有专门防重叠布局。
- **单文件打包**：`packaging/texas_practice.spec` 已配置 onefile、隐藏控制台、收集全部 pygame 资源与 `assets`。
- **GitHub Actions 自动发版**：推送 `v*` 标签自动构建 Windows exe 并发布 Release。

## 环境要求

- Windows 10/11（开发环境也兼容 macOS / Linux）
- Python **3.8+**
- 依赖由 pip 自动选择：
  - Python 3.8/3.9：`pygame>=2.5.2`
  - Python 3.10+：`pygame-ce>=2.5.0`（API 兼容 pygame，wheel 维护更及时）

## 运行

```powershell
# 1. 进入项目目录
cd 德州项目

# 2. 创建虚拟环境（推荐）
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. 安装依赖
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 4. 启动
python main.py
```

如果 PowerShell 阻止激活脚本，可先执行：

```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

程序不依赖当前工作目录，资源路径由 `poker/resources.py` 统一处理；只要依赖已安装，也可以在任意目录用 `python <项目路径>/main.py` 启动。

## 操作

| 操作 | 方式 |
| --- | --- |
| 调整开局参数 | 点击 `+` / `-` 按钮；初始筹码和小盲注可直接点击数字输入后按 Enter，大盲自动显示为小盲的 2 倍 |
| 开始游戏 | 点击「开始游戏」或按 `Enter` |
| 弃牌 | 按钮 / `F` |
| 过牌或跟注 | 按钮 / `C` |
| 加注 | 按钮 / `R`；用 `+`、`-` 或方向键调整金额 |
| 全下 | 按钮 / `A` |
| 快捷下注额 | 「半池」「底池」「最小」「最大」按钮 |
| 暂停 / 继续 | 右上角按钮 / `Esc` 或 `P`；暂停时 `Enter` 也可继续 |
| 下一手 | 结算后点击「下一手」或按 `Enter` |
| 全屏 | `F11` |
| 退出 | 主菜单右上角「退出」，或窗口关闭按钮 |

## AI 决策逻辑

代码位置：`poker/ai.py`，参数位置：`poker/config.py` 的 `AIConfig`。

1. **胜率**：`poker/equity.py` 用蒙特卡洛模拟当前手牌对若干随机对手的胜率。默认 1500 次，可配置为 1000–5000。
2. **凯利下注额**：用底池赔率近似赔率，计算分数凯利（默认 1/4 凯利），再把金额裁剪到当前合法加注区间，并按大盲整数倍取整。
3. **行为分支**：
   - **85% 最优**：胜率高时下注/加注，胜率低于底池赔率时弃牌，否则过牌/跟注；
   - **10% 诈唬**：中等幅度加注（默认底池的 45%–75%）；
   - **5% 随机**：从当前合法动作中随机选择，金额也在合法范围内随机。
4. AI 只接收 `AIContext`（手牌、公共牌、底池、跟注额、筹码、合法动作等），不直接访问界面；计算在后台线程完成，界面不会卡住。

常用调参：

```python
# poker/config.py
AIConfig(
    simulations=1500,
    kelly_fraction=0.25,
    optimal_probability=0.85,
    bluff_probability=0.10,
    random_probability=0.05,
    thinking_delay_min=0.8,
    thinking_delay_max=1.5,
    post_fold_delay_bonus=0.4,   # 玩家弃牌后，AI 互打再放慢一点
)
```

## 盲注升级

在 `GameSettings` 中配置，界面也会暴露对应开关和数值：

```python
enable_blind_increase = True
blind_mode = "both"          # time / hands / both
minutes_per_level = 10
hands_per_level = 20
increase_kind = "multiply"   # multiply / add
blind_multiplier = 2.0
add_small_blind = 10
add_big_blind = 20
```

规则细节：

- 计时从第一手牌开始，暂停时停止，恢复后继续；
- 只在**手牌结束**时检查升级，避免牌局中途改盲注；
- 升级从下一手牌生效；
- 同时启用时间和手数时，任一条件先满足即升级，并重置两个计数；
- AI 的凯利计算读取当前盲注级别，升盲后自动使用新的大盲作为取整和参考。

## 项目结构

```text
.
├── main.py                     # 入口、DPI、异常日志、打包自检
├── poker/
│   ├── config.py               # GameSettings / AIConfig 默认参数
│   ├── cards.py                # 牌、牌堆、格式化
│   ├── evaluator.py            # 7 张选 5 张比牌与牌型描述
│   ├── pots.py                 # 主池/边池构建
│   ├── engine.py               # 规则引擎：下注轮、合法动作、摊牌结算
│   ├── blinds.py               # 盲注等级、时间/手数计时
│   ├── equity.py               # 蒙特卡洛胜率
│   ├── ai.py                   # 凯利下注 + 85/10/5 决策
│   ├── session.py              # 多手牌生命周期、淘汰、按钮轮转
│   ├── resources.py            # 开发/PyInstaller 资源路径适配
│   └── ui/
│       ├── app.py              # 窗口、缩放、主循环、画面切换
│       ├── theme.py            # 颜色、字体、矢量花色、公共绘制
│       ├── widgets.py          # Button / Stepper / Toggle / SegmentedControl
│       ├── menu_screen.py      # 开局配置界面
│       └── game_screen.py      # 牌桌、座位、操作区、暂停、结算
├── assets/
│   ├── icon.png                # 窗口图标
│   └── icon.ico                # exe 图标
├── packaging/
│   └── texas_practice.spec     # PyInstaller onefile 配置
├── tools/
│   ├── render_screens.py       # 无头渲染截图
│   ├── smoke_play.py           # 无头打一手牌
│   ├── simulate_rules.py       # 随机规则压力测试
│   └── make_icon.py            # 重新生成图标
├── tests/                      # pytest：规则、边池、AI、盲注、UI
├── docs/                       # 截图
├── build.ps1                   # 测试 + 打包 + exe 自检
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

## 测试

```powershell
python -m pytest -q
```

当前测试覆盖：

- 牌型比较、A 低顺子、同花/葫芦/四条等；
- 边池、全下、短码全下不重开加注；
- 盲注升级的时间/手数/倍率/增量语义；
- AI 合法动作、凯利金额边界、三类分支；
- Pygame 无头 UI：菜单配置、过牌/跟注/加注/全下、暂停、结算、2–8 人座位布局。

规则压力测试（随机打牌、检查筹码守恒与牌不重复）：

```powershell
python tools/simulate_rules.py
```

## 打包 Windows exe

### 方式一：一键脚本（推荐）

```powershell
.\build.ps1
```

脚本会依次：安装依赖 → 运行测试 → PyInstaller 打包 → 启动 exe 做无窗口自检，最后输出产物路径、大小和 SHA256。

产物：

```text
dist\德州练习.exe
```

已安装依赖时可跳过安装：

```powershell
.\build.ps1 -NoInstall
```

### 方式二：直接使用 spec

```powershell
python -m pip install -r requirements-dev.txt
python -m PyInstaller packaging/texas_practice.spec --noconfirm --clean
```

`texas_practice.spec` 已包含：

- `onefile` 单文件；
- `console=False`（`-w`，不显示控制台）；
- `collect_all("pygame")`，收集 pygame 的字体、SDL 动态库、子模块；
- `datas=[(assets, "assets")]`，等价于 `--add-data "assets;assets"`；
- `icon="assets/icon.ico"`；
- `pathex` 固定为项目根目录，因此从任意目录调用 spec 都能找到 `main.py`。

### 方式三：纯命令行（不使用 spec）

```powershell
python -m PyInstaller --noconfirm --clean --onefile --windowed `
  --name "德州练习" `
  --icon "assets\icon.ico" `
  --add-data "assets;assets" `
  --collect-all pygame `
  main.py
```

> Windows 下 `--add-data` 的格式是 `"源路径;目标路径"`，分隔符是分号。

### 打包后的自检

exe 支持一个无窗口自检参数，用于确认 Pygame、字体、资源和一张牌桌能正常初始化：

```powershell
Start-Process ".\dist\德州练习.exe" -ArgumentList "--smoke-test" -Wait -PassThru |
  Select-Object ExitCode
```

退出码为 `0` 即通过。普通双击运行不会触发自检。

### 资源路径约定

- **只读资源**（图标、字体等）：`poker.resources.resource_path()`，打包后基于 `sys._MEIPASS`；
- **可写文件**（如崩溃日志 `error.log`）：`poker.resources.writable_path()`，打包后基于 exe 所在目录，避免写入临时解压目录导致退出即丢失。

如果 exe 启动失败，会在 exe 同目录生成 `error.log`；若该目录不可写，则回退到当前工作目录。

## GitHub 自动发版

工作流：`.github/workflows/build.yml`。

触发条件：推送以 `v` 开头的标签，例如 `v1.0.0`。

```powershell
git init
git add .
git commit -m "feat: 德州练习 v1.0.0"
git branch -M main
git remote add origin https://github.com/<你的账号>/<仓库名>.git
git push -u origin main
git tag v1.0.0
git push origin v1.0.0
```

工作流在 `windows-latest` 上：

1. 安装 Python 3.11 与依赖；
2. 运行 pytest；
3. 用 spec 打包 onefile exe；
4. 复制为 ASCII 文件名 `dist/TexasPractice.exe`（GitHub 会把中文资产名回退成 `default.exe`，所以 Release 使用 ASCII 名）；
5. 启动 `TexasPractice.exe` 执行 `--smoke-test` 自检；
6. 通过 `softprops/action-gh-release` 把 `dist/TexasPractice.exe` 发布到 GitHub Releases。

发布前请确认仓库 **Settings → Actions → General → Workflow permissions** 允许读写（工作流已声明 `contents: write`）。

## 已知简化

规则引擎以“能完整、可测试地打完一手牌”为目标，以下细节是刻意简化或标准处理，代码注释中也有说明：

- 不烧牌：烧牌不改变概率和最终结果；
- 奇数筹码：从庄家左手第一位赢家开始依次分配；
- 不做 straddle、ante、run-it-twice、保险、局内补码；
- 电脑玩家出局后不重新买入；
- 一手牌结束后，未跟注的超额下注会退回，底池按主池/边池结算。

如果需要更接近线下牌桌的细节，可以在 `poker/engine.py` 和 `poker/pots.py` 中继续扩展；规则层不依赖 Pygame，可单独测试。

## 杀毒软件误报说明

PyInstaller 的单文件 exe 会把 Python 运行时和依赖打包进一个自解压文件，部分杀毒软件/Windows Defender 可能因此误报，常见表现是：

- 下载后被标记为 `Trojan`、`Wacatac`、`ML.Attribute.HighConfidence` 等；
- SmartScreen 提示“Windows 已保护你的电脑 / 未知发布者”；
- 文件被隔离或直接删除。

这是 PyInstaller 打包程序的常见误报，不代表程序包含恶意代码。处理建议：

1. **从源码构建**：这是最可靠的方式。按本文档安装依赖后运行 `.\build.ps1`，本机生成的 exe 通常不会被拦截。
2. **核对哈希**：Release 页面或构建日志中会给出 SHA256；下载 Release 资产 `TexasPractice.exe` 后可执行
   `Get-FileHash .\TexasPractice.exe -Algorithm SHA256` 对比。
3. **SmartScreen**：点击“更多信息”→“仍要运行”；确认来源可信后再继续。
4. **提交误报**：把 exe 提交给 Microsoft Defender / 杀软厂商做误报分析。
5. **代码签名**：正式分发可购买代码签名证书，对 exe 签名，能显著减少 SmartScreen 提示。
6. 不建议为了运行而长期关闭杀毒软件；如确需添加排除项，请只对确认可信的具体文件操作。

## License

[MIT](LICENSE)
