import mysql.connector
import json
from typing import Dict, List, Tuple
from db_config import mysql_config

def get_database_connection():
    """
    建立数据库连接
    从db_config.py文件读取配置信息
    """
    try:
        connection = mysql.connector.connect(**mysql_config)
        return connection
    except mysql.connector.Error as error:
        print(f"数据库连接失败: {error}")
        print("请检查db_config.py文件中的数据库配置信息")
        return None

def extract_used_doc_ids(connection) -> List[int]:
    """
    从evidence_fusion_results表中提取所有used_doc_ids
    """
    cursor = connection.cursor()
    query = "SELECT used_doc_ids FROM evidence_fusion_results"
    
    cursor.execute(query)
    results = cursor.fetchall()
    
    all_doc_ids = []
    for row in results:
        used_doc_ids = row[0]  # JSON字段
        if used_doc_ids:
            # 如果是字符串，解析JSON；如果已经是列表，直接使用
            if isinstance(used_doc_ids, str):
                doc_ids = json.loads(used_doc_ids)
            else:
                doc_ids = used_doc_ids
            all_doc_ids.extend(doc_ids)
    
    cursor.close()
    return list(set(all_doc_ids))  # 去重

def extract_excluded_doc_ids(connection) -> List[int]:
    """
    从evidence_fusion_results表中提取所有excluded_doc_ids
    """
    cursor = connection.cursor()
    query = "SELECT excluded_doc_ids FROM evidence_fusion_results"
    
    cursor.execute(query)
    results = cursor.fetchall()
    
    all_doc_ids = []
    for row in results:
        excluded_doc_ids = row[0]  # JSON字段
        if excluded_doc_ids:
            # 如果是字符串，解析JSON；如果已经是列表，直接使用
            if isinstance(excluded_doc_ids, str):
                doc_ids = json.loads(excluded_doc_ids)
            else:
                doc_ids = excluded_doc_ids
            all_doc_ids.extend(doc_ids)
    
    cursor.close()
    return list(set(all_doc_ids))  # 去重

def get_all_queries(connection) -> List[str]:
    """
    从evidence_fusion_results表中获取所有唯一的query
    """
    cursor = connection.cursor()
    query = "SELECT DISTINCT query FROM evidence_fusion_results"
    
    cursor.execute(query)
    results = cursor.fetchall()
    
    queries = [row[0] for row in results]
    cursor.close()
    return queries

def get_query_conflict_stats(connection, query: str) -> Tuple[Dict[str, int], Dict[str, float]]:
    """
    获取指定query对应的所有文档的冲突统计信息
    """
    cursor = connection.cursor()
    query_sql = "SELECT has_conflict FROM conflicts WHERE query = %s"
    
    cursor.execute(query_sql, (query,))
    results = cursor.fetchall()
    
    conflict_counts = {0: 0, 1: 0, -1: 0, 'other': 0}
    
    for row in results:
        has_conflict = row[0]
        if has_conflict in conflict_counts:
            conflict_counts[has_conflict] += 1
        else:
            conflict_counts['other'] += 1
    
    # 计算0和1之间的占比
    total_0_and_1 = conflict_counts[0] + conflict_counts[1]
    
    if total_0_and_1 == 0:
        ratios = {'0': 0.0, '1': 0.0}
    else:
        ratios = {
            '0': (conflict_counts[0] / total_0_and_1) * 100,
            '1': (conflict_counts[1] / total_0_and_1) * 100
        }
    
    cursor.close()
    return conflict_counts, ratios

def get_conflict_status(connection, doc_ids: List[int]) -> Dict[int, int]:
    """
    根据文档ID获取对应的has_conflict状态
    """
    if not doc_ids:
        return {}
    
    cursor = connection.cursor()
    # 构建IN查询
    placeholders = ','.join(['%s'] * len(doc_ids))
    query = f"SELECT id, has_conflict FROM conflicts WHERE id IN ({placeholders})"
    
    cursor.execute(query, doc_ids)
    results = cursor.fetchall()
    
    conflict_dict = {}
    for row in results:
        doc_id, has_conflict = row
        conflict_dict[doc_id] = has_conflict
    
    cursor.close()
    return conflict_dict

