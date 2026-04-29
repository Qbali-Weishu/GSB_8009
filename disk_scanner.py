#!/usr/bin/env python3
"""磁盘空间扫描工具 - 快速定位空间占用大户

功能：
1. 递归计算目录大小
2. 按大小降序排序
3. 树形结构展示占用百分比
4. 支持文本和HTML两种输出格式
"""

import os
import argparse
import sys
from typing import Dict, List, Optional, Tuple
from collections import namedtuple

# 定义目录信息的数据结构
DirectoryInfo = namedtuple('DirectoryInfo', ['path', 'size', 'children'])


class DiskScanner:
    """磁盘空间扫描器"""
    
    def __init__(self, root_path: str, max_depth: int, show_progress: bool = True):
        """
        初始化扫描器
        
        Args:
            root_path: 扫描根目录
            max_depth: 扫描深度
            show_progress: 是否显示进度
        """
        self.root_path = os.path.abspath(root_path)
        self.max_depth = max_depth
        self.total_size = 0
        self.directory_tree = None
        self.show_progress = show_progress
        self.permission_errors = []
    
    def _calculate_directory_size(self, path: str, current_depth: int) -> Tuple[int, List[DirectoryInfo]]:
        """
        统一的递归计算目录大小方法
        
        Args:
            path: 目录路径
            current_depth: 当前深度
            
        Returns:
            目录总大小(字节)和子目录信息列表
        """
        total_size = 0
        children = []
        
        try:
            with os.scandir(path) as entries:
                for entry in entries:
                    try:
                        if entry.is_file(follow_symlinks=False):
                            total_size += entry.stat().st_size
                        elif entry.is_dir(follow_symlinks=False):
                            # 无论深度如何，都计算所有子目录的大小
                            # 但只在深度范围内构建子目录信息
                            child_size, child_children = self._calculate_directory_size(
                                entry.path, current_depth + 1
                            )
                            total_size += child_size
                            
                            # 只有在当前深度小于最大深度时，才添加子目录到children列表
                            if current_depth < self.max_depth:
                                children.append(
                                    DirectoryInfo(entry.path, child_size, child_children)
                                )
                    except PermissionError as e:
                        self.permission_errors.append(f"权限不足: {entry.path}")
                        continue
                    except OSError as e:
                        self.permission_errors.append(f"访问错误: {entry.path} - {e}")
                        continue
        except PermissionError as e:
            self.permission_errors.append(f"权限不足: {path}")
        except OSError as e:
            self.permission_errors.append(f"访问错误: {path} - {e}")
        
        # 显示进度（每扫完一层打个点）
        if self.show_progress and current_depth <= self.max_depth:
            sys.stdout.write(".")
            sys.stdout.flush()
        
        return total_size, children
    
    def scan(self) -> DirectoryInfo:
        """
        执行磁盘扫描
        
        Returns:
            根目录信息
        """
        if self.show_progress:
            print("开始扫描", end="")
            sys.stdout.flush()
        
        # 重置权限错误列表
        self.permission_errors = []
        
        # 统一使用同一个方法计算目录大小
        total_size, children = self._calculate_directory_size(self.root_path, 0)
        self.total_size = total_size
        self.directory_tree = DirectoryInfo(self.root_path, total_size, children)
        
        if self.show_progress:
            print("\n扫描完成！")
            
            # 输出权限错误警告
            if self.permission_errors:
                print(f"\n警告: 扫描过程中遇到 {len(self.permission_errors)} 个权限/访问错误:")
                for error in self.permission_errors[:5]:  # 最多显示前5个
                    print(f"  - {error}")
                if len(self.permission_errors) > 5:
                    print(f"  - ... 还有 {len(self.permission_errors) - 5} 个错误未显示")
        
        return self.directory_tree
    
    def get_top_directories(self, n: int) -> List[Tuple[str, int, float]]:
        """
        获取前N个最大的目录
        
        Args:
            n: 要获取的目录数量
            
        Returns:
            包含(路径, 大小, 百分比)的列表，按大小降序排列
        """
        directories = []
        
        def collect_directories(dir_info: DirectoryInfo):
            if dir_info.path != self.root_path:
                directories.append((dir_info.path, dir_info.size))
            for child in dir_info.children:
                collect_directories(child)
        
        if self.directory_tree:
            collect_directories(self.directory_tree)
        
        # 按大小降序排序
        directories.sort(key=lambda x: x[1], reverse=True)
        
        # 计算百分比并返回前N个
        result = []
        for path, size in directories[:n]:
            percentage = (size / self.total_size * 100) if self.total_size > 0 else 0
            result.append((path, size, percentage))
        
        return result
    
    def format_size(self, size: int) -> str:
        """
        格式化文件大小为可读格式
        
        Args:
            size: 大小(字节)
            
        Returns:
            格式化后的字符串，如 "1.2 GB"
        """
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.2f} {unit}"
            size /= 1024.0
        return f"{size:.2f} PB"


