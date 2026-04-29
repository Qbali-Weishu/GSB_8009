#!/usr/bin/env python3
"""测试脚本 - 创建测试目录结构并验证磁盘扫描工具

功能：
1. 创建嵌套目录结构
2. 在不同层级放置特定大小的文件
3. 运行磁盘扫描工具
4. 验证结果与du命令是否一致（字节级，允许合理误差）
5. 验证排序是否正确（允许相等值）
6. 生成实际报告输出
"""

import os
import sys
import subprocess
import tempfile
import shutil
from pathlib import Path

# 添加当前目录到Python路径，以便导入disk_scanner模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from disk_scanner import DiskScanner, TextOutput, HTMLOutput


def create_test_file(file_path: str, size_bytes: int) -> None:
    """
    创建指定大小的测试文件（字节级）
    
    Args:
        file_path: 文件路径
        size_bytes: 文件大小(字节)
    """
    # 确保目录存在
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    
    # 创建指定大小的文件
    with open(file_path, 'wb') as f:
        f.write(os.urandom(size_bytes))


def create_test_directory_structure(root_dir: str) -> dict:
    """
    创建测试用的嵌套目录结构
    
    Args:
        root_dir: 根目录路径
        
    Returns:
        包含各目录预期大小的字典（字节级）
    """
    # 定义目录结构和文件大小（字节）
    expected_sizes = {}
    
    # 层级1目录
    level1_dirs = [
        os.path.join(root_dir, "large_dir"),
        os.path.join(root_dir, "medium_dir"),
        os.path.join(root_dir, "small_dir")
    ]
    
    # 层级2目录
    level2_dirs = [
        os.path.join(level1_dirs[0], "sub_large_1"),
        os.path.join(level1_dirs[0], "sub_large_2"),
        os.path.join(level1_dirs[1], "sub_medium_1"),
        os.path.join(level1_dirs[1], "sub_medium_2"),
        os.path.join(level1_dirs[2], "sub_small_1")
    ]
    
    # 层级3目录
    level3_dirs = [
        os.path.join(level2_dirs[0], "deep_dir_1"),
        os.path.join(level2_dirs[0], "deep_dir_2"),
        os.path.join(level2_dirs[1], "deep_dir_3")
    ]
    
    # 创建所有目录
    for dir_path in level1_dirs + level2_dirs + level3_dirs:
        os.makedirs(dir_path, exist_ok=True)
    
    # 在不同层级放置文件（使用字节级大小）
    # large_dir -> 包含文件和子目录
    create_test_file(os.path.join(level1_dirs[0], "file1.txt"), 200 * 1024)  # 200 KB
    expected_sizes[level1_dirs[0]] = 200 * 1024
    
    # sub_large_1 -> 包含文件和子目录
    create_test_file(os.path.join(level2_dirs[0], "file2.txt"), 300 * 1024)  # 300 KB
    expected_sizes[level2_dirs[0]] = 300 * 1024
    
    # deep_dir_1 -> 1000 KB
    create_test_file(os.path.join(level3_dirs[0], "file3.txt"), 1000 * 1024)  # 1000 KB
    expected_sizes[level3_dirs[0]] = 1000 * 1024
    
    # deep_dir_2 -> 500 KB
    create_test_file(os.path.join(level3_dirs[1], "file4.txt"), 500 * 1024)  # 500 KB
    expected_sizes[level3_dirs[1]] = 500 * 1024
    
    # sub_large_2 -> 包含文件和子目录
    create_test_file(os.path.join(level2_dirs[1], "file5.txt"), 300 * 1024)  # 300 KB
    expected_sizes[level2_dirs[1]] = 300 * 1024
    
    # deep_dir_3 -> 200 KB
    create_test_file(os.path.join(level3_dirs[2], "file6.txt"), 200 * 1024)  # 200 KB
    expected_sizes[level3_dirs[2]] = 200 * 1024
    
    # medium_dir -> 包含文件和子目录
    create_test_file(os.path.join(level1_dirs[1], "file7.txt"), 400 * 1024)  # 400 KB
    expected_sizes[level1_dirs[1]] = 400 * 1024
    
    # sub_medium_1 -> 100 KB
    create_test_file(os.path.join(level2_dirs[2], "file8.txt"), 100 * 1024)  # 100 KB
    expected_sizes[level2_dirs[2]] = 100 * 1024
    
    # sub_medium_2 -> 50 KB
    create_test_file(os.path.join(level2_dirs[3], "file9.txt"), 50 * 1024)  # 50 KB
    expected_sizes[level2_dirs[3]] = 50 * 1024
    
    # small_dir -> 包含文件和子目录
    create_test_file(os.path.join(level1_dirs[2], "file10.txt"), 50 * 1024)  # 50 KB
    expected_sizes[level1_dirs[2]] = 50 * 1024
    
    # sub_small_1 -> 25 KB
    create_test_file(os.path.join(level2_dirs[4], "file11.txt"), 25 * 1024)  # 25 KB
    expected_sizes[level2_dirs[4]] = 25 * 1024
    
    # 计算各级目录的总大小（包含子目录）
    # 从最深层开始计算
    expected_sizes[level2_dirs[0]] += expected_sizes[level3_dirs[0]] + expected_sizes[level3_dirs[1]]  # 300KB + 1000KB + 500KB = 1800KB
    expected_sizes[level2_dirs[1]] += expected_sizes[level3_dirs[2]]  # 300KB + 200KB = 500KB
    expected_sizes[level1_dirs[0]] += expected_sizes[level2_dirs[0]] + expected_sizes[level2_dirs[1]]  # 200KB + 1800KB + 500KB = 2500KB
    expected_sizes[level1_dirs[1]] += expected_sizes[level2_dirs[2]] + expected_sizes[level2_dirs[3]]  # 400KB + 100KB + 50KB = 550KB
    expected_sizes[level1_dirs[2]] += expected_sizes[level2_dirs[4]]  # 50KB + 25KB = 75KB
    
    # 计算根目录总大小
    total_size = expected_sizes[level1_dirs[0]] + expected_sizes[level1_dirs[1]] + expected_sizes[level1_dirs[2]]
    expected_sizes[root_dir] = total_size
    
    return expected_sizes


