import mysql.connector
from mysql.connector import Error
import re

def is_garbled(text: str) -> bool:
    """
    检查文本是否主要由乱码组成
    Args:
        text: 要检查的文本
    Returns:
        bool: 如果文本主要是乱码返回True,否则返回False
    """
    if not text:
        return False
        
    # 1. 计算可读字符的比例
    total_chars = len(text)
    if total_chars == 0:
        return True
        
    # 统计中文、英文、数字、常用标点的数量
    # \u4e00-\u9fff: 基本汉字
    # \u3000-\u303f: 中文标点
    # \uff00-\uffef: 全角字符
    readable_pattern = re.compile(r'[\u4e00-\u9fff\u3000-\u303f\uff00-\uffefa-zA-Z0-9\s.,?!;:()"\']')
    readable_chars = len(readable_pattern.findall(text))
    
    # 如果可读字符占比小于50%,认为是乱码
    readable_ratio = readable_chars / total_chars
    return readable_ratio < 0.5

def clean_content(content: str) -> str:
    """
    清洗content内容,去除乱码等异常字符
    Args:
        content: 要清洗的内容
    Returns:
        str: 清洗后的内容
    """
    if not content:
        return ""
        
    # 1. 移除URL链接
    cleaned = re.sub(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\(\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', '', content)
    
    # 2. 移除常见乱码字符
    cleaned = re.sub(r'-{2,}', '', cleaned)  # 移除连续短横线
    
    # 3. 保留中文、英文、数字、常用标点和换行
    # \u4e00-\u9fff: 基本汉字
    # \u3000-\u303f: 中文标点
    # \uff00-\uffef: 全角字符
    pattern = r'[^\u4e00-\u9fff\u3000-\u303f\uff00-\uffefa-zA-Z0-9\s.,?!;:()"\'\-_\n]'
    cleaned = re.sub(pattern, '', cleaned)
    
    # 4. 移除连续的空白字符(保留换行)
    cleaned = re.sub(r'[ \t]+', ' ', cleaned)
    
    # 5. 移除 'ur' 字符串
    cleaned = cleaned.replace('ur', '')
    
    # 6. 移除空行但保留段落格式
    lines = [line.strip() for line in cleaned.splitlines()]
    cleaned = '\n'.join(line for line in lines if line)
    
    return cleaned.strip()

def update_cleaned_content():
    """
    从数据库读取内容进行清洗，对于乱码内容直接删除记录
    """
    try:
        # 连接数据库
        connection = mysql.connector.connect(
            host="localhost",
            database="legal_db", 
            user="root",
            password="100709"
        )
        
        if connection.is_connected():
            cursor = connection.cursor()
            
            # 获取所有记录
            select_query = "SELECT id, content FROM crawl_results"
            cursor.execute(select_query)
            records = cursor.fetchall()
            
            total_records = len(records)
            cleaned_count = 0
            deleted_count = 0
            print(f"开始处理 {total_records} 条记录")
            
            # 处理每条记录
            for i, record in enumerate(records, 1):
                record_id = record[0]
                content = record[1]
                
                # 检查是否为乱码
                if is_garbled(content):
                    # 删除乱码记录
                    delete_query = "DELETE FROM crawl_results WHERE id = %s"
                    cursor.execute(delete_query, (record_id,))
                    deleted_count += 1
                else:
                    # 清洗并更新有效内容
                    cleaned_content = clean_content(content)
                    update_query = "UPDATE crawl_results SET content = %s WHERE id = %s"
                    cursor.execute(update_query, (cleaned_content, record_id))
                    cleaned_count += 1
                
                connection.commit()
                
                # 打印进度
                if i % 100 == 0:
                    print(f"已处理: {i}/{total_records} 条记录")
            
            print(f"处理完成:")
            print(f"- 清洗记录数: {cleaned_count}")
            print(f"- 删除记录数: {deleted_count}")
            
    except Error as e:
        print(f"数据库操作出错: {e}")
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()
            
if __name__ == "__main__":
    update_cleaned_content()