class TextOutput:
    """文本格式输出"""
    
    def __init__(self, scanner: DiskScanner):
        self.scanner = scanner
    
    def generate_top_list(self, n: int) -> str:
        """
        生成前N个最大目录的列表
        
        Args:
            n: 要显示的目录数量
            
        Returns:
            格式化的文本字符串
        """
        if not self.scanner.directory_tree:
            return "未执行扫描，请先调用 scan() 方法。"
        
        top_dirs = self.scanner.get_top_directories(n)
        
        output = []
        output.append("=" * 80)
        output.append(f"磁盘空间扫描报告 - 前 {n} 个最大目录")
        output.append("=" * 80)
        output.append(f"根目录: {self.scanner.root_path}")
        output.append(f"总大小: {self.scanner.format_size(self.scanner.total_size)}")
        output.append("=" * 80)
        
        if not top_dirs:
            output.append("没有找到子目录")
        else:
            # 计算列宽
            max_path_len = max(len(d[0]) for d in top_dirs) if top_dirs else 0
            max_size_len = max(len(self.scanner.format_size(d[1])) for d in top_dirs) if top_dirs else 0
            
            # 表头
            header = f"{'排名':<5} {'路径':<{max_path_len + 2}} {'大小':<{max_size_len + 2}} {'百分比':<10}"
            output.append(header)
            output.append("-" * (5 + max_path_len + 2 + max_size_len + 2 + 10))
            
            # 内容
            for i, (path, size, percentage) in enumerate(top_dirs, 1):
                output.append(f"{i:<5} {path:<{max_path_len + 2}} {self.scanner.format_size(size):<{max_size_len + 2}} {percentage:.2f}%")
        
        return "\n".join(output)
    
    def generate_tree_view(self, max_depth: int = None) -> str:
        """
        生成树形结构视图
        
        Args:
            max_depth: 显示的最大深度，如果为None则使用扫描器的深度
            
        Returns:
            格式化的树形结构字符串
        """
        if not self.scanner.directory_tree:
            return "未执行扫描，请先调用 scan() 方法。"
        
        if max_depth is None:
            max_depth = self.scanner.max_depth
        
        output = []
        output.append("=" * 80)
        output.append("磁盘空间树形视图")
        output.append("=" * 80)
        output.append(f"根目录: {self.scanner.root_path}")
        output.append(f"总大小: {self.scanner.format_size(self.scanner.total_size)}")
        output.append("=" * 80)
        
        def build_tree(dir_info: DirectoryInfo, prefix: str, is_last: bool, current_depth: int):
            if current_depth > max_depth:
                return
            
            # 计算当前目录的百分比
            percentage = (dir_info.size / self.scanner.total_size * 100) if self.scanner.total_size > 0 else 0
            
            # 计算相对路径（所有节点都显示路径）
            if current_depth == 0:
                display_path = dir_info.path
            else:
                # 显示相对路径
                display_path = os.path.relpath(dir_info.path, self.scanner.root_path)
            
            # 构建当前行
            if current_depth == 0:
                line = f"{self.scanner.format_size(dir_info.size)} ({percentage:.2f}%) {display_path}"
            else:
                connector = "└── " if is_last else "├── "
                line = f"{prefix}{connector}{self.scanner.format_size(dir_info.size)} ({percentage:.2f}%) {display_path}"
            
            output.append(line)
            
            # 处理子目录
            if current_depth < max_depth:
                # 按大小降序排序子目录
                sorted_children = sorted(dir_info.children, key=lambda x: x.size, reverse=True)
                
                for i, child in enumerate(sorted_children):
                    is_last_child = i == len(sorted_children) - 1
                    new_prefix = prefix + ("    " if is_last else "│   ")
                    build_tree(child, new_prefix, is_last_child, current_depth + 1)
        
        build_tree(self.scanner.directory_tree, "", True, 0)
        
        return "\n".join(output)


