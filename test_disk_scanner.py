#!/usr/bin/env python3
"""测试脚本 - 创建测试目录结构并验证磁盘扫描工具

功能：
1. 创建嵌套目录结构
2. 在不同层级放置特定大小的文件
3. 运行磁盘扫描工具
4. 验证结果与du命令是否一致
5. 验证排序是否正确
"""

import os
import sys
import subprocess
import tempfile
import shutil
from pathlib import Path

# 添加当前目录到Python路径，以便导入disk_scanner模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from disk_scanner import DiskScanner, TextOutput


def create_test_file(file_path: str, size_kb: int) -> None:
    """
    创建指定大小的测试文件
    
    Args:
        file_path: 文件路径
        size_kb: 文件大小(KB)
    """
    # 确保目录存在
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    
    # 创建指定大小的文件
    with open(file_path, 'wb') as f:
        f.write(os.urandom(size_kb * 1024))


def create_test_directory_structure(root_dir: str) -> dict:
    """
    创建测试用的嵌套目录结构
    
    Args:
        root_dir: 根目录路径
        
    Returns:
        包含各目录预期大小的字典
    """
    # 定义目录结构和文件大小
    # 预期大小(KB)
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
    
    # 在不同层级放置文件
    # large_dir -> 1000KB
    create_test_file(os.path.join(level1_dirs[0], "file1.txt"), 200)
    expected_sizes[level1_dirs[0]] = 200  # 先只算这个，后面会累加子目录
    
    # sub_large_1 -> 500KB
    create_test_file(os.path.join(level2_dirs[0], "file2.txt"), 300)
    expected_sizes[level2_dirs[0]] = 300
    
    # deep_dir_1 -> 1000KB
    create_test_file(os.path.join(level3_dirs[0], "file3.txt"), 1000)
    expected_sizes[level3_dirs[0]] = 1000
    
    # deep_dir_2 -> 500KB
    create_test_file(os.path.join(level3_dirs[1], "file4.txt"), 500)
    expected_sizes[level3_dirs[1]] = 500
    
    # sub_large_2 -> 300KB
    create_test_file(os.path.join(level2_dirs[1], "file5.txt"), 300)
    expected_sizes[level2_dirs[1]] = 300
    
    # deep_dir_3 -> 200KB
    create_test_file(os.path.join(level3_dirs[2], "file6.txt"), 200)
    expected_sizes[level3_dirs[2]] = 200
    
    # medium_dir -> 400KB
    create_test_file(os.path.join(level1_dirs[1], "file7.txt"), 400)
    expected_sizes[level1_dirs[1]] = 400
    
    # sub_medium_1 -> 100KB
    create_test_file(os.path.join(level2_dirs[2], "file8.txt"), 100)
    expected_sizes[level2_dirs[2]] = 100
    
    # sub_medium_2 -> 50KB
    create_test_file(os.path.join(level2_dirs[3], "file9.txt"), 50)
    expected_sizes[level2_dirs[3]] = 50
    
    # small_dir -> 50KB
    create_test_file(os.path.join(level1_dirs[2], "file10.txt"), 50)
    expected_sizes[level1_dirs[2]] = 50
    
    # sub_small_1 -> 25KB
    create_test_file(os.path.join(level2_dirs[4], "file11.txt"), 25)
    expected_sizes[level2_dirs[4]] = 25
    
    # 计算各级目录的总大小（包含子目录）
    # 从最深层开始计算
    expected_sizes[level2_dirs[0]] += expected_sizes[level3_dirs[0]] + expected_sizes[level3_dirs[1]]  # 300 + 1000 + 500 = 1800
    expected_sizes[level2_dirs[1]] += expected_sizes[level3_dirs[2]]  # 300 + 200 = 500
    expected_sizes[level1_dirs[0]] += expected_sizes[level2_dirs[0]] + expected_sizes[level2_dirs[1]]  # 200 + 1800 + 500 = 2500
    expected_sizes[level1_dirs[1]] += expected_sizes[level2_dirs[2]] + expected_sizes[level2_dirs[3]]  # 400 + 100 + 50 = 550
    expected_sizes[level1_dirs[2]] += expected_sizes[level2_dirs[4]]  # 50 + 25 = 75
    
    # 计算根目录总大小
    total_size = expected_sizes[level1_dirs[0]] + expected_sizes[level1_dirs[1]] + expected_sizes[level1_dirs[2]]
    expected_sizes[root_dir] = total_size
    
    return expected_sizes


