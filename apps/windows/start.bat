@echo off
chcp 65001 >nul
cd /d %~dp0
title 愛翻譯（AI 翻譯）（本地版）
echo 正在啟動愛翻譯（AI 翻譯）...
echo 瀏覽器將開啟 http://127.0.0.1:8772
echo 手機連區網請改用：start.bat --lan
where py >nul 2>nul
if %errorlevel%==0 (
  start "" http://127.0.0.1:8772
  py -3 app.py %*
) else (
  where python >nul 2>nul
  if %errorlevel%==0 (
    start "" http://127.0.0.1:8772
    python app.py %*
  ) else (
    echo 找不到 Python，請先到 https://www.python.org/downloads/ 安裝 Python 3.10 以上版本，
    echo 安裝時請勾選 "Add python.exe to PATH"，完成後再雙擊本檔案。
    pause
  )
)
