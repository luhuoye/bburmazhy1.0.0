# -*- coding: utf-8 -*-
"""运行期路径工具（无 Qt 依赖，可被任意模块安全导入）"""
import os
import sys

def res_path(rel: str) -> str:
    """只读资源路径：打包后位于 PyInstaller 解压目录，开发时位于工程根目录"""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, rel)

def app_dir() -> str:
    """可写目录：exe 同级（便于随身携带工程），开发时为工程根"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
