#!/bin/bash
# 改完 index.html 后执行：bash publish.sh "提交说明"
# 作用：提交当前目录改动并推送到 GitHub，Pages 约 1 分钟后自动更新
set -u
cd "$(dirname "$0")" || exit 1

MSG="${1:-更新官网内容}"
TOK_FILE="$HOME/.config/soulforge-gh-token"

if [ ! -f "$TOK_FILE" ]; then
  echo "缺少推送凭证 $TOK_FILE，请让助手重新生成一份。"
  exit 1
fi
TOK=$(cat "$TOK_FILE")

git add -A
if ! git commit -q -m "$MSG"; then
  echo "没有新的改动，跳过提交。"
fi

if git push -q "https://x-access-token:${TOK}@github.com/YZZXHawa/YZZXHawa.github.io.git" main; then
  echo "已推送，约 1 分钟后生效：https://yzzxhawa.github.io/"
else
  echo "推送失败，凭证可能已过期，请让助手重新授权。"
  exit 1
fi