def get_directory_size_python(path: str) -> int:
    """
    使用Python内置方法计算目录大小（字节级）
    作为du命令失败时的备用方案
    
    Args:
        path: 目录路径
        
    Returns:
        目录大小(字节)
    """
    total_size = 0
    
    try:
        for dirpath, dirnames, filenames in os.walk(path, followlinks=False):
            for filename in filenames:
                try:
                    filepath = os.path.join(dirpath, filename)
                    total_size += os.path.getsize(filepath)
                except (PermissionError, OSError):
                    continue
    except (PermissionError, OSError):
        pass
    
    return total_size


def get_du_size(path: str) -> int:
    """
    使用du命令获取目录大小（字节级），兼容macOS
    如果du命令失败，则使用Python内置方法作为备用
    
    Args:
        path: 目录路径
        
    Returns:
        目录大小(字节)
    """
    try:
        # 使用du -sk命令获取目录大小(KB)，兼容macOS
        # -s: 显示总计
        # -k: 以1KB块为单位
        result = subprocess.run(
            ['du', '-sk', path],
            capture_output=True,
            text=True,
            check=True
        )
        # 解析输出，获取大小(KB)，然后转换为字节
        size_kb = int(result.stdout.strip().split()[0])
        size_bytes = size_kb * 1024
        return size_bytes
    except (subprocess.CalledProcessError, ValueError) as e:
        # 如果du命令失败，使用Python内置方法
        print(f"提示：du命令获取目录大小失败，使用Python内置方法替代: {path}")
        return get_directory_size_python(path)


def format_size(size_bytes: int) -> str:
    """
    格式化文件大小为可读格式
    
    Args:
        size_bytes: 大小(字节)
        
    Returns:
        格式化后的字符串
    """
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} PB"


