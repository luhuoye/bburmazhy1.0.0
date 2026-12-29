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
