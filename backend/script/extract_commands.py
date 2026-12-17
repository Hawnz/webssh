#!/usr/bin/env python3
"""
从 asciinema cast 文件中提取用户执行的命令，并输出为 Markdown 文档。

用法:
    python extract_commands.py <input.cast> [output.md]

原理:
    1. 逐行解析 cast 文件（v2 格式），重建终端输出流
    2. 跟踪"行状态"，仅在新行起始位置检测 shell 提示符
    3. 提示符后收集的字符视为用户输入（含退格/删除等编辑操作）
    4. 遇到回车符时记录一条命令
"""

import json
import re
import sys
import os
from typing import List, Tuple


# shell 提示符正则（匹配行首的提示符前缀）
# 支持:
#   [user@host ~]#
#   [user@host dir]$
#   user@host:~$
#   root@host:/path#
PROMPT_PATTERNS = [
    # [user@host dir]# 或 $ (CentOS/RHEL 风格)
    re.compile(r'^\s*\[[^\]]+@[^\]]+\s+[^\]]*\][\$\#]\s*'),
    # user@host:dir$ 或 # (Debian/Ubuntu 风格)
    re.compile(r'^\s*[^\s@]+@[^\s@]+:.+[\$\#]\s*'),
]


def strip_ansi(text: str) -> str:
    """去除 ANSI 转义序列"""
    # CSI 序列: ESC [ ... 字母
    ansi_escape = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')
    text = ansi_escape.sub('', text)
    # OSC 序列: ESC ] ... BEL 或 ST
    osc_escape = re.compile(r'\x1b\].*?(\x07|\x1b\\)')
    text = osc_escape.sub('', text)
    # 其他控制字符（保留 \r \n \t \b）
    result = []
    for ch in text:
        code = ord(ch)
        if code in (8, 9, 10, 13):  # \b \t \n \r
            result.append(ch)
        elif code < 32 or code == 127:
            continue
        else:
            result.append(ch)
    return ''.join(result)


def apply_backspaces(text: str) -> str:
    """处理退格符，返回最终可见文本"""
    result = []
    for ch in text:
        if ch == '\b':
            if result:
                result.pop()
        else:
            result.append(ch)
    return ''.join(result)


def is_prompt(line: str) -> bool:
    """判断行中是否包含 shell 提示符"""
    return find_prompt(line) is not None


def find_prompt(line: str):
    """在行中查找提示符，返回 (match, start_pos)。
    优先匹配行首；如果行首不匹配，则尝试在整行中搜索（处理全屏程序刷新后的场景）。
    """
    for pattern in PROMPT_PATTERNS:
        m = pattern.match(line)
        if m:
            return m
    # 行首没匹配到，尝试在整行中找（vim 等全屏程序退出后可能出现）
    for pattern in PROMPT_PATTERNS:
        m = pattern.search(line)
        if m:
            return m
    return None


def parse_cast(cast_path: str) -> Tuple[List[Tuple[float, str]], dict]:
    """
    解析 cast 文件，返回 (events, header)
    events: [(timestamp, output_text), ...]
    """
    events = []
    with open(cast_path, 'r', encoding='utf-8') as f:
        header_line = f.readline()
        try:
            header = json.loads(header_line)
        except json.JSONDecodeError:
            print(f"警告: 无法解析 header: {header_line[:80]}", file=sys.stderr)
            header = {}

        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if len(event) >= 3 and event[1] == 'o':
                events.append((float(event[0]), event[2]))

    return events, header