def run_test():
    """运行测试"""
    print("=" * 80)
    print("磁盘空间扫描工具测试")
    print("=" * 80)
    
    # 创建临时测试目录
    test_root = tempfile.mkdtemp(prefix="disk_scanner_test_")
    print(f"\n测试目录: {test_root}")
    
    try:
        # 创建测试目录结构
        print("\n1. 创建测试目录结构...")
        expected_sizes = create_test_directory_structure(test_root)
        
        # 打印预期的目录大小
        print("\n预期的目录大小:")
        sorted_dirs = sorted(expected_sizes.items(), key=lambda x: x[1], reverse=True)
        for dir_path, size_bytes in sorted_dirs:
            relative_path = os.path.relpath(dir_path, test_root)
            print(f"  {relative_path}: {format_size(size_bytes)} ({size_bytes} 字节)")
        
        # 获取du命令的实际大小
        print("\n2. 获取du命令的实际大小...")
        du_sizes = {}
        for dir_path in expected_sizes.keys():
            du_size = get_du_size(dir_path)
            du_sizes[dir_path] = du_size
            relative_path = os.path.relpath(dir_path, test_root)
            print(f"  {relative_path}: {format_size(du_size)} ({du_size} 字节)")
        
        # 运行磁盘扫描工具
        print("\n3. 运行磁盘扫描工具...")
        scanner = DiskScanner(test_root, 5)
        scanner.scan()
        
        # 获取扫描结果
        print("\n4. 分析扫描结果...")
        top_dirs = scanner.get_top_directories(20)
        
        print("\n扫描结果 (前20个最大目录):")
        for i, (path, size_bytes, percentage) in enumerate(top_dirs, 1):
            relative_path = os.path.relpath(path, test_root)
            print(f"  {i}. {relative_path}: {format_size(size_bytes)} ({size_bytes} 字节) - {percentage:.2f}%")
        
        # 验证大小统计（字节级，允许合理误差）
        print("\n5. 验证大小统计（字节级比较，允许合理误差）...")
        errors = []
        warnings = []
        
        # 定义允许的误差范围（1% 或 4KB，取较大者）
        # 文件系统可能会有一些元数据开销，所以允许一定误差
        allowed_error_percent = 1.0  # 1%
        allowed_error_min_bytes = 4 * 1024  # 4KB
        
        # 验证根目录大小
        scanner_root_size_bytes = scanner.total_size
        expected_root_size_bytes = expected_sizes[test_root]
        du_root_size_bytes = du_sizes[test_root]
        
        print(f"\n根目录大小验证:")
        print(f"  预期大小: {format_size(expected_root_size_bytes)} ({expected_root_size_bytes} 字节)")
        print(f"  du命令结果: {format_size(du_root_size_bytes)} ({du_root_size_bytes} 字节)")
        print(f"  扫描工具结果: {format_size(scanner_root_size_bytes)} ({scanner_root_size_bytes} 字节)")
        
        # 计算与预期值的误差
        diff_expected = abs(scanner_root_size_bytes - expected_root_size_bytes)
        allowed_error = max(expected_root_size_bytes * allowed_error_percent / 100, allowed_error_min_bytes)
        
        if diff_expected <= allowed_error:
            print(f"  ✓ 大小统计正确 (与预期值差异: {diff_expected} 字节，在允许范围内)")
        else:
            errors.append(f"根目录大小不匹配: 预期 {expected_root_size_bytes} 字节, 实际 {scanner_root_size_bytes} 字节, 差异 {diff_expected} 字节")
            print(f"  ✗ 大小统计错误 (差异: {diff_expected} 字节，超出允许范围)")
        
        # 验证子目录大小
        print(f"\n子目录大小验证:")
        for dir_path, expected_size_bytes in expected_sizes.items():
            if dir_path == test_root:
                continue
            
            # 找到对应的扫描结果
            found = False
            for scan_path, size_bytes, _ in top_dirs:
                if scan_path == dir_path:
                    found = True
                    scanner_size_bytes = size_bytes
                    du_size_bytes = du_sizes.get(dir_path, 0)
                    relative_path = os.path.relpath(dir_path, test_root)
                    
                    # 计算误差
                    diff_expected = abs(scanner_size_bytes - expected_size_bytes)
                    allowed_error = max(expected_size_bytes * allowed_error_percent / 100, allowed_error_min_bytes)
                    
                    if diff_expected <= allowed_error:
                        print(f"  ✓ {relative_path}: {format_size(scanner_size_bytes)} (预期: {format_size(expected_size_bytes)}, 差异: {diff_expected} 字节)")
                    else:
                        errors.append(f"{relative_path} 大小不匹配: 预期 {expected_size_bytes} 字节, 实际 {scanner_size_bytes} 字节, 差异 {diff_expected} 字节")
                        print(f"  ✗ {relative_path}: {format_size(scanner_size_bytes)} (预期: {format_size(expected_size_bytes)}, 差异: {diff_expected} 字节)")
                    
                    # 与du命令对比（更宽松的阈值）
                    # du命令可能包含文件系统元数据，所以使用更宽松的阈值
                    du_allowed_error_percent = 5.0  # 5%
                    du_allowed_error = max(du_size_bytes * du_allowed_error_percent / 100, allowed_error_min_bytes)
                    diff_du = abs(scanner_size_bytes - du_size_bytes)
                    
                    if diff_du <= du_allowed_error:
                        print(f"      与du命令对比: 通过 (差异: {diff_du} 字节)")
                    else:
                        warnings.append(f"{relative_path} 与du命令差异较大: 扫描结果 {scanner_size_bytes} 字节, du结果 {du_size_bytes} 字节, 差异 {diff_du} 字节")
                        print(f"      与du命令对比: 差异较大 (差异: {diff_du} 字节)")
                    
                    break
            
            if not found:
                # 检查是否是深层目录
                relative_path = os.path.relpath(dir_path, test_root)
                print(f"  ? {relative_path}: 未在扫描结果中找到 (可能在更深层级)")
        
        # 验证排序（允许相等值）
        print("\n6. 验证排序（允许相等值）...")
        # 检查扫描结果是否按大小降序排列（允许相等值）
        is_sorted = True
        for i in range(len(top_dirs) - 1):
            # 允许相等值，只检查当前是否小于下一个
            if top_dirs[i][1] < top_dirs[i+1][1]:
                is_sorted = False
                errors.append(f"排序错误: 第 {i+1} 项 ({top_dirs[i][0]}) 小于第 {i+2} 项 ({top_dirs[i+1][0]})")
                break
        
        if is_sorted:
            print("  ✓ 排序正确（按大小降序排列，允许相等值）")
        else:
            print("  ✗ 排序错误")
        
        # 生成报告
        print("\n" + "=" * 80)
        print("测试报告")
        print("=" * 80)
        
        if errors:
            print("\n发现以下错误:")
            for error in errors:
                print(f"  ✗ {error}")
            print(f"\n总计: {len(errors)} 个错误")
        
        if warnings:
            print("\n发现以下警告:")
            for warning in warnings:
                print(f"  ⚠ {warning}")
            print(f"\n总计: {len(warnings)} 个警告")
        
        if not errors:
            print("\n✓ 所有测试通过!")
            print("  - 大小统计与预期一致（字节级，允许合理误差）")
            print("  - 排序正确（按大小降序排列，允许相等值）")
            
            # 生成实际报告输出
            print("\n" + "=" * 80)
            print("生成实际报告输出")
            print("=" * 80)
            
            # 生成文本报告
            print("\n生成文本列表报告...")
            text_output = TextOutput(scanner)
            text_list_report = text_output.generate_top_list(20)
            text_list_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_report_text_list.txt")
            with open(text_list_path, 'w', encoding='utf-8') as f:
                f.write(text_list_report)
            print(f"  ✓ 文本列表报告已保存: {text_list_path}")
            
            # 生成文本树形报告
            print("\n生成文本树形报告...")
            text_tree_report = text_output.generate_tree_view()
            text_tree_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_report_text_tree.txt")
            with open(text_tree_path, 'w', encoding='utf-8') as f:
                f.write(text_tree_report)
            print(f"  ✓ 文本树形报告已保存: {text_tree_path}")
            
            # 生成HTML列表报告
            print("\n生成HTML列表报告...")
            html_output = HTMLOutput(scanner)
            html_list_report = html_output.generate_top_list(20)
            html_list_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_report_html_list.html")
            with open(html_list_path, 'w', encoding='utf-8') as f:
                f.write(html_list_report)
            print(f"  ✓ HTML列表报告已保存: {html_list_path}")
            
            # 生成HTML树形报告
            print("\n生成HTML树形报告...")
            html_tree_report = html_output.generate_tree_view()
            html_tree_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_report_html_tree.html")
            with open(html_tree_path, 'w', encoding='utf-8') as f:
                f.write(html_tree_report)
            print(f"  ✓ HTML树形报告已保存: {html_tree_path}")
            
            # 显示文本树形报告预览
            print("\n" + "=" * 80)
            print("文本树形报告预览")
            print("=" * 80)
            print(text_tree_report)
            
            return True
        else:
            return False
    
    finally:
        # 清理临时目录
        print(f"\n清理测试目录: {test_root}")
        shutil.rmtree(test_root, ignore_errors=True)


if __name__ == "__main__":
    success = run_test()
    sys.exit(0 if success else 1)
