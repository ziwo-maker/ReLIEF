#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查BibTeX文件中的重复条目
"""

import re
from collections import defaultdict
from difflib import SequenceMatcher
import os

def parse_bib_file(file_path):
    """解析BibTeX文件，提取所有条目"""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 使用正则表达式提取条目
    pattern = r'@(\w+)\{([^,]+),\s*(.*?)\n\}'
    entries = []
    
    # 分割条目
    entry_pattern = r'@\w+\{[^@]*\}'
    raw_entries = re.findall(entry_pattern, content, re.DOTALL)
    
    for entry in raw_entries:
        # 提取条目类型和键
        type_key_pattern = r'@(\w+)\{([^,]+),'
        type_key_match = re.search(type_key_pattern, entry)
        if not type_key_match:
            continue
            
        entry_type = type_key_match.group(1)
        entry_key = type_key_match.group(2)
        
        # 提取字段
        fields = {}
        field_pattern = r'(\w+)\s*=\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}'
        field_matches = re.findall(field_pattern, entry, re.DOTALL)
        
        for field_name, field_value in field_matches:
            # 清理字段值
            cleaned_value = re.sub(r'\s+', ' ', field_value.strip())
            fields[field_name.lower()] = cleaned_value
        
        entries.append({
            'type': entry_type,
            'key': entry_key,
            'fields': fields
        })
    
    return entries

def similarity(a, b):
    """计算两个字符串的相似度"""
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()

def normalize_title(title):
    """标准化标题用于比较"""
    if not title:
        return ""
    # 移除标点符号和多余空格，转换为小写
    normalized = re.sub(r'[^\w\s]', ' ', title.lower())
    normalized = re.sub(r'\s+', ' ', normalized).strip()
    return normalized

def check_duplicates(entries):
    """检查重复条目"""
    duplicates = []
    
    # 按标题分组检查
    title_groups = defaultdict(list)
    for i, entry in enumerate(entries):
        title = entry['fields'].get('title', '')
        if title:
            normalized_title = normalize_title(title)
            title_groups[normalized_title].append((i, entry))
    
    # 找出完全相同的标题
    for normalized_title, group in title_groups.items():
        if len(group) > 1:
            duplicates.append({
                'type': 'identical_title',
                'entries': group,
                'reason': f'完全相同的标题: "{group[0][1]["fields"].get("title", "")}"'
            })
    
    # 检查相似标题（相似度 > 0.8）
    checked_pairs = set()
    for i, entry1 in enumerate(entries):
        title1 = entry1['fields'].get('title', '')
        if not title1:
            continue
            
        for j, entry2 in enumerate(entries):
            if i >= j:
                continue
            if (i, j) in checked_pairs:
                continue
                
            title2 = entry2['fields'].get('title', '')
            if not title2:
                continue
            
            sim = similarity(title1, title2)
            if sim > 0.8 and sim < 1.0:  # 相似但不完全相同
                duplicates.append({
                    'type': 'similar_title',
                    'entries': [(i, entry1), (j, entry2)],
                    'similarity': sim,
                    'reason': f'相似标题 (相似度: {sim:.2f})'
                })
            checked_pairs.add((i, j))
    
    # 检查相同作者和年份
    author_year_groups = defaultdict(list)
    for i, entry in enumerate(entries):
        author = entry['fields'].get('author', '')
        year = entry['fields'].get('year', '')
        if author and year:
            # 提取第一作者
            first_author = author.split(' and ')[0].strip()
            key = f"{first_author}_{year}"
            author_year_groups[key].append((i, entry))
    
    for key, group in author_year_groups.items():
        if len(group) > 1:
            # 检查是否已经在标题重复中报告过
            already_reported = False
            for dup in duplicates:
                if dup['type'] in ['identical_title', 'similar_title']:
                    reported_indices = {idx for idx, _ in dup['entries']}
                    current_indices = {idx for idx, _ in group}
                    if reported_indices.intersection(current_indices):
                        already_reported = True
                        break
            
            if not already_reported:
                duplicates.append({
                    'type': 'same_author_year',
                    'entries': group,
                    'reason': f'相同的第一作者和年份: {key.replace("_", " ")}'
                })
    
    return duplicates

def print_report(entries, duplicates):
    """打印重复检查报告"""
    print("=" * 60)
    print("BibTeX 重复条目检查报告")
    print("=" * 60)
    print(f"总条目数: {len(entries)}")
    print(f"发现的潜在重复组数: {len(duplicates)}")
    print()
    
    if not duplicates:
        print("✅ 没有发现重复条目！")
        return
    
    for i, dup in enumerate(duplicates, 1):
        print(f"重复组 {i}: {dup['reason']}")
        print("-" * 40)
        
        for idx, entry in dup['entries']:
            print(f"  条目 {idx + 1}: {entry['key']}")
            print(f"    类型: {entry['type']}")
            title = entry['fields'].get('title', '无标题')
            print(f"    标题: {title}")
            author = entry['fields'].get('author', '无作者')
            print(f"    作者: {author}")
            year = entry['fields'].get('year', '无年份')
            print(f"    年份: {year}")
            
            if dup['type'] == 'similar_title' and 'similarity' in dup:
                print(f"    相似度: {dup['similarity']:.2f}")
            print()
        
        print()

def main():
    bib_file = "ACM_Conference_Proceedings_Primary_Article_Template/extracted_citations.bib"
    
    if not os.path.exists(bib_file):
        print(f"错误: 找不到文件 {bib_file}")
        return
    
    print("正在分析BibTeX文件...")
    entries = parse_bib_file(bib_file)
    
    print("正在检查重复条目...")
    duplicates = check_duplicates(entries)
    
    print_report(entries, duplicates)
    
    # 生成详细报告文件
    with open("duplicate_report.txt", "w", encoding="utf-8") as f:
        f.write("BibTeX 重复条目检查详细报告\n")
        f.write("=" * 60 + "\n")
        f.write(f"总条目数: {len(entries)}\n")
        f.write(f"发现的潜在重复组数: {len(duplicates)}\n\n")
        
        if duplicates:
            for i, dup in enumerate(duplicates, 1):
                f.write(f"重复组 {i}: {dup['reason']}\n")
                f.write("-" * 40 + "\n")
                
                for idx, entry in dup['entries']:
                    f.write(f"  条目 {idx + 1}: {entry['key']}\n")
                    f.write(f"    类型: {entry['type']}\n")
                    f.write(f"    标题: {entry['fields'].get('title', '无标题')}\n")
                    f.write(f"    作者: {entry['fields'].get('author', '无作者')}\n")
                    f.write(f"    年份: {entry['fields'].get('year', '无年份')}\n")
                    
                    if dup['type'] == 'similar_title' and 'similarity' in dup:
                        f.write(f"    相似度: {dup['similarity']:.2f}\n")
                    f.write("\n")
                f.write("\n")
        else:
            f.write("✅ 没有发现重复条目！\n")
    
    print(f"\n详细报告已保存到: duplicate_report.txt")

if __name__ == "__main__":
    main()