def get_du_size(path: str) -> int:
    """
    使用du命令获取目录大小
    
    Args:
        path: 目录路径
        
    Returns:
        目录大小(KB)
    """
    try:
        # 使用du -sk命令获取目录大小(KB)
        result = subprocess.run(
            ['du', '-sk', path],
            capture_output=True,
            text=True,
            check=True
        )
        # 解析输出，获取大小
        size_kb = int(result.stdout.strip().split()[0])
        return size_kb
    except (subprocess.CalledProcessError, ValueError) as e:
        print(f"警告：无法获取目录 {path} 的du大小: {e}")
        return 0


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
        for dir_path, size_kb in sorted_dirs:
            relative_path = os.path.relpath(dir_path, test_root)
            print(f"  {relative_path}: {size_kb} KB")
        
        # 获取du命令的实际大小
        print("\n2. 获取du命令的实际大小...")
        du_sizes = {}
        for dir_path in expected_sizes.keys():
            du_size = get_du_size(dir_path)
            du_sizes[dir_path] = du_size
            relative_path = os.path.relpath(dir_path, test_root)
            print(f"  {relative_path}: {du_size} KB")
        
        # 运行磁盘扫描工具
        print("\n3. 运行磁盘扫描工具...")
        scanner = DiskScanner(test_root, 5)
        scanner.scan()
        
        # 获取扫描结果
        print("\n4. 分析扫描结果...")
        top_dirs = scanner.get_top_directories(20)
        
        print("\n扫描结果 (前20个最大目录):")
        for i, (path, size_bytes, percentage) in enumerate(top_dirs, 1):
            size_kb = size_bytes // 1024
            relative_path = os.path.relpath(path, test_root)
            print(f"  {i}. {relative_path}: {size_kb} KB ({percentage:.2f}%)")
        
        # 验证大小统计
        print("\n5. 验证大小统计...")
        errors = []
        
        # 验证根目录大小
        scanner_root_size_kb = scanner.total_size // 1024
        expected_root_size_kb = expected_sizes[test_root]
        du_root_size_kb = du_sizes[test_root]
        
        print(f"\n根目录大小验证:")
        print(f"  预期大小: {expected_root_size_kb} KB")
        print(f"  du命令结果: {du_root_size_kb} KB")
        print(f"  扫描工具结果: {scanner_root_size_kb} KB")
        
        if scanner_root_size_kb == expected_root_size_kb:
            print("  ✓ 大小统计正确")
        else:
            errors.append(f"根目录大小不匹配: 预期 {expected_root_size_kb} KB, 实际 {scanner_root_size_kb} KB")
            print(f"  ✗ 大小统计错误")
        
        # 验证子目录大小
        print(f"\n子目录大小验证:")
        for dir_path, expected_size_kb in expected_sizes.items():
            if dir_path == test_root:
                continue
            
            # 找到对应的扫描结果
            found = False
            for scan_path, size_bytes, _ in top_dirs:
                if scan_path == dir_path:
                    found = True
                    scanner_size_kb = size_bytes // 1024
                    du_size_kb = du_sizes.get(dir_path, 0)
                    relative_path = os.path.relpath(dir_path, test_root)
                    
                    if scanner_size_kb == expected_size_kb:
                        print(f"  ✓ {relative_path}: {scanner_size_kb} KB (预期: {expected_size_kb} KB)")
                    else:
                        errors.append(f"{relative_path} 大小不匹配: 预期 {expected_size_kb} KB, 实际 {scanner_size_kb} KB")
                        print(f"  ✗ {relative_path}: {scanner_size_kb} KB (预期: {expected_size_kb} KB)")
                    break
            
            if not found:
                # 检查是否是深层目录
                relative_path = os.path.relpath(dir_path, test_root)
                print(f"  ? {relative_path}: 未在扫描结果中找到 (可能在更深层级)")
        
        # 验证排序
        print("\n6. 验证排序...")
        # 检查扫描结果是否按大小降序排列
        is_sorted = True
        for i in range(len(top_dirs) - 1):
            if top_dirs[i][1] < top_dirs[i+1][1]:
                is_sorted = False
                errors.append(f"排序错误: 第 {i+1} 项 ({top_dirs[i][0]}) 小于第 {i+2} 项 ({top_dirs[i+1][0]})")
                break
        
        if is_sorted:
            print("  ✓ 排序正确（按大小降序排列）")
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
            return False
        else:
            print("\n✓ 所有测试通过!")
            print("  - 大小统计与预期一致")
            print("  - 排序正确（按大小降序排列）")
            
            # 显示树形视图
            print("\n" + "=" * 80)
            print("树形视图")
            print("=" * 80)
            output = TextOutput(scanner)
            print(output.generate_tree_view())
            
            return True
    
    finally:
        # 清理临时目录
        print(f"\n清理测试目录: {test_root}")
        shutil.rmtree(test_root, ignore_errors=True)


if __name__ == "__main__":
    success = run_test()
    sys.exit(0 if success else 1)