def calculate_conflict_ratio(conflict_dict: Dict[int, int]) -> Tuple[Dict[str, int], Dict[str, float]]:
    """
    计算has_conflict中0和1的数量和占比
    """
    conflict_counts = {0: 0, 1: 0, -1: 0, 'other': 0}
    
    for has_conflict in conflict_dict.values():
        if has_conflict in conflict_counts:
            conflict_counts[has_conflict] += 1
        else:
            conflict_counts['other'] += 1
    
    # 计算0和1之间的占比
    total_0_and_1 = conflict_counts[0] + conflict_counts[1]
    
    if total_0_and_1 == 0:
        ratios = {'0': 0.0, '1': 0.0}
    else:
        ratios = {
            '0': (conflict_counts[0] / total_0_and_1) * 100,
            '1': (conflict_counts[1] / total_0_and_1) * 100
        }
    
    return conflict_counts, ratios

def main():
    """
    主函数：计算冲突占比的综合分析
    """
    print("开始进行冲突占比综合分析...")
    
    # 建立数据库连接
    connection = get_database_connection()
    if not connection:
        return
    
    try:
        print("\n" + "="*60)
        print("第一部分：used_doc_ids的冲突占比分析")
        print("="*60)
        
        # 1. 提取所有used_doc_ids
        print("正在提取used_doc_ids...")
        used_doc_ids = extract_used_doc_ids(connection)
        print(f"共找到 {len(used_doc_ids)} 个唯一的used文档ID")
        
        # 2. 获取对应的has_conflict状态
        print("正在查询used_doc_ids的has_conflict状态...")
        used_conflict_dict = get_conflict_status(connection, used_doc_ids)
        print(f"成功查询到 {len(used_conflict_dict)} 个used文档的conflict状态")
        
        # 3. 计算占比
        used_conflict_counts, used_ratios = calculate_conflict_ratio(used_conflict_dict)
        
        # 4. 输出used_doc_ids结果
        print("\n=== used_doc_ids统计结果 ===")
        print(f"has_conflict = 0 的数量: {used_conflict_counts[0]}")
        print(f"has_conflict = 1 的数量: {used_conflict_counts[1]}")
        print(f"has_conflict = -1 的数量: {used_conflict_counts[-1]}")
        print(f"其他值的数量: {used_conflict_counts['other']}")
        print(f"总计文档数: {len(used_conflict_dict)}")
        
        print("\n=== used_doc_ids 0和1之间的占比 ===")
        print(f"has_conflict = 0 的占比: {used_ratios['0']:.2f}%")
        print(f"has_conflict = 1 的占比: {used_ratios['1']:.2f}%")
        
        print("\n" + "="*60)
        print("第二部分：excluded_doc_ids的冲突占比分析")
        print("="*60)
        
        # 5. 提取所有excluded_doc_ids
        print("正在提取excluded_doc_ids...")
        excluded_doc_ids = extract_excluded_doc_ids(connection)
        print(f"共找到 {len(excluded_doc_ids)} 个唯一的excluded文档ID")
        
        # 6. 获取excluded_doc_ids对应的has_conflict状态
        print("正在查询excluded_doc_ids的has_conflict状态...")
        excluded_conflict_dict = get_conflict_status(connection, excluded_doc_ids)
        print(f"成功查询到 {len(excluded_conflict_dict)} 个excluded文档的conflict状态")
        
        # 7. 计算excluded_doc_ids占比
        excluded_conflict_counts, excluded_ratios = calculate_conflict_ratio(excluded_conflict_dict)
        
        # 8. 输出excluded_doc_ids结果
        print("\n=== excluded_doc_ids统计结果 ===")
        print(f"has_conflict = 0 的数量: {excluded_conflict_counts[0]}")
        print(f"has_conflict = 1 的数量: {excluded_conflict_counts[1]}")
        print(f"has_conflict = -1 的数量: {excluded_conflict_counts[-1]}")
        print(f"其他值的数量: {excluded_conflict_counts['other']}")
        print(f"总计文档数: {len(excluded_conflict_dict)}")
        
        print("\n=== excluded_doc_ids 0和1之间的占比 ===")
        print(f"has_conflict = 0 的占比: {excluded_ratios['0']:.2f}%")
        print(f"has_conflict = 1 的占比: {excluded_ratios['1']:.2f}%")
        
        print("\n" + "="*60)
        print("第三部分：各查询对应的所有文档冲突占比分析")
        print("="*60)
        
        # 9. 获取所有查询
        print("正在获取所有查询...")
        all_queries = get_all_queries(connection)
        print(f"共找到 {len(all_queries)} 个唯一查询")
        
        # 10. 分析每个查询的冲突占比
        query_stats = []
        for i, query in enumerate(all_queries, 1):
            print(f"正在分析第 {i}/{len(all_queries)} 个查询...")
            query_conflict_counts, query_ratios = get_query_conflict_stats(connection, query)
            
            query_total_docs = sum(query_conflict_counts.values())
            query_total_0_and_1 = query_conflict_counts[0] + query_conflict_counts[1]
            
            query_stats.append({
                'query': query[:100] + "..." if len(query) > 100 else query,  # 截断显示
                'total_docs': query_total_docs,
                'total_0_and_1': query_total_0_and_1,
                'conflict_0': query_conflict_counts[0],
                'conflict_1': query_conflict_counts[1],
                'ratio_0': query_ratios['0'],
                'ratio_1': query_ratios['1']
            })
        
        # 11. 输出查询统计结果
        print("\n=== 各查询的冲突统计汇总 ===")
        for i, stats in enumerate(query_stats, 1):
            print(f"\n查询 {i}:")
            print(f"  查询内容: {stats['query']}")
            print(f"  总文档数: {stats['total_docs']}")
            print(f"  有效文档数(0或1): {stats['total_0_and_1']}")
            print(f"  无冲突文档数: {stats['conflict_0']}")
            print(f"  有冲突文档数: {stats['conflict_1']}")
            if stats['total_0_and_1'] > 0:
                print(f"  无冲突占比: {stats['ratio_0']:.2f}%")
                print(f"  有冲突占比: {stats['ratio_1']:.2f}%")
            else:
                print("  该查询没有有效的冲突数据")
        
        # 12. 总体对比分析
        print("\n" + "="*60)
        print("第四部分：总体对比分析")
        print("="*60)
        
        print("\n=== 三种分析方式的对比 ===")
        print(f"1. used_doc_ids分析:")
        print(f"   总文档数: {len(used_conflict_dict)}")
        print(f"   有效文档数: {used_conflict_counts[0] + used_conflict_counts[1]}")
        print(f"   无冲突占比: {used_ratios['0']:.2f}%")
        print(f"   有冲突占比: {used_ratios['1']:.2f}%")
        
        print(f"\n2. excluded_doc_ids分析:")
        print(f"   总文档数: {len(excluded_conflict_dict)}")
        print(f"   有效文档数: {excluded_conflict_counts[0] + excluded_conflict_counts[1]}")
        print(f"   无冲突占比: {excluded_ratios['0']:.2f}%")
        print(f"   有冲突占比: {excluded_ratios['1']:.2f}%")
        
        # 计算所有查询的总体统计
        total_query_docs = sum(stats['total_docs'] for stats in query_stats)
        total_query_0_and_1 = sum(stats['total_0_and_1'] for stats in query_stats)
        total_query_0 = sum(stats['conflict_0'] for stats in query_stats)
        total_query_1 = sum(stats['conflict_1'] for stats in query_stats)
        
        if total_query_0_and_1 > 0:
            total_query_ratio_0 = (total_query_0 / total_query_0_and_1) * 100
            total_query_ratio_1 = (total_query_1 / total_query_0_and_1) * 100
        else:
            total_query_ratio_0 = 0.0
            total_query_ratio_1 = 0.0
        
        print(f"\n3. 所有查询文档分析:")
        print(f"   总文档数: {total_query_docs}")
        print(f"   有效文档数: {total_query_0_and_1}")
        print(f"   无冲突占比: {total_query_ratio_0:.2f}%")
        print(f"   有冲突占比: {total_query_ratio_1:.2f}%")
            
    except Exception as e:
        print(f"处理过程中发生错误: {e}")
    
    finally:
        # 关闭数据库连接
        if connection and connection.is_connected():
            connection.close()
            print("\n数据库连接已关闭")

if __name__ == "__main__":
    main()