class HTMLOutput:
    """HTML格式输出"""
    
    def __init__(self, scanner: DiskScanner):
        self.scanner = scanner
    
    def generate_top_list(self, n: int) -> str:
        """
        生成前N个最大目录的HTML列表
        
        Args:
            n: 要显示的目录数量
            
        Returns:
            HTML字符串
        """
        if not self.scanner.directory_tree:
            return "<html><body><p>未执行扫描，请先调用 scan() 方法。</p></body></html>"
        
        top_dirs = self.scanner.get_top_directories(n)
        
        html_parts = []
        html_parts.append("<!DOCTYPE html>")
        html_parts.append("<html lang='zh-CN'>")
        html_parts.append("<head>")
        html_parts.append("    <meta charset='UTF-8'>")
        html_parts.append("    <meta name='viewport' content='width=device-width, initial-scale=1.0'>")
        html_parts.append("    <title>磁盘空间扫描报告</title>")
        html_parts.append("    <style>")
        html_parts.append("        * { margin: 0; padding: 0; box-sizing: border-box; }")
        html_parts.append("        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; line-height: 1.6; color: #333; background-color: #f5f5f5; padding: 20px; }")
        html_parts.append("        .container { max-width: 1200px; margin: 0 auto; background-color: white; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); overflow: hidden; }")
        html_parts.append("        .header { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; text-align: center; }")
        html_parts.append("        .header h1 { margin-bottom: 10px; font-size: 2.5em; }")
        html_parts.append("        .header p { font-size: 1.1em; opacity: 0.9; }")
        html_parts.append("        .summary { padding: 20px 30px; background-color: #f8f9fa; border-bottom: 1px solid #e9ecef; }")
        html_parts.append("        .summary-item { display: inline-block; margin-right: 30px; font-size: 1.1em; }")
        html_parts.append("        .summary-label { font-weight: bold; color: #6c757d; }")
        html_parts.append("        .content { padding: 30px; }")
        html_parts.append("        h2 { color: #495057; margin-bottom: 20px; font-size: 1.5em; border-bottom: 2px solid #667eea; padding-bottom: 10px; }")
        html_parts.append("        table { width: 100%; border-collapse: collapse; margin-bottom: 30px; }")
        html_parts.append("        th, td { padding: 15px; text-align: left; border-bottom: 1px solid #e9ecef; }")
        html_parts.append("        th { background-color: #f8f9fa; font-weight: bold; color: #495057; }")
        html_parts.append("        tr:hover { background-color: #f8f9fa; }")
        html_parts.append("        .rank { width: 60px; text-align: center; font-weight: bold; color: #667eea; }")
        html_parts.append("        .size { width: 120px; text-align: right; font-family: 'Courier New', monospace; }")
        html_parts.append("        .percentage { width: 100px; text-align: right; }")
        html_parts.append("        .progress-bar { height: 8px; background-color: #e9ecef; border-radius: 4px; overflow: hidden; margin-top: 5px; }")
        html_parts.append("        .progress-fill { height: 100%; background: linear-gradient(90deg, #667eea 0%, #764ba2 100%); border-radius: 4px; transition: width 0.3s ease; min-width: 5px; }")
        html_parts.append("        .high-usage { background-color: #fff3cd; }")
        html_parts.append("        .high-usage:hover { background-color: #ffeeba; }")
        html_parts.append("    </style>")
        html_parts.append("</head>")
        html_parts.append("<body>")
        html_parts.append("    <div class='container'>")
        html_parts.append("        <div class='header'>")
        html_parts.append("            <h1>磁盘空间扫描报告</h1>")
        html_parts.append("            <p>快速定位空间占用大户</p>")
        html_parts.append("        </div>")
        html_parts.append("        <div class='summary'>")
        html_parts.append(f"            <div class='summary-item'><span class='summary-label'>根目录:</span> {self.scanner.root_path}</div>")
        html_parts.append(f"            <div class='summary-item'><span class='summary-label'>总大小:</span> {self.scanner.format_size(self.scanner.total_size)}</div>")
        html_parts.append("        </div>")
        html_parts.append("        <div class='content'>")
        html_parts.append(f"            <h2>前 {n} 个最大目录</h2>")
        
        if not top_dirs:
            html_parts.append("            <p>没有找到子目录</p>")
        else:
            html_parts.append("            <table>")
            html_parts.append("                <thead>")
            html_parts.append("                    <tr>")
            html_parts.append("                        <th class='rank'>排名</th>")
            html_parts.append("                        <th>路径</th>")
            html_parts.append("                        <th class='size'>大小</th>")
            html_parts.append("                        <th class='percentage'>百分比</th>")
            html_parts.append("                    </tr>")
            html_parts.append("                </thead>")
            html_parts.append("                <tbody>")
            
            for i, (path, size, percentage) in enumerate(top_dirs, 1):
                # 高使用率目录（超过30%）标记为黄色背景
                row_class = " class='high-usage'" if percentage > 30 else ""
                
                html_parts.append(f"                    <tr{row_class}>")
                html_parts.append(f"                        <td class='rank'>{i}</td>")
                html_parts.append(f"                        <td>")
                html_parts.append(f"                            {path}")
                html_parts.append(f"                            <div class='progress-bar'>")
                html_parts.append(f"                                <div class='progress-fill' style='width: {percentage}%;'></div>")
                html_parts.append(f"                            </div>")
                html_parts.append(f"                        </td>")
                html_parts.append(f"                        <td class='size'>{self.scanner.format_size(size)}</td>")
                html_parts.append(f"                        <td class='percentage'>{percentage:.2f}%</td>")
                html_parts.append("                    </tr>")
            
            html_parts.append("                </tbody>")
            html_parts.append("            </table>")
        
        html_parts.append("        </div>")
        html_parts.append("    </div>")
        html_parts.append("</body>")
        html_parts.append("</html>")
        
        return "\n".join(html_parts)
    
    def generate_tree_view(self, max_depth: int = None) -> str:
        """
        生成树形结构的HTML视图
        
        Args:
            max_depth: 显示的最大深度，如果为None则使用扫描器的深度
            
        Returns:
            HTML字符串
        """
        if not self.scanner.directory_tree:
            return "<html><body><p>未执行扫描，请先调用 scan() 方法。</p></body></html>"
        
        if max_depth is None:
            max_depth = self.scanner.max_depth
        
        html_parts = []
        html_parts.append("<!DOCTYPE html>")
        html_parts.append("<html lang='zh-CN'>")
        html_parts.append("<head>")
        html_parts.append("    <meta charset='UTF-8'>")
        html_parts.append("    <meta name='viewport' content='width=device-width, initial-scale=1.0'>")
        html_parts.append("    <title>磁盘空间树形视图</title>")
        html_parts.append("    <style>")
        html_parts.append("        * { margin: 0; padding: 0; box-sizing: border-box; }")
        html_parts.append("        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; line-height: 1.6; color: #333; background-color: #f5f5f5; padding: 20px; }")
        html_parts.append("        .container { max-width: 1200px; margin: 0 auto; background-color: white; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); overflow: hidden; }")
        html_parts.append("        .header { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; text-align: center; }")
        html_parts.append("        .header h1 { margin-bottom: 10px; font-size: 2.5em; }")
        html_parts.append("        .header p { font-size: 1.1em; opacity: 0.9; }")
        html_parts.append("        .summary { padding: 20px 30px; background-color: #f8f9fa; border-bottom: 1px solid #e9ecef; }")
        html_parts.append("        .summary-item { display: inline-block; margin-right: 30px; font-size: 1.1em; }")
        html_parts.append("        .summary-label { font-weight: bold; color: #6c757d; }")
        html_parts.append("        .content { padding: 30px; }")
        html_parts.append("        h2 { color: #495057; margin-bottom: 20px; font-size: 1.5em; border-bottom: 2px solid #667eea; padding-bottom: 10px; }")
        html_parts.append("        .tree { list-style: none; padding-left: 0; }")
        html_parts.append("        .tree ul { list-style: none; padding-left: 20px; margin-left: 10px; border-left: 1px dotted #ccc; }")
        html_parts.append("        .tree-item { margin: 10px 0; padding: 8px 12px; border-radius: 4px; transition: background-color 0.2s ease; }")
        html_parts.append("        .tree-item:hover { background-color: #f8f9fa; }")
        html_parts.append("        .tree-item-header { display: flex; align-items: center; justify-content: space-between; }")
        html_parts.append("        .tree-item-name { display: flex; align-items: center; }")
        html_parts.append("        .tree-icon { margin-right: 8px; color: #667eea; font-size: 1.2em; }")
        html_parts.append("        .tree-size { font-family: 'Courier New', monospace; background-color: #e9ecef; padding: 2px 8px; border-radius: 4px; font-size: 0.9em; }")
        html_parts.append("        .tree-percentage { margin-left: 10px; color: #6c757d; font-size: 0.9em; }")
        html_parts.append("        .progress-bar { height: 6px; background-color: #e9ecef; border-radius: 3px; overflow: hidden; margin-top: 5px; flex-grow: 1; margin-left: 20px; }")
        html_parts.append("        .progress-fill { height: 100%; background: linear-gradient(90deg, #667eea 0%, #764ba2 100%); border-radius: 3px; transition: width 0.3s ease; min-width: 5px; }")
        html_parts.append("        .root-item { background-color: #f0f4ff; border-left: 3px solid #667eea; }")
        html_parts.append("    </style>")
        html_parts.append("</head>")
        html_parts.append("<body>")
        html_parts.append("    <div class='container'>")
        html_parts.append("        <div class='header'>")
        html_parts.append("            <h1>磁盘空间树形视图</h1>")
        html_parts.append("            <p>直观展示各目录空间占用比例</p>")
        html_parts.append("        </div>")
        html_parts.append("        <div class='summary'>")
        html_parts.append(f"            <div class='summary-item'><span class='summary-label'>根目录:</span> {self.scanner.root_path}</div>")
        html_parts.append(f"            <div class='summary-item'><span class='summary-label'>总大小:</span> {self.scanner.format_size(self.scanner.total_size)}</div>")
        html_parts.append("        </div>")
        html_parts.append("        <div class='content'>")
        html_parts.append("            <h2>目录树</h2>")
        
        # 递归构建树形结构
        def build_tree_html(dir_info: DirectoryInfo, current_depth: int) -> str:
            if current_depth > max_depth:
                return ""
            
            # 计算百分比
            percentage = (dir_info.size / self.scanner.total_size * 100) if self.scanner.total_size > 0 else 0
            
            # 计算相对路径（所有节点都显示路径）
            if current_depth == 0:
                display_path = dir_info.path
            else:
                # 显示相对路径
                display_path = os.path.relpath(dir_info.path, self.scanner.root_path)
            
            # 排序子目录
            sorted_children = sorted(dir_info.children, key=lambda x: x.size, reverse=True)
            
            # 构建HTML
            class_attr = " class='tree-item root-item'" if current_depth == 0 else " class='tree-item'"
            
            html = f"<div{class_attr}>"
            html += "    <div class='tree-item-header'>"
            html += "        <div class='tree-item-name'>"
            html += f"            <span class='tree-icon'>📁</span>"
            html += f"            <span>{display_path}</span>"
            html += "        </div>"
            html += f"        <span class='tree-size'>{self.scanner.format_size(dir_info.size)}</span>"
            html += f"        <span class='tree-percentage'>{percentage:.2f}%</span>"
            html += "    </div>"
            
            if percentage > 0:
                html += f"    <div class='progress-bar'>"
                html += f"        <div class='progress-fill' style='width: {percentage}%;'></div>"
                html += f"    </div>"
            
            html += "</div>"
            
            # 处理子目录
            if sorted_children and current_depth < max_depth:
                html += "<ul>"
                for child in sorted_children:
                    html += "<li>"
                    html += build_tree_html(child, current_depth + 1)
                    html += "</li>"
                html += "</ul>"
            
            return html
        
        tree_html = build_tree_html(self.scanner.directory_tree, 0)
        html_parts.append(f"            <div class='tree'>{tree_html}</div>")
        
        html_parts.append("        </div>")
        html_parts.append("    </div>")
        html_parts.append("</body>")
        html_parts.append("</html>")
        
        return "\n".join(html_parts)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='磁盘空间扫描工具 - 快速定位空间占用大户',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  python disk_scanner.py /path/to/scan -d 3 -n 10 -f text
  python disk_scanner.py /path/to/scan -d 5 -n 20 -f html -o report.html
  python disk_scanner.py /path/to/scan -d 3 -n 10 -f text -t
        '''
    )
    
    parser.add_argument('root', help='要扫描的根目录路径')
    parser.add_argument('-d', '--depth', type=int, default=3, help='扫描深度（默认：3）')
    parser.add_argument('-n', '--top-n', type=int, default=10, help='显示前N个最大目录（默认：10）')
    parser.add_argument('-f', '--format', choices=['text', 'html'], default='text', 
                        help='输出格式（默认：text）')
    parser.add_argument('-o', '--output', help='输出文件路径（默认：标准输出）')
    parser.add_argument('-t', '--tree-view', action='store_true', 
                        help='显示树形结构视图（默认：显示列表视图）')
    
    args = parser.parse_args()
    
    # 验证根目录
    if not os.path.exists(args.root):
        print(f"错误：目录 '{args.root}' 不存在")
        sys.exit(1)
    
    if not os.path.isdir(args.root):
        print(f"错误：'{args.root}' 不是目录")
        sys.exit(1)
    
    # 执行扫描
    print(f"正在扫描目录: {args.root}")
    print(f"扫描深度: {args.depth}")
    print("请稍候...\n")
    
    scanner = DiskScanner(args.root, args.depth)
    scanner.scan()
    
    # 生成输出
    if args.format == 'text':
        output = TextOutput(scanner)
        if args.tree_view:
            content = output.generate_tree_view()
        else:
            content = output.generate_top_list(args.top_n)
    else:
        output = HTMLOutput(scanner)
        if args.tree_view:
            content = output.generate_tree_view()
        else:
            content = output.generate_top_list(args.top_n)
    
    # 输出结果
    if args.output:
        try:
            with open(args.output, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"报告已保存到: {args.output}")
        except IOError as e:
            print(f"错误：无法写入文件 '{args.output}': {e}")
            sys.exit(1)
    else:
        print(content)


if __name__ == "__main__":
    main()