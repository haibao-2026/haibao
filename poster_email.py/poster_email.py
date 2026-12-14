name: 每日海报生成并发邮件

on:
  schedule:
    - cron: '30 12 * * *'
  workflow_dispatch:

permissions:
  contents: write

jobs:
  daily-poster:
    runs-on: windows-latest
    env:
      PYTHONIOENCODING: utf-8
      PYTHONUTF8: "1"

    steps:
      - name: 取出仓库文件
        uses: actions/checkout@v4

      - name: 准备 Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: 安装依赖
        run: pip install numpy pillow requests

      - name: 生成字体映射启动器（不改原脚本）
        shell: pwsh
        run: |
          @'
          # -*- coding: utf-8 -*-
          import os
          import runpy
          from pathlib import Path

          from PIL import ImageFont

          BASE = Path(__file__).resolve().parent
          LOCAL_FONTS = BASE / "fonts"
          SYSTEM_FONTS = os.path.normcase(os.path.abspath(r"C:\Windows\Fonts"))
          _ORIGINAL_TRUETYPE = ImageFont.truetype


          def _truetype(font, *args, **kwargs):
              if isinstance(font, (str, os.PathLike)):
                  path = os.path.abspath(os.fspath(font))
                  if os.path.normcase(os.path.dirname(path)) == SYSTEM_FONTS:
                      local = LOCAL_FONTS / os.path.basename(path)
                      if local.exists():
                          font = str(local)
              return _ORIGINAL_TRUETYPE(font, *args, **kwargs)


          ImageFont.truetype = _truetype
          runpy.run_path(str(BASE / "generate_v4.py"), run_name="__main__")
          '@ | Set-Content -Path run_generate.py -Encoding UTF8

      - name: 校验仓库自带字体
        shell: pwsh
        run: |
          foreach ($f in @('ariblk.ttf', 'simkai.ttf', 'msyhbd.ttc')) {
            if (-not (Test-Path (Join-Path 'fonts' $f))) { throw "缺少字体: $f" }
          }
          Write-Output '字体文件齐全'

      - name: 运行原脚本生成次日4张海报（使用仓库字体）
        run: python run_generate.py

      - name: 把图片和期数状态存回仓库
        shell: pwsh
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git add state_v4.json output_v4
          git diff --cached --quiet
          if ($LASTEXITCODE -ne 0) {
            git commit -m "海报 $(Get-Date -Format yyyy-MM-dd)"
            git push
          } else {
            Write-Output "没有新内容需要保存"
          }

      - name: 发邮件（4 张海报作为附件）
        shell: pwsh
        env:
          MAIL_USER: ${{ secrets.MAIL_USER }}
          MAIL_PASS: ${{ secrets.MAIL_PASS }}
          MAIL_TO: ${{ secrets.MAIL_TO }}
        run: python poster_email.py
