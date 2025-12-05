import pymysql
import pandas as pd
from datetime import datetime
from db_config import mysql_config

def get_category_word_counts():
    # 连接数据库
    try:
        conn = pymysql.connect(
            host=mysql_config['host'],
            user=mysql_config['user'],
            password=mysql_config['password'],
            database=mysql_config['database']
        )
        
        # 创建游标
        cursor = conn.cursor()
        
        # 执行SQL查询，获取每个类别下所有文档的文字数量
        query = """
            SELECT 
                c.category,
                LENGTH(cr.content) - LENGTH(REPLACE(cr.content, ' ', '')) + 1 as word_count
            FROM question_civil_law_classification c 
            INNER JOIN crawl_results cr 
            ON BINARY c.question = BINARY cr.query 
            ORDER BY c.category
        """
        
        cursor.execute(query)
        results = cursor.fetchall()
        
        # 将结果转换为DataFrame
        df = pd.DataFrame(results, columns=['类别', '文字数量'])
        
        # 生成带时间戳的文件名
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'civil_law_category_stats_{timestamp}.xlsx'
        
        # 创建Excel写入器
        writer = pd.ExcelWriter(filename, engine='openpyxl')
        
        # 保存原始数据（适合箱线图）
        df.to_excel(writer, sheet_name='原始数据', index=False)
        
        # 计算并保存汇总统计
        summary = df.groupby('类别').agg({
            '文字数量': ['count', 'min', 'max', 'mean', 'median', 'std']
        }).round(2)
        summary.columns = ['文档数量', '最小值', '最大值', '平均值', '中位数', '标准差']
        summary.to_excel(writer, sheet_name='统计汇总')
        
        # 保存并关闭Excel文件
        writer.close()
        
        print(f"统计结果已保存到文件：{filename}")
        print("\n每个类别的文档统计:")
        print(summary)
        
        # 关闭数据库连接
        cursor.close()
        conn.close()
        
        return filename
        
    except Exception as e:
        print(f"发生错误：{str(e)}")
        raise

if __name__ == '__main__':
    get_category_word_counts()
