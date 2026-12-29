import json
import sys
from pathlib import Path


WEB_ROOT = Path(__file__).resolve().parents[1] / "web"


def configure_console():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")


def invalid_json_constant(value):
    raise ValueError(f"非法 JSON 值 {value}")


def load_data():
    with (WEB_ROOT / "data" / "data.json").open(encoding="utf-8") as source:
        return json.load(source, parse_constant=invalid_json_constant)


def audio_entries(value, location="$"):
    if isinstance(value, dict):
        if "audio" in value:
            yield location, value
        for key, child in value.items():
            yield from audio_entries(child, f"{location}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from audio_entries(child, f"{location}[{index}]")


def nonempty_text(value):
    return isinstance(value, str) and bool(value.strip())


def audio_path(value):
    if (
        not isinstance(value, str)
        or not value.startswith("audio/")
        or not value.endswith(".mp3")
        or any(char in value for char in ("\\", ":", "\x00"))
    ):
        raise ValueError("音频路径须以 audio/ 开头、以 .mp3 结尾，并使用正斜杠")

    # 保留 audio 边界，避免根目录被符号链接或目录联接重定向。
    audio_root = WEB_ROOT.resolve() / "audio"
    try:
        target = (WEB_ROOT / value).resolve()
    except (OSError, RuntimeError, ValueError) as error:
        raise ValueError(f"无法解析音频路径（{error}）") from error
    if target == audio_root or not target.is_relative_to(audio_root):
        raise ValueError("音频路径解析后超出 web/audio/")
    return target


def check_shape(data, errors, notices):
    if not isinstance(data, dict):
        errors.append("题库顶层须为对象")
        return

    for key, expected in (
        ("settings", dict), ("bgm", list), ("voice", dict),
        ("math", dict), ("pinyin", list), ("hanzi", list),
    ):
        if not isinstance(data.get(key), expected):
            kind = "对象" if expected is dict else "数组"
            errors.append(f"{key} 缺失或类型错误，应为{kind}")

    math = data.get("math")
    if isinstance(math, dict):
        numbers = math.get("numbers")
        nums = []
        if isinstance(numbers, list):
            nums = [entry.get("num") if isinstance(entry, dict) else None for entry in numbers]
        if (
            len(nums) != 9
            or any(type(num) is not int for num in nums)
            or set(nums) != set(range(1, 10))
        ):
            errors.append("math.numbers 须恰好包含整数 1–9，各一次")

    for section, field in (("pinyin", "id"), ("hanzi", "char")):
        entries = data.get(section)
        if not isinstance(entries, list):
            continue
        seen = set()
        for index, entry in enumerate(entries):
            location = f"{section}[{index}]"
            if not isinstance(entry, dict):
                errors.append(f"{location} 须为对象")
                continue
            key = entry.get(field)
            if not nonempty_text(key):
                errors.append(f"{location}.{field} 须为非空字符串")
            elif key in seen:
                errors.append(f"{location}.{field} 重复（{key}）")
            else:
                seen.add(key)

            if section == "pinyin":
                for array in ("tones", "toneAudio"):
                    values = entry.get(array)
                    if not isinstance(values, list) or len(values) != 4:
                        errors.append(f"{location}.{array} 须为恰好包含 4 项的数组")
                if entry.get("placeholder") is True:
                    notices.append(f"{location}（{key}）仍使用拼音占位音")


def check_audio(value, location, references, errors, *, check_header):
    label = f"{location}（{value!r}）"
    try:
        target = audio_path(value)
    except ValueError as error:
        errors.append(f"{label} {error}")
        return
    if target in references:
        errors.append(f"{label} 重复引用，与 {references[target]} 指向同一文件")
    else:
        references[target] = location

    try:
        with target.open("rb") as audio:
            header = audio.read(3)
    except FileNotFoundError:
        errors.append(f"{label} 文件缺失")
    except OSError as error:
        errors.append(f"{label} 无法读取（{error}）")
    else:
        if not header:
            errors.append(f"{label} 文件为 0 字节")
        elif check_header and not (
            header.startswith(b"ID3")
            or (len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xE0) == 0xE0)
        ):
            errors.append(f"{label} 文件头不是 MP3")


def check_data(data, errors, notices):
    check_shape(data, errors, notices)
    references = {}
    for location, entry in audio_entries(data):
        if not nonempty_text(entry.get("tts")):
            errors.append(f"{location}.tts 须为非空字符串")
        check_audio(entry["audio"], f"{location}.audio", references, errors, check_header=True)

    bgm = data.get("bgm") if isinstance(data, dict) else None
    if isinstance(bgm, list):
        for index, value in enumerate(bgm):
            check_audio(value, f"bgm[{index}]", references, errors, check_header=False)
    return references


def main():
    configure_console()
    errors, notices = [], []
    references = {}
    try:
        data = load_data()
    except FileNotFoundError:
        errors.append("web/data/data.json 不存在")
    except ValueError as error:
        errors.append(f"web/data/data.json 不是合法 JSON（{error}）")
    except OSError as error:
        errors.append(f"无法读取 web/data/data.json（{error}）")
    else:
        references = check_data(data, errors, notices)

    for path in sorted((WEB_ROOT / "audio").rglob("*")):
        if path.suffix.lower() == ".mp3" and path.is_file() and path.resolve() not in references:
            notices.append(f"未引用的 MP3：{path.relative_to(WEB_ROOT).as_posix()}")

    for message in errors:
        print(f"错误：{message}")
    for message in notices:
        print(f"提醒：{message}")
    print(f"校验结果：{len(errors)} 个错误，{len(notices)} 条提醒。")
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