def extract_commands(events: List[Tuple[float, str]]) -> List[dict]:
    """
    从输出事件流中提取用户执行的命令。

    核心逻辑:
    - 维护当前行的可见内容 (current_line)
    - 只要还没进入命令输入状态，就持续尝试用正则匹配行首提示符
    - 一旦匹配提示符，进入命令输入状态，并按提示符长度截取后续输入
    - 命令输入状态下，收集字符直到遇到 \r（回车提交）
    """
    commands = []
    current_line = ''          # 当前行的可见内容（已去 ANSI，含退格处理）
    in_command = False         # 是否处于命令输入状态
    current_cmd = ''           # 当前正在输入的命令（原始字符，含退格）
    prompt_len = 0             # 提示符的字符长度
    cmd_start_time = None

    # 清屏/光标归位 ANSI 序列正则
    clear_screen_re = re.compile(r'\x1b\[[0-?]*[HJ]')

    for timestamp, output in events:
        # 检测清屏序列：如果有，重置当前行（模拟屏幕被清空）
        if clear_screen_re.search(output):
            current_line = ''
            # 清屏通常意味着全屏程序启动/退出，重置命令输入状态
            in_command = False
            current_cmd = ''
            prompt_len = 0

        clean = strip_ansi(output)

        for ch in clean:
            if ch == '\r':
                # 回车：如果在输入命令且有内容，记录命令
                if in_command:
                    final_cmd = apply_backspaces(current_cmd).strip()
                    if final_cmd:
                        commands.append({
                            'time': timestamp,
                            'command': final_cmd,
                        })
                in_command = False
                current_cmd = ''
                prompt_len = 0
                current_line = ''

            elif ch == '\n':
                # 换行：新行开始
                current_line = ''
                # 多行命令：换行也算入命令
                if in_command:
                    current_cmd += '\n'
                else:
                    # 非命令状态下换行，重置提示符检测状态
                    pass

            elif ch == '\b':
                # 退格
                if in_command and len(current_line) > prompt_len:
                    current_cmd += ch
                if current_line:
                    current_line = current_line[:-1]
                # 如果退格后退回到提示符内，退出命令状态
                if in_command and len(current_line) < prompt_len:
                    in_command = False
                    current_cmd = ''
                    prompt_len = 0

            elif ch == '\t':
                tab_spaces = '    '
                if in_command:
                    current_cmd += tab_spaces
                current_line += tab_spaces

            else:
                # 普通字符
                if in_command:
                    current_cmd += ch
                current_line += ch

                # 还没进入命令状态时，持续尝试匹配提示符
                if not in_command:
                    match = find_prompt(current_line)
                    if match:
                        in_command = True
                        prompt_len = match.end()
                        # 提示符后已有的字符也算命令的一部分
                        current_cmd = current_line[prompt_len:]
                        cmd_start_time = timestamp

    return commands


def format_time(seconds: float) -> str:
    """秒数格式化为 mm:ss 或 hh:mm:ss"""
    seconds = int(seconds)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def generate_markdown(commands: List[dict], cast_path: str, header: dict) -> str:
    """生成 Markdown 文档"""
    lines = []
    filename = os.path.basename(cast_path)

    lines.append(f"# 终端会话命令提取")
    lines.append('')
    lines.append(f"> 来源文件: `{filename}`")
    lines.append(f">")
    lines.append(f"> 终端尺寸: {header.get('width', '?')} x {header.get('height', '?')}")
    lines.append(f">")
    lines.append(f"> 提取命令数: **{len(commands)}** 条")
    lines.append('')
    lines.append('---')
    lines.append('')

    if not commands:
        lines.append("未检测到任何命令。")
        return '\n'.join(lines)

    # 命令列表表格
    lines.append("## 命令列表")
    lines.append('')
    lines.append("| # | 时间 | 命令 |")
    lines.append("|---|------|------|")

    for i, cmd in enumerate(commands, 1):
        time_str = format_time(cmd['time'])
        cmd_display = cmd['command'].replace('|', '\\|').replace('`', '\\`')
        # 多行命令只显示第一行
        first_line = cmd_display.split('\n')[0]
        if '\n' in cmd_display:
            first_line += ' ...'
        lines.append(f"| {i} | {time_str} | `{first_line}` |")

    lines.append('')
    lines.append('---')
    lines.append('')

    # 完整命令脚本
    lines.append("## 完整命令脚本")
    lines.append('')
    lines.append("```bash")
    for cmd in commands:
        lines.append(cmd['command'])
    lines.append("```")
    lines.append('')

    return '\n'.join(lines)


def main():
    if len(sys.argv) < 2:
        print("用法: python extract_commands.py <input.cast> [output.md]")
        sys.exit(1)

    cast_path = sys.argv[1]
    if not os.path.exists(cast_path):
        print(f"错误: 文件不存在: {cast_path}")
        sys.exit(1)

    if len(sys.argv) >= 3:
        output_path = sys.argv[2]
    else:
        base = os.path.splitext(cast_path)[0]
        output_path = f"{base}_commands.md"

    print(f"解析文件: {cast_path}")
    events, header = parse_cast(cast_path)
    print(f"  共 {len(events)} 个输出事件")

    commands = extract_commands(events)
    print(f"  提取到 {len(commands)} 条命令")

    md_content = generate_markdown(commands, cast_path, header)

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(md_content)

    print(f"输出文件: {output_path}")

    if commands:
        print("\n命令预览:")
        for i, cmd in enumerate(commands[:10], 1):
            first_line = cmd['command'].split('\n')[0]
            print(f"  {i}. [{format_time(cmd['time'])}] {first_line}")
        if len(commands) > 10:
            print(f"  ... 还有 {len(commands) - 10} 条")


if __name__ == '__main__':
    main()
