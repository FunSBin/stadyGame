import argparse
import asyncio
import stat
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

# 试运行也不创建本地模块的字节码缓存。
sys.dont_write_bytecode = True
import check_assets


MAX_CONCURRENT = 4
MAX_RETRIES = 3
ATTEMPT_TIMEOUT = 30
RETRY_DELAY = 1


def parse_args():
    parser = argparse.ArgumentParser(description="根据题库生成本地语音。", add_help=False)
    parser.add_argument("-h", "--help", action="help", help="显示帮助。")
    parser.add_argument("--force", action="store_true", help="重新生成已有语音，保留已有拼音。")
    parser.add_argument("--include-pinyin", action="store_true", help="与 --force 同用，允许覆盖已有拼音。")
    parser.add_argument("--only", metavar="前缀", help="只处理以给定前缀开头的音频路径。")
    parser.add_argument("--dry-run", action="store_true", help="列出待生成条目。")
    args = parser.parse_args()
    if args.include_pinyin and not args.force:
        parser.error("--include-pinyin 必须与 --force 一起使用")
    return parser, args


def skip_existing(target, relative, args):
    try:
        info = target.stat()
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("目标不是普通文件")
    if not args.force:
        return info.st_size > 0
    audio_root = check_assets.WEB_ROOT.resolve() / "audio"
    category = target.relative_to(audio_root).parts[0].casefold()
    is_pinyin = relative.casefold().startswith("audio/pinyin/") or category == "pinyin"
    return is_pinyin and not args.include_pinyin


def plan_jobs(entries, args):
    jobs, failures = [], []
    skipped = 0
    seen = set()
    for entry in entries:
        relative = entry["audio"]
        try:
            target = check_assets.audio_path(relative)
            if target in seen:
                raise ValueError("重复引用音频路径")
            seen.add(target)
            if not check_assets.nonempty_text(entry.get("tts")):
                raise ValueError("tts 须为非空字符串")
            if skip_existing(target, relative, args):
                skipped += 1
            else:
                jobs.append((relative, target, entry["tts"]))
        except (ValueError, OSError) as error:
            failures.append((relative, str(error)))
    return jobs, skipped, failures


async def write_audio(communicate, target, tts, voice, rate):
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(dir=target.parent, suffix=".tmp", delete=False) as output:
            temporary = Path(output.name)
        await communicate(tts, voice=voice, rate=rate).save(str(temporary))
        if temporary.stat().st_size == 0:
            raise ValueError("语音服务返回了空文件")
        temporary.replace(target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


async def generate(jobs, communicate, voice, rate, failures):
    semaphore = asyncio.Semaphore(MAX_CONCURRENT)

    async def run_one(relative, target, tts):
        async with semaphore:
            for attempt in range(MAX_RETRIES + 1):
                try:
                    await asyncio.wait_for(
                        write_audio(communicate, target, tts, voice, rate),
                        timeout=ATTEMPT_TIMEOUT,
                    )
                    return True
                except Exception as error:
                    if attempt == MAX_RETRIES:
                        reason = (
                            f"单次尝试超过 {ATTEMPT_TIMEOUT} 秒"
                            if isinstance(error, (TimeoutError, asyncio.TimeoutError))
                            else str(error)
                        )
                        failures.append((relative, reason or type(error).__name__))
                        return False
                    await asyncio.sleep(RETRY_DELAY)

    results = await asyncio.gather(*(run_one(*job) for job in jobs))
    return sum(results)


def main():
    check_assets.configure_console()
    parser, args = parse_args()
    try:
        data = check_assets.load_data()
    except (OSError, ValueError) as error:
        print(f"无法读取 web/data/data.json（{error}）", file=sys.stderr)
        return 1

    entries = [
        entry for _, entry in check_assets.audio_entries(data)
        if isinstance(entry["audio"], str)
        and (args.only is None or entry["audio"].startswith(args.only))
    ]
    if args.only is not None and not entries:
        parser.error(f"--only 没有匹配到任何音频（{args.only!r}）")

    try:
        settings = data["settings"]["tts"]
        voice, rate = settings["voice"], settings["rate"]
        if not check_assets.nonempty_text(voice) or not check_assets.nonempty_text(rate):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        print("settings.tts.voice 和 settings.tts.rate 须为非空字符串。", file=sys.stderr)
        return 1

    jobs, skipped, failures = plan_jobs(entries, args)
    generated = 0
    if args.dry_run:
        for relative, _, _ in jobs:
            print(relative)
        print(f"试运行，计划生成 {len(jobs)} 条。")
    elif jobs:
        try:
            from edge_tts import Communicate
        except ImportError:
            reason = "无法加载 edge-tts，请安装 requirements.txt 中的依赖"
            failures.extend((relative, reason) for relative, _, _ in jobs)
        else:
            generated = asyncio.run(generate(jobs, Communicate, voice, rate, failures))

    for relative, reason in failures:
        print(f"失败：{relative}（{reason}）")
    print(f"生成 {generated} 条，跳过 {skipped} 条，失败 {len(failures)} 条。")
    return int(bool(failures))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("语音生成已中断。", file=sys.stderr)
        sys.exit(130)
