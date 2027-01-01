# 彝汉大词典 OCR

Windows 桌面源码项目（Python 3.11、PySide6、PaddlePaddle、PaddleFormers）。模型采用 NuosuBburma-OCR 的 PaddleOCR-VL 微调权重，按照模型作者的单图推理接口调用 PaddleFormers，而不是把生成式模型当作普通 PaddleOCR 检测/识别权重。默认 CPU；速度和内存需求较高，未验证 CPU 上所有算子兼容性。项目未在 Windows 或实际词典上完成端到端测试。

## 文件与资源

- `main.py`：入口；`app/`：窗口、框选、文档、OCR、SQLite、路径。
- `data/yi_chars_1165.json`：U+A000–U+A48C 的 1165 个音节，按码位排序。
- `data/dictionary/彝汉大词典.pdf`：**需要自行放入有权使用的原始 PDF**。源码包未附词典。
- `models/NuosuBburma-OCR/`：运行下载脚本生成，不在源码包内。
- `scripts/build.ps1`：PyInstaller onedir 打包；`.github/workflows/release.yml`：标签发布。

## 本地运行

在 Windows 64 位安装 Python 3.11（仅开发时需要），在项目根目录打开 PowerShell：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/download_model.py
.\.venv\Scripts\python.exe main.py
```

先放入词典 PDF。下载模型需要联网及足够磁盘空间。模型来源默认 Hugging Face 的 `nanxidajun/NuosuBburma-OCR`，可用环境变量 `MODEL_REPO`、`MODEL_REVISION` 指定仓库和提交版本。建议发布时固定 revision 并锁定已验证的依赖版本。模型作者的参考环境为 Linux GPU；Windows CPU、PaddleFormers 依赖及 PyInstaller 动态导入需要实际验证，不能保证在所有 Windows 环境可用。若安装失败，先查看具体依赖报错，不要混装 GPU 与 CPU 版 Paddle。

## 操作

默认打开词典；也可导入 PDF 或图片。点击“框选”，在中间拖动矩形，松开鼠标后按 Enter，输入一个列表中的彝文字并确认。右侧显示该字最近一次绑定的图；重复绑定会保留旧样本。数据保存在 `%LOCALAPPDATA%\YihanDictOCR\mapping.sqlite3`，不会写入打包资源目录。当前界面仅显示最近样本，没有样本切换或删除功能。

全部 1165 字均有样本后点击“识别”。后台逐页以 200 DPI 渲染 PDF，结果显示在下方；可导出 UTF-8 TXT 或 HTML。框选使用 300 DPI。映射样本用于完整性检查，不参与模型训练或推理。识别结果保留模型返回的换行，不能保证精确还原原书版面；需人工校对。图片导入时识别该图片。PDF 渲染器并非完整 PDF 引擎，复杂页面可能出现遗漏，应与原书对照。

## 本地打包

在已激活的虚拟环境中执行 `./scripts/build.ps1`；也可用 ` .\.venv\Scripts\python.exe -m PyInstaller ...`，完整参数见脚本。脚本要求词典和模型存在。输出 `dist/YihanDictOCR/`，入口为 `YihanDictOCR.exe`。必须保留整个目录，包括 `_internal`，不要单独移动 EXE。PyInstaller 会内置 Python 及收集到的依赖；需在无 Python、断网的干净 Windows 机器上验证模型加载、渲染、识别及导出。部分第三方库可能需要额外的动态库或资源收集，未验证前不要宣称完全离线可用。系统运行库、CPU 指令集和硬件仍须满足 Paddle 要求。

## GitHub 发布

1. 将源码上传 GitHub。把有权分发的 PDF 放入指定目录；`.gitattributes` 为该文件启用 Git LFS，确保仓库已启用 LFS 且额度足够。不能公开分发的词典不要上传公开仓库。
2. 在仓库 Settings → Actions → General 中允许工作流运行并授予工作流发布所需的 Contents 写权限（组织策略可能限制）。
3. 推送标签，例如 `v1.0.0`。工作流下载模型、安装依赖、打包并压缩整个目录，成功后创建 Release。若标签已存在，请使用新标签。GitHub Release 单附件有大小限制（2 GiB），若 ZIP 超限需改为分卷或其他分发方式；模型及依赖的实际体积不保证在 3–5 GB 内。
4. 用户从 Release 下载 ZIP，完整解压后运行 `YihanDictOCR.exe`。首次使用前请核验来源。模型与词典必须随包分发，遵守各自许可；本项目不提供词典版权授权。

模型参考：https://huggingface.co/nanxidajun/NuosuBburma-OCR
推理参考：https://github.com/nanxidajun/nuosubburma-ocr-paddleocr-vl

## bburmazhy 1.0.0 更新

- Windows EXE：bburmazhy，图标使用提供的 PNG 转 ICO；版本资源见 assets/version_info.txt。
- data/yi_pinyin.json 由本项目 1165 字的 Unicode 字符名中 YI SYLLABLE 部分转小写生成。Unicode 音节名称使用规范彝文罗马字转写；仍应与词典实际拼音拼写核对。
- 校验仅处理行首连续彝文、空白、连续拉丁字母的格式。其他排版不自动修改。默认仅提示复核；勾选自动修正后，只有整段拼音完全匹配、单字替换唯一且编辑距离不超过 1 才替换。拼音本身也可能识别错误，因此自动修正仍需复核。
- 校验记录附在每页识别结果中，随 TXT/HTML 导出。此版本没有验证真实词典版式或模型推理效果。
- 词典 PDF 和模型权重仍需按原说明提供；本源码包不包含二者。Windows 打包及模型接口尚需实机验证。

## 词典分卷（新增）

将 `彝汉大词典.zip` 和 `彝汉大词典.z01` 至 `彝汉大词典.z11` 放入 `data/dictionary/`；也支持 `.z1` 至 `.z11`。不要改成普通 ZIP，也不要单独解压某一卷。确认压缩包确实为 ZIP 分卷，而非仅改了扩展名的其他格式。

CI 使用 7-Zip 从 `.zip` 入口解压，生成 `data/dictionary/彝汉大词典.pdf` 后打包。Windows 本地构建需先安装 7-Zip，并运行 `python scripts/extract_dictionary.py`。如果已有 PDF 则直接使用。运行时无需 7-Zip。

GitHub 普通 Git 单文件限制 100 MiB；分卷仍超限时使用 Git LFS（注意 LFS 存储与流量配额），本项目已配置这些分卷的 LFS 属性，工作流启用 LFS 拉取。上传前确认 LFS 对象已上传而非仅提交指针。构建还需要足够临时磁盘空间。请仅上传有权使用和分发的词典。

若分卷格式不受 7-Zip 支持或文件加密，构建会报错；需先确认压缩软件、格式及密码，不会自动绕过密码。此修改未用实际词典分卷验证。


---

## 版本更新与构建历史


# bburmazhy 1.0.4

- 左侧可按默认、数量、拼音排序，支持正序、倒序及颜色筛选。拼音按指定声母、韵母、声调顺序排列（无声母在前；声调 1、2、3、4）。数量相同按码位排序。
- 颜色：0 黑；1–10 白；11–50 绿；51–200 蓝；201–500 紫；501–1000 红；1001 以上粉（#FFC0CB）。白字使用深灰底以便阅读。
- 中间页码：PDF 页 = 前置页 A + 正文页 B。设置 A 后点击“设为默认”保存到本机；输入 B 后点击“跳转”。页码从 1 开始。
- 右侧图片右键双击跳到原始页，再右键双击同一图片返回跳转前页面。左键双击仍放大预览。
- 原有框选、OCR、导出和构建流程保留。

本次仅进行源码语法检查，未在 Windows 上进行 GUI、模型推理或 GitHub Actions 实际构建测试。词典 PDF 和模型资源仍按原 README 配置。


# bburmazhy 1.0.3

- 左侧列表显示每字样本数；点击“刷新”重新统计。
- 右侧缩略图显示红色边框及对应彝文；边框仅用于预览，不写入原图。
- 按住中键拖动页面；滚轮缩放；左键双击中间页面恢复适配大小。
- 左键拖动框选，Enter 确认。页面可在扩展画布范围内平移。
- 保留原项目的词典分卷、模型下载、识别和导出流程。

上传时保留 data/dictionary 下原有分卷。Windows 编译及界面尚需实机验证。


# bburmazhy 1.0.2 界面更新

- 滑动页面滑块时提示页码，松开后切换。
- 按住鼠标中键拖动页面；滚轮缩放。
- 左键拖动直接框选，松开后按 Enter 绑定，Esc 取消。
- 框线使用 Qt cosmetic pen，保持屏幕单像素，不进入裁剪图片。
- 左侧输入框过滤彝文；选中字后右侧显示该字的全部样本。
- 右侧可搜索全部样本（按彝文、页码、编号），或点击显示全部图片。双击放大，快速三击跳转来源页。
- 版本仍为 1.0.2。原有 OCR、Word 导出、全文搜索及构建文件保留。

本次仅修改界面和样本查询，未进行 Windows 实机编译测试。词典分卷及模型不包含在源码包中。


# bburmazhy 1.0.2

新增 Word 导出及识别结果搜索。完成 1165 字绑定后点击识别，等待逐页识别结束，再导出 DOCX。Word 正文按 OCR 行序输出，附录包含原页面图像作为排版参考；当前 OCR 接口仅返回文本，不能保证精确还原原书版式。搜索识别文本后可跳转对应 PDF 页；未识别扫描页不支持直接全文搜索。切换文档后请重新识别，避免结果与来源混淆。词典分卷及模型仍需按原说明提供。Windows 构建和模型推理尚未实测。

搜索还可选择“已框选的 PDF 页面”：对当前文档已绑定的页面按需重新 OCR 后搜索，可能耗时。搜索结果弹窗显示该页识别文本并跳转页面。全文 Word 导出为可编辑文字加原页图像附录，不是逐坐标还原版式。


# bburmazhy 1.0.1 界面更新

- 中间页面自动按比例适配视口；滚轮以鼠标位置为中心缩放。
- 点击“框选”后，按住左键拖动，松开后按 Enter 绑定。
- 底部滑动条拖动后松开切换页面；也可使用上一页/下一页。
- 右侧样本双击打开放大窗口，连续三击跳转至样本来源页（双击判定时间内等待第三击）。
- 来源文件移动或删除后需重新导入；跳转使用保存的原始路径。
- 版本资源已更新为 1.0.1。

覆盖仓库中的 app/selector.py、app/main.py、app/mapping_store.py、assets/version_info.txt，保留已有词典分卷及模型。也可上传整个项目，注意保留 .github 文件夹。

本次仅做 Python 语法检查，未进行 Windows 打包和实际 OCR 测试。原有依赖和构建流程未改变；若构建失败，请提供 Actions 日志。


# Windows 构建修订版

基于 split-update 源码。保留 bburmazhy 1.0.0、图标、版本资源、拼音校验与分卷解压。

## 使用
解压后将目录内文件（包括隐藏的 .github）上传到仓库根目录，覆盖旧文件。不要把整个 ZIP 当作源码上传。
词典 12 个分卷放入 data/dictionary/，使用 Git LFS 上传并确保 LFS 配额充足。没有词典时允许构建，软件中可手动导入 PDF；存在不完整分卷时构建报错。词典应为标准分卷 ZIP，7-Zip 必须能够解压。
在 GitHub Actions 选择 Build Windows bburmazhy → Run workflow，或推送 v1.0.0 等新标签。手动运行结果在 Actions 的 Artifacts；标签构建同时发布 Release。
下载所有 bburmazhy-Windows.zip.001 等分卷（若未分卷则为 .zip），放同一目录，用 7-Zip 从 .001 解压。运行 bburmazhy/bburmazhy.exe，保留整个目录。

## 修订与限制
模型使用作者的 PaddleFormers 推理接口，不依赖未直接调用的 PaddleOCR/PaddleX 包；减少额外依赖冲突。模型仍由 CI 下载，使用 CPU 版 PaddlePaddle。保留 PyInstaller onedir。分卷发布避免单个 Release 附件超过 2 GiB。
未在 Windows CI 实测；PaddleFormers 对 Windows/CPU 的完整推理兼容性尚未验证，模型作者参考环境为 Linux GPU。不能保证仅通过打包即可在所有 Windows 电脑上推理。若失败请下载 Actions 失败步骤的完整日志（尤其 pip 或 PyInstaller 的第一处错误）。


## 1.0.5 更新

- 正文页码输入后按 Enter 跳转（前置页数也可按 Enter）。
- 框选后可输入其他语言文字；非标准彝文条目始终列在 1165 字之后，支持搜索和颜色筛选。
- 数量颜色改为整行背景填充，黑色用白字，白色用黑字，其他类别使用亮色。
- 绑定后原位更新数量和颜色，不自动重排或滚动；点击刷新或更改排序时重新排序。颜色筛选下不匹配的条目隐藏，下面的条目自动上移。

## 1.0.6 更新

- 右侧图片右键菜单：修改文字、删除图片、导出 PNG。
- 中间已框选区域右键双击，在右侧预览；再次双击恢复列表。
- 中间已框选区域右键可导出 PNG，文件名为文字加递增数字，避免覆盖。

## 1.0.7 更新

- 版本升级为 1.0.7。
- 识别 PDF 不再要求先框完 1165 个彝文；模型仍须正确安装。
- 右侧图片右键单击后弹出修改对应文字、删除、导出 PNG 菜单。
- 右键双击右侧图片跳转到来源页，再次右键双击同一图片返回原页面；双击时取消单击菜单。

## 1.0.8 更新

- 版本升级为 1.0.8。左侧显示 1165 个规范彝文字按图片数量划分的各颜色字数，随刷新和绑定更新。
- 识别按页顺序执行，每页完成立即显示结果，不同时渲染全部 PDF；仍需等待模型加载及单页推理。
- 识别引擎改为本地 Qwen2.5-VL-3B-Instruct（模型权重约 8 GB，另需运行库和运行内存）。GitHub Actions 构建时下载模型并打包；源码 ZIP 不包含权重。CPU 使用 float32，需较大内存，速度可能较慢；有可用 CUDA 时使用半精度。
- 识别中文、拉丁字母和符号时使用多模态模型；将已标注的彝文图片作为视觉参考输入模型。每页最多传入 32 张参考图（按最近标注顺序），并非专门训练的彝文识别模型，不能保证准确识别所有彝文；其余标注仍保存在数据库中。模型识别结果需要人工核对。
- 原识别报错的具体原因需要错误日志确认；本版替换原 Paddle 推理路径，失败时仍显示异常堆栈。Windows/GitHub 实际运行需另行验证。


## 1.0.8 识别错误修复（版本不变）

- 修复 AutoVideoProcessor requires the Torchvision library 的依赖缺失问题。
- 固定 PyTorch 2.6.0、torchvision 0.21.0、Transformers 4.51.3；Windows 构建先安装匹配的 CPU 轮子。
- PyInstaller 显式收集 torchvision 及其元数据。
- 构建前检查视觉依赖；仍需重新运行 GitHub Actions 并使用新构建的完整软件包，旧 EXE 不会自动修复。
- 此构建默认使用 CPU 版 PyTorch；模型加载及逐页识别仍需足够内存。未在 Windows 上实测。

## 1.0.9

- 新增“识别与校对”窗口，逐页显示进度和可编辑文本，支持搜索及按页保存校对结果。
- 左侧显示原图及已有人工框；双击框按标注文字查找右侧内容，右侧右键双击按文字匹配人工框。重复文字或未标注区域不能保证精确对应；当前模型输出纯文本，不提供自动区域坐标。
- 右侧可编辑文本；右键菜单可按彝文拼音相似度选择候选（不是字形相似度）。
- 人工框沿用 SQLite 保存的来源、页码及矩形坐标（300 DPI 像素，左上、右下）；校对文本保存至本地 recognition.sqlite3。
- GitHub Actions 增加 Inno Setup 安装包。默认 D:\\bburmazhy，D 盘不存在则 C:\\bburmazhy；可选择目录，同一 AppId 升级覆盖程序。用户数据库位于 LocalAppData，不随程序升级覆盖。
- 安装包构建产物为 bburmazhy-setup；原便携版分卷仍保留。安装包需要 GitHub Actions 实际构建验证。


## 1.0.9 构建修复：大型模型分卷安装

Inno Setup 单个安装程序超过约 4.2 GB 会编译失败。现在启用磁盘分卷，生成 setup.exe 和配套 .bin 文件。下载 Actions 的 bburmazhy-setup 工件后全部解压到同一目录，保留所有 .bin，再运行 setup.exe。标签发布也包含安装分卷。版本仍为 1.0.9。

## 1.0.9：独立下载分卷

- 在 Actions 中运行 Build Windows bburmazhy（Run workflow）。构建成功后到仓库 Releases，打开本次 `build-1.0.9-运行编号-尝试次数` 发布页；标签构建则使用对应标签发布页。
- 安装包使用 Inno Setup 不压缩存储，按约 1.9 GB 分卷。分别下载 setup.exe 和全部 .bin 到同一目录，运行 setup.exe；不需要再解压。
- 便携版为 7z 存储模式（不压缩），每卷约 1500 MiB，文件名为 bburmazhy-Windows.7z.001、.002 等。下载全部分卷到同一目录，用 7-Zip 打开 .001 解压。
- 每个文件是独立的 Release 附件，可单独下载或重下失败的分卷。不要下载 GitHub 自动生成的 Source code ZIP 来获取安装包。
- GitHub Actions 工件通常会被平台打包为 ZIP，因此本工作流程直接发布原始分卷到 Releases。软件版本仍为 1.0.9。

## 查找构建下载文件（1.0.9）

Actions 的 Artifacts 显示横线不代表 Release 没有文件。本流程将原始分卷发布到 Releases，而不是 Actions 工件。打开仓库主页右侧 Releases，找到本次运行编号对应的 `build-1.0.9-...`，展开 Assets。也可在运行结果 Summary 中打开下载链接。不要选择 Source code。发布步骤会核对每个文件是否存在，缺失则构建失败。安装版下载 setup.exe 和所有 .bin 到同一目录后运行；便携版下载全部 .7z.001 等分卷后解压。
