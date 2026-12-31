# -*- coding: utf-8 -*-
"""
命令行入口：
    python -m moviepilot_lite run        # 启动服务（systemd 用）
    python -m moviepilot_lite once       # 立即整理一遍当前待整理目录
    python -m moviepilot_lite status     # 查看配置/监控目录/最近整理记录
    python -m moviepilot_lite test       # 检查配置与 TMDB/Jellyfin 连通性
    python -m moviepilot_lite history    # 查看整理历史
"""
import argparse
import os
import sys

from . import __title__, __version__
from .config import BASE_DIR, DEFAULT_CONFIG_PATH, Config, ConfigError


def _load(config_path):
    cfg = Config(config_path)
    from .logger import setup_logging
    log_cfg = cfg.settings.get("logging") or {}
    setup_logging(level=log_cfg.get("level", "INFO"), log_dir=cfg.log_dir,
                  console=bool(log_cfg.get("console", True)),
                  max_bytes=log_cfg.get("max_bytes", 10 * 1024 * 1024),
                  backup_count=log_cfg.get("backup_count", 7))
    return cfg


def cmd_run(args):
    cfg = _load(args.config)
    problems = cfg.validate()
    if problems:
        for p in problems:
            print("[配置错误] " + p, file=sys.stderr)
        return 2
    from .monitor import Engine
    engine = Engine(cfg)
    if (cfg.settings.get("web") or {}).get("enabled", True):
        from .web import start_web
        start_web(cfg, engine.history)

    # 容器里本进程是 PID 1：不注册 handler 的话 SIGTERM 会被内核忽略，导致 Web「重启服务」无效
    import signal

    def _stop(signum, _frame):
        from .logger import get_logger
        get_logger("monitor").info("收到退出信号(%s)，正在停止..." % signum)
        os._exit(0)

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    try:
        engine.loop()
    except KeyboardInterrupt:
        from .logger import get_logger
        get_logger("monitor").info("收到退出信号，正在停止...")
    return 0


def cmd_once(args):
    cfg = _load(args.config)
    problems = cfg.validate()
    if problems:
        for p in problems:
            print("[配置错误] " + p, file=sys.stderr)
        return 2
    from .monitor import Engine
    engine = Engine(cfg)
    engine.log_startup()
    moved = engine.run_once()
    print("完成：%s" % ("有文件入库" if moved else "没有需要整理的文件"))
    return 0


def cmd_status(args):
    from .history import History
    try:
        cfg = Config(args.config)
    except ConfigError as e:
        print("配置加载失败：%s" % e, file=sys.stderr)
        return 2
    print("%s %s" % (__title__, __version__))
    print("配置文件：%s" % cfg.config_path)
    print("分类策略：%s" % cfg.category_path)
    print("日志目录：%s" % cfg.log_dir)
    print("代理：%s" % (cfg.proxy or "（直连）"))
    jf = cfg.jellyfin
    print("Jellyfin 刷新：%s %s" % ("启用" if jf.get("enabled") else "关闭", jf.get("host") or ""))
    web = cfg.settings.get("web") or {}
    if web.get("enabled", True):
        print("Web 状态页：http://%s:%s/" % (web.get("host") or "0.0.0.0", web.get("port") or 3000))
    print("\n目录配置（按顺序匹配）：")
    for d in cfg.directories:
        print("  - %-22s 类型:%-4s 类别:%-8s %s -> %s  [%s]"
              % (d.get("name") or "-", d.get("media_type") or "全部",
                 d.get("media_category") or "全部", d.get("download_path"),
                 d.get("library_path"), d.get("monitor_type") or "未监控"))
    hist = History(cfg.log_dir).tail(10)
    print("\n最近整理记录（%d 条）：" % len(hist))
    for h in hist:
        print("  [%s] %s -> %s" % (h.get("time"), os.path.basename(h.get("src") or ""),
                                    h.get("dest") or ""))
    problems = cfg.validate()
    if problems:
        print("\n配置问题：")
        for p in problems:
            print("  ! " + p)
    return 0


def cmd_test(args):
    from .tmdb import TmdbClient, TmdbError
    from .jellyfin import JellyfinClient
    try:
        cfg = _load(args.config)
    except ConfigError as e:
        print("配置加载失败：%s" % e, file=sys.stderr)
        return 2
    problems = cfg.validate()
    if problems:
        for p in problems:
            print("[配置错误] " + p)
    ok = not problems
    if cfg.tmdb_api_key and "PUT_" not in cfg.tmdb_api_key:
        t = TmdbClient(cfg.tmdb_api_key, cfg.get("tmdb_lang") or "zh-CN",
                       cfg.get("tmdb_api_domain") or "api.themoviedb.org",
                       cfg.get("tmdb_image_domain") or "image.tmdb.org", cfg.proxy)
        try:
            t.ping()
            print("TMDB 连通性：OK（代理：%s）" % (cfg.proxy or "直连"))
        except TmdbError as e:
            print("TMDB 连通性：失败 - %s" % e)
            ok = False
    jf = cfg.jellyfin
    if jf.get("enabled") and jf.get("host"):
        try:
            info = JellyfinClient(jf.get("host"), jf.get("apikey")).ping()
            print("Jellyfin 连通性：OK（%s %s）" % (info.get("ProductName"), info.get("Version")))
        except Exception as e:  # noqa
            print("Jellyfin 连通性：失败 - %s" % e)
            ok = False
    print("结果：%s" % ("全部通过" if ok else "存在问题"))
    return 0 if ok else 1


def cmd_history(args):
    from .history import History
    cfg = Config(args.config)
    rows = History(cfg.log_dir).tail(args.n)
    if not rows:
        print("暂无整理记录")
        return 0
    for h in rows:
        print("[%s] %s %s (%s) [%s]"
              % (h.get("time"), h.get("media_type"), h.get("title"), h.get("year"),
                 h.get("category") or "-"))
        print("    %s -> %s" % (h.get("src"), h.get("dest")))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="moviepilot_lite",
                                     description="%s %s - 精简版媒体库自动整理" % (__title__, __version__))
    parser.add_argument("--config", default=DEFAULT_CONFIG_PATH, help="配置文件路径（默认 config/config.yaml）")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("run", help="启动目录监控服务")
    sub.add_parser("once", help="立即整理一遍当前待整理目录")
    sub.add_parser("status", help="查看配置与最近整理记录")
    sub.add_parser("test", help="检查配置与 TMDB/Jellyfin 连通性")
    hp = sub.add_parser("history", help="查看整理历史")
    hp.add_argument("-n", type=int, default=20)
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    if args.command == "version":
        print("%s %s" % (__title__, __version__))
        return 0
    handler = {
        "run": cmd_run,
        "once": cmd_once,
        "status": cmd_status,
        "test": cmd_test,
        "history": cmd_history,
    }[args.command]
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
