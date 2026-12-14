# bburmazhy 1.0.0 — 《彝汉大词典》彝文识别软件

左缩略图 · 中大图 · 右 1165 彝文字表，框选标注、多种方式检索、按字查看全部图片。

## 一、运行
**方式 A（用户，免安装）**：Windows 上双击 `dist\bburmazhy.exe` 即可，Python、PySide6、PyMuPDF 都已打包在内。
**方式 B（开发）**：
```bat
python -m pip install -r requirements.txt
python run.py
```

## 二、打包 exe（依赖内置）
```bat
build.bat
```
即 `pyinstaller bburmazhy.spec --noconfirm`。产物 `dist\bburmazhy.exe`（onefile，无控制台）。

### Windows「详细信息」字段（写在 `version_info.rc`，双击 exe 前即可看到）
| 字段 | 值 |
|---|---|
| 文件说明 | 《彝汉大词典》彝文识别软件 |
| 文件版本 / 产品版本 | 1.0.0 |
| 产品名称 | bburmazhy |
| 版权 | 泸沽实验三班 |
| 语言 | 简体中文（0804） |

若要在**已生成的 exe** 上补写：`pyi-set_version version_info.rc dist\bburmazhy.exe`。
验证：右键 exe → 属性 → 详细信息。

## 三、1165 字从哪来
`scripts/gen_yi_table.py` 导出 Unicode 彝文音节 **U+A000–U+A48C，恰好 1165 字**，与规范彝文方案（819 基本字 + 345 次高调字 + 1 替音符号）一致。其中带 X（次高调）的正好 345 个。
数据文件：`app/data/yi_table.json`（字、码位、拼音、声母、韵母、声调）、`app/data/ascii_map.json`。
可选用 `Unihan_IRGSources.txt` 补充部首/笔画（`YiTable.load_unihan`）。

## 四、操作
| 区域 | 操作 |
|---|---|
| 左缩略图 | 单击=显示大图；**右键**=该页文字清单与数量 |
| 中间大图 | 滚轮=以光标为中心缩放；**双击左键**=恢复适应页面；**按住滚轮拖动**（或空格+左键）=平移；左键拖拽=框选；右键=快速新建/编辑/删除标注 |
| 标注框 | 拖动改位置、Delete 删除、F2 重新标注 |
| 标注对话框 | 可直接输入彝文；`U+A188`/`0xA188`/`A188`/`41352`；拼音 `nuo`/`nyip`；声母+韵母+声调下拉筛选；Alt+Enter 确认 |
| 右字表 | 单击字=显示该字全部图片；滚轮=缩放；**左键+滚轮**=改列数（Shift+左键+滚轮=改行数，最少 1×1）；左键+滚轮时右下角显示行列 |
| 右图片 | 单击=跳到该页并选中框；**右键**=所在页序号、该字总数、本页次数、可单独导出 |
| 右文字右键 | 该字在各页的数量分布；另可导出该字全部小图 |

快捷键：Ctrl+O 导入、Ctrl+S 保存工程（.bbmz，同时输出同名 `_标注.csv`）、Ctrl+Shift+O 打开、Ctrl+0 适应页面、Ctrl+1/2/3 切换焦点、F1 帮助。

## 五、目录
```
app/
  main.py            入口、字体注册、高 DPI
  paths.py           资源/可写路径
  core/document.py   PDF(PyMuPDF)与图片载入、缩略图、渲染缓存
  core/yitable.py    1165 字表与检索
  core/annotations.py 标注框（归一化坐标）与存取
  ui/main_window.py  三栏主窗口
  ui/image_view.py   大图：缩放/平移/框选/标注框
  ui/annotate_dialog.py 标注输入（拼音/Unicode/声韵调）
  ui/thumb_panel.py  左缩略图
  ui/char_grid.py    右字表/字图网格
  data/yi_table.json
version_info.rc  bburmazhy.spec  build.bat  run.py
```

## 六、说明与后续
- 标注坐标按页宽高归一化保存，换分辨率、缩放比例都不会错位。
- **软件只提供人工框选+检索标注**，不做自动 OCR；如需自动识别，可后续在 `core/` 加 PaddleOCR 彝文模型，保持接口不变。
- 右栏“该字图片”只统计已人工标注的框。
