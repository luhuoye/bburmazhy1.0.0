@echo off
chcp 65001 >nul
REM 一次打包：生成带 Windows 详细信息的 bburmazhy.exe
python -m pip install -r requirements.txt
python scripts\gen_yi_table.py
python scripts\gen_ascii.py
pyinstaller bburmazhy.spec --noconfirm --clean
echo 输出：dist\bburmazhy.exe
pause
