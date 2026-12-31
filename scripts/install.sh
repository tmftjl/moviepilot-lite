#!/usr/bin/env bash
# MoviePilot-Lite 安装/升级脚本（在服务器上以 root 执行）
#   首次安装：安装到 /opt/moviepilot-lite，注册 systemd 服务并启动
#   升级代码：不会覆盖已存在的 config/config.yaml、config/category.yaml 和 logs/
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST=/opt/moviepilot-lite

if [ "$(id -u)" -ne 0 ]; then
  echo "请用 root 运行：sudo bash scripts/install.sh" >&2
  exit 1
fi

mkdir -p "$DEST/logs"
cp -r "$SRC_DIR/moviepilot_lite" "$DEST/"
cp "$SRC_DIR/README.md" "$DEST/"

if [ ! -f "$DEST/config/config.yaml" ]; then
  mkdir -p "$DEST/config"
  cp "$SRC_DIR/config/config.yaml" "$DEST/config/config.yaml"
  cp "$SRC_DIR/config/category.yaml" "$DEST/config/category.yaml"
  echo "已复制默认配置到 $DEST/config/ ，请先填写："
  echo "  - settings.tmdb_api_key"
  echo "  - settings.jellyfin.apikey"
else
  echo "保留已有配置：$DEST/config/config.yaml"
  if [ ! -f "$DEST/config/category.yaml" ]; then
    cp "$SRC_DIR/config/category.yaml" "$DEST/config/category.yaml"
  fi
fi

cp "$SRC_DIR/systemd/moviepilot-lite.service" /etc/systemd/system/moviepilot-lite.service
systemctl daemon-reload
systemctl enable moviepilot-lite
echo
echo "安装完成。下一步："
echo "  1) 编辑 $DEST/config/config.yaml 填好 tmdb_api_key / jellyfin.apikey"
echo "  2) /usr/bin/python3 -m moviepilot_lite --config $DEST/config/config.yaml test   # 检查配置与连通性"
echo "  3) systemctl restart moviepilot-lite && systemctl status moviepilot-lite"
echo "  4) 查看日志：journalctl -u moviepilot-lite -f   或   tail -f $DEST/logs/moviepilot_lite.log"
