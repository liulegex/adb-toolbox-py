#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ADB Toolbox - ADB 命令集成工具

合并了两个工具的功能：
1. ADB 常用命令交互菜单（设备管理、应用管理、文件传输、截屏录屏、
   Shell、日志、网络连接等）
2. 手机文件按日期智能分类拉取（按文件名中的日期筛选，
   自动归类到本地 YYYYMMDD 文件夹）

使用前请确保已安装 Android Platform Tools，并将 adb 加入环境变量。
"""

import os
import re
import shlex
import subprocess
import sys
import time

DATE_PATTERN = re.compile(r"20\d{2}[-_.]?\d{2}[-_.]?\d{2}")
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


class ADBTool:
    def __init__(self):
        self.current_device = None

    # ---------------- 基础命令执行 ----------------

    def _adb_args(self, *args, use_device=True):
        """拼装 adb 命令参数列表，自动带上已选设备。"""
        cmd = ["adb"]
        if use_device and self.current_device:
            cmd += ["-s", self.current_device]
        cmd += list(args)
        return cmd

    def _run(self, cmd, capture_output=False):
        """执行命令。capture_output=True 时返回 stdout 文本，失败返回 None。"""
        try:
            if capture_output:
                result = subprocess.run(
                    cmd, capture_output=True, text=True,
                    encoding="utf-8", errors="ignore",
                )
                if result.returncode != 0:
                    if result.stderr.strip():
                        print(f"[ADB 命令提示]: {result.stderr.strip()}")
                    return None
                return result.stdout.strip()
            result = subprocess.run(cmd)
            return result.returncode == 0
        except FileNotFoundError:
            print("未找到 adb，请确保已安装 Android Platform Tools 并加入环境变量")
            return None if capture_output else False
        except Exception as e:
            print(f"执行错误: {e}")
            return None if capture_output else False

    def check_adb(self):
        """检查 adb 是否可用。"""
        output = self._run(["adb", "version"], capture_output=True)
        if output:
            print("ADB 已就绪")
            return True
        print("ADB 未找到，请确保已安装并添加到环境变量")
        return False

    def get_connected_devices(self):
        """获取所有已连接且状态为 device 的设备 ID 列表。"""
        output = self._run(["adb", "devices"], capture_output=True)
        if not output:
            return []
        devices = []
        for line in output.splitlines()[1:]:  # 跳过 "List of devices attached"
            parts = line.strip().split()
            if len(parts) >= 2 and parts[1] == "device":
                devices.append(parts[0])
        return devices

    def ensure_device(self):
        """确保已选定设备：未选时自动检测，多设备时让用户选择。"""
        if self.current_device:
            return True
        devices = self.get_connected_devices()
        if not devices:
            print("未检测到已连接的设备，请检查 USB 连接与调试授权")
            return False
        if len(devices) == 1:
            self.current_device = devices[0]
            print(f"已自动选择设备: {self.current_device}")
            return True
        print("\n检测到多个设备:")
        for i, dev in enumerate(devices, 1):
            print(f"  {i}. {dev}")
        choice = input("请选择设备编号 (默认 1): ").strip()
        idx = int(choice) - 1 if choice.isdigit() and 1 <= int(choice) <= len(devices) else 0
        self.current_device = devices[idx]
        print(f"已选择设备: {self.current_device}")
        return True

    # ---------------- 设备管理 ----------------

    def list_devices(self):
        print("\n=== 连接的设备 ===")
        self._run(["adb", "devices", "-l"])

    def select_device(self):
        devices = self.get_connected_devices()
        if not devices:
            print("没有找到已连接的设备")
            return
        print("\n可用设备:")
        for i, dev in enumerate(devices, 1):
            print(f"  {i}. {dev}")
        try:
            choice = int(input("\n选择设备编号: "))
            if 1 <= choice <= len(devices):
                self.current_device = devices[choice - 1]
                print(f"已选择设备: {self.current_device}")
            else:
                print("无效选择")
        except ValueError:
            print("请输入有效数字")

    def get_device_info(self):
        if not self.ensure_device():
            return
        print("\n=== 设备信息 ===")
        props = [
            ("ro.product.model", "设备型号"),
            ("ro.product.brand", "品牌"),
            ("ro.product.manufacturer", "制造商"),
            ("ro.build.version.release", "Android版本"),
            ("ro.build.version.sdk", "SDK版本"),
            ("ro.build.id", "Build ID"),
            ("ro.product.cpu.abi", "CPU架构"),
        ]
        for prop, desc in props:
            result = self._run(
                self._adb_args("shell", "getprop", prop), capture_output=True
            )
            print(f"{desc}: {result if result else '未知'}")

    def reboot_device(self):
        if not self.ensure_device():
            return
        print("\n重启选项:")
        print("  1. 正常重启")
        print("  2. 重启到 Recovery")
        print("  3. 重启到 Bootloader")
        print("  4. 重启到 Fastboot")
        choice = input("选择 (1/2/3/4): ").strip()
        mode_map = {"1": "", "2": "recovery", "3": "bootloader", "4": "fastboot"}
        if choice in mode_map:
            args = ["reboot"] + ([mode_map[choice]] if mode_map[choice] else [])
            self._run(self._adb_args(*args))
            print("设备正在重启...")
        else:
            print("无效选择")

    # ---------------- 应用管理 ----------------

    def install_apk(self):
        if not self.ensure_device():
            return
        apk_path = input("输入 APK 文件路径: ").strip().strip('"').strip("'")
        if not os.path.exists(apk_path):
            print("文件不存在")
            return
        print("正在安装...")
        if self._run(self._adb_args("install", "-r", apk_path)):
            print("安装完成")

    def uninstall_app(self):
        if not self.ensure_device():
            return
        package = input("输入包名: ").strip()
        if package and self._run(self._adb_args("uninstall", package)):
            print("卸载完成")

    def list_packages(self):
        if not self.ensure_device():
            return
        print("\n=== 已安装应用 ===")
        self._run(self._adb_args("shell", "pm", "list", "packages"))

    def clear_app_data(self):
        if not self.ensure_device():
            return
        package = input("输入包名: ").strip()
        if package and self._run(self._adb_args("shell", "pm", "clear", package)):
            print("数据已清除")

    # ---------------- 文件操作 ----------------

    def push_file(self):
        if not self.ensure_device():
            return
        local_path = input("输入本地文件路径: ").strip().strip('"').strip("'")
        default_remote = "/storage/emulated/0/0file/FromAbd/"
        remote_path = input(f"输入设备目标路径 (默认: {default_remote}): ").strip()
        if not remote_path:
            remote_path = default_remote
        if not os.path.exists(local_path):
            print("本地文件不存在")
            return
        if self._run(self._adb_args("push", local_path, remote_path)):
            print(f"推送完成 -> {remote_path}")

    def pull_file(self):
        if not self.ensure_device():
            return
        remote_path = input("输入设备文件路径: ").strip()
        default_local = os.path.join(SCRIPT_DIR, "FromPhone")
        local_path = input(f"输入本地保存路径 (默认: {default_local}): ").strip().strip('"').strip("'")
        if not local_path:
            local_path = default_local
        os.makedirs(local_path, exist_ok=True)
        if self._run(self._adb_args("pull", remote_path, local_path)):
            print(f"拉取完成 -> {local_path}")

    # ---------------- 多媒体 ----------------

    def screenshot(self):
        if not self.ensure_device():
            return
        filename = f"screenshot_{int(time.time())}.png"
        recorder_dir = os.path.join(SCRIPT_DIR, "Recorder")
        os.makedirs(recorder_dir, exist_ok=True)
        local_path = os.path.join(recorder_dir, filename)
        device_temp = f"/sdcard/{filename}"

        self._run(self._adb_args("shell", "screencap", "-p", device_temp))
        ok = self._run(self._adb_args("pull", device_temp, local_path))
        self._run(self._adb_args("shell", "rm", device_temp))
        if ok:
            print(f"截屏已保存: {local_path}")

    def screenrecord(self):
        if not self.ensure_device():
            return
        filename = f"record_{int(time.time())}.mp4"
        recorder_dir = os.path.join(SCRIPT_DIR, "Recorder")
        os.makedirs(recorder_dir, exist_ok=True)
        local_path = os.path.join(recorder_dir, filename)
        device_temp = f"/sdcard/{filename}"

        print("\n录屏开始 (最长180秒，按 Ctrl+C 停止)")
        print(f"将保存到: {local_path}")
        try:
            self._run(self._adb_args(
                "shell", "screenrecord", "--time-limit", "180", device_temp))
        except KeyboardInterrupt:
            pass

        time.sleep(1)
        ok = self._run(self._adb_args("pull", device_temp, local_path))
        self._run(self._adb_args("shell", "rm", device_temp))
        if ok:
            print(f"录屏已保存: {local_path}")

    # ---------------- 调试 ----------------

    def shell_command(self):
        if not self.ensure_device():
            return
        cmd_str = input("输入 shell 命令: ").strip()
        if not cmd_str:
            return
        try:
            parts = shlex.split(cmd_str)
        except ValueError:
            parts = cmd_str.split()
        self._run(self._adb_args("shell", *parts))

    def logcat(self):
        if not self.ensure_device():
            return
        print("\n日志输出 (Ctrl+C 停止):")
        print("过滤选项: 1.按包名/关键字 2.按级别 3.全部")
        choice = input("选择 (1/2/3): ").strip()

        args = ["logcat"]
        keyword = None
        if choice == "1":
            keyword = input("输入包名或关键字: ").strip()
        elif choice == "2":
            level = input("输入级别 (V/D/I/W/E/F): ").strip().upper()
            if level in ("V", "D", "I", "W", "E", "F"):
                args.append(f"*:{level}")

        cmd = self._adb_args(*args)
        try:
            if keyword:
                proc = subprocess.Popen(
                    cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="ignore",
                )
                try:
                    for line in proc.stdout:
                        if keyword in line:
                            print(line, end="")
                except KeyboardInterrupt:
                    proc.terminate()
            else:
                subprocess.run(cmd)
        except KeyboardInterrupt:
            print("\n日志已停止")

    # ---------------- 网络连接 ----------------

    def tcpip_mode(self):
        if not self.ensure_device():
            return
        port = input("输入端口 (默认 5555): ").strip() or "5555"
        if self._run(self._adb_args("tcpip", port)):
            print(f"已启用 TCP/IP 模式，端口: {port}")

    def connect_network(self):
        ip_port = input("输入设备IP和端口 (如 192.168.1.100:5555): ").strip()
        if ip_port:
            self._run(["adb", "connect", ip_port])

    def disconnect_network(self):
        ip_port = input("输入设备IP和端口: ").strip()
        if ip_port:
            self._run(["adb", "disconnect", ip_port])

    # ---------------- 按日期分类拉取文件 ----------------

    @staticmethod
    def _get_valid_date_input(prompt_text):
        """读取 8 位日期输入，空输入返回 None（不限）。"""
        while True:
            user_input = input(prompt_text).strip()
            if not user_input:
                return None
            clean_date = re.sub(r"[-_.]", "", user_input)
            if len(clean_date) == 8 and clean_date.isdigit():
                return int(clean_date)
            print("输入格式错误！请输入 8 位日期（如 20250519），或直接回车跳过。")

    def classify_pull_by_date(self):
        """按文件名中的日期筛选手机文件，分类拉取到本地日期文件夹。"""
        if not self.ensure_device():
            return

        print("\n" + "=" * 50)
        print("   ADB 文件智能分类拉取 (按日期归类)")
        print("=" * 50)
        print(f"设备 ID: {self.current_device}")
        print("-" * 50)

        default_phone_dir = "/storage/emulated/0/DCIM/Camera/"
        print(f"请输入【手机文件目录】(直接回车默认: {default_phone_dir})")
        phone_dir = input("手机路径 >> ").strip() or default_phone_dir
        if not phone_dir.endswith("/"):
            phone_dir += "/"

        default_local_dir = os.path.join(SCRIPT_DIR, "image")
        print("\n请输入【电脑保存目录】(直接回车默认脚本目录下的 image)")
        local_dir = input("电脑路径 >> ").strip().strip('"').strip("'")
        if not local_dir:
            local_dir = default_local_dir
        elif local_dir == "当前目录" or local_dir == ".":
            local_dir = SCRIPT_DIR

        print("-" * 50)
        print("请输入需要筛选的【起止日期】（格式如：20250519）")
        start_date = self._get_valid_date_input("开始日期 (直接回车表示【不限】) >> ")
        end_date = self._get_valid_date_input("结束日期 (直接回车表示【不限】) >> ")

        range_display = f"{start_date or '不限'} 至 {end_date or '不限'}"
        print("\n" + "=" * 50)
        print(f" 设备 ID: {self.current_device}")
        print(f" 手机读取目录: {phone_dir}")
        print(f" 电脑保存目录: {local_dir}")
        print(f" 日期筛选范围: {range_display}")
        print("=" * 50)
        print("\n正在读取手机目录，请稍候...")

        files_output = self._run(
            self._adb_args("shell", "ls", phone_dir), capture_output=True
        )
        if not files_output:
            print("[错误] 未能读取到手机文件。请确认路径是否正确，"
                  "以及手机屏幕是否已解锁并允许文件传输。")
            return

        file_list = [
            f.strip() for f in files_output.splitlines()
            if f.strip() and not f.strip().startswith("ls:")
        ]
        total_files = len(file_list)
        print(f"成功获取到 {total_files} 个文件，开始筛选...")

        success_count = 0
        skip_count = 0
        filtered_count = 0
        fail_count = 0

        for idx, file_name in enumerate(file_list, 1):
            match = DATE_PATTERN.search(file_name)
            if not match:
                filtered_count += 1
                continue

            date_str = re.sub(r"[-_.]", "", match.group())
            date_num = int(date_str)
            if start_date and date_num < start_date:
                filtered_count += 1
                continue
            if end_date and date_num > end_date:
                filtered_count += 1
                continue

            day_folder = os.path.join(local_dir, date_str)
            os.makedirs(day_folder, exist_ok=True)
            local_file_path = os.path.join(day_folder, file_name)
            if os.path.exists(local_file_path):
                skip_count += 1
                continue

            phone_file_path = f"{phone_dir}{file_name}"
            print(f"[{idx}/{total_files}] 归类中 -> 文件夹 [{date_str}]: {file_name}")
            result = subprocess.run(
                self._adb_args("pull", phone_file_path, day_folder),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            if result.returncode == 0:
                success_count += 1
            else:
                fail_count += 1
                print(f" 复制失败: {file_name}")

        print("\n" + "=" * 50)
        print("                任务完成！")
        print("=" * 50)
        print(
            f"统计：成功复制 {success_count} 个新文件（含视频/图片），"
            f"跳过重复 {skip_count} 个，失败 {fail_count} 个，"
            f"未能识别或日期不符 {filtered_count} 个。"
        )

    # ---------------- 主菜单 ----------------

    def show_menu(self):
        print("\n" + "=" * 50)
        print("         ADB Toolbox 命令集成工具")
        print("=" * 50)
        if self.current_device:
            print(f"当前设备: {self.current_device}")
        print("-" * 50)
        print("  设备管理:")
        print("    1.  列出设备")
        print("    2.  选择设备")
        print("    3.  设备信息")
        print("    4.  重启设备")
        print("-" * 50)
        print("  应用管理:")
        print("    5.  安装 APK")
        print("    6.  卸载应用")
        print("    7.  列出已安装包")
        print("    8.  清除应用数据")
        print("-" * 50)
        print("  文件操作:")
        print("    9.  推送文件")
        print("    10. 拉取文件")
        print("    18. 按日期分类拉取手机文件（照片/视频归类）")
        print("-" * 50)
        print("  多媒体:")
        print("    11. 截屏")
        print("    12. 录屏")
        print("-" * 50)
        print("  调试:")
        print("    13. Shell 命令")
        print("    14. 查看日志")
        print("-" * 50)
        print("  网络连接:")
        print("    15. TCP/IP 模式")
        print("    16. 连接设备")
        print("    17. 断开连接")
        print("-" * 50)
        print("  0.  退出")
        print("=" * 50)

    def run(self):
        if not self.check_adb():
            return

        actions = {
            "1": self.list_devices,
            "2": self.select_device,
            "3": self.get_device_info,
            "4": self.reboot_device,
            "5": self.install_apk,
            "6": self.uninstall_app,
            "7": self.list_packages,
            "8": self.clear_app_data,
            "9": self.push_file,
            "10": self.pull_file,
            "11": self.screenshot,
            "12": self.screenrecord,
            "13": self.shell_command,
            "14": self.logcat,
            "15": self.tcpip_mode,
            "16": self.connect_network,
            "17": self.disconnect_network,
            "18": self.classify_pull_by_date,
        }

        while True:
            self.show_menu()
            choice = input("\n请选择操作: ").strip()
            if choice == "0":
                print("再见!")
                break
            if choice in actions:
                try:
                    actions[choice]()
                except KeyboardInterrupt:
                    print("\n操作已取消")
                except Exception as e:
                    print(f"发生错误: {e}")
            else:
                print("无效选择，请重试")
            input("\n按回车继续...")


if __name__ == "__main__":
    tool = ADBTool()
    tool.run()
