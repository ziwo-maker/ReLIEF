import csv
import json
from web_crawler import WebCrawler
import time
from pathlib import Path
import mysql.connector
from mysql.connector import Error


def query_exists(query: str) -> bool:
    """
    检查query是否已存在于MySQL数据库中
    Args:
        query: 要检查的查询字符串
    Returns:
        bool: 存在返回True,不存在返回False
    """
    try:
        connection = mysql.connector.connect(
            host="localhost", 
            database="legal_db",
            user="root",
            password="100709"
        )
        
        if connection.is_connected():
            cursor = connection.cursor()
            
            check_query = """
            SELECT COUNT(*) FROM crawl_results WHERE query = %s
            """
            cursor.execute(check_query, (query,))
            count = cursor.fetchone()[0]
            
            return count > 0
            
    except Error as e:
        print(f"Error while connecting to MySQL: {e}")
        return False
    finally:
        if connection.is_connected():
            cursor.close() 
            connection.close()

def save_to_mysql(results: dict) -> bool:
    """
    将爬取结果保存到MySQL数据库
    Args:
        results: 包含query和results列表的字典
    Returns:
        bool: 保存成功返回True，失败返回False
    """
    try:
        connection = mysql.connector.connect(
            host="localhost",
            database="legal_db",
            user="root",
            password="100709"
        )
        
        if connection.is_connected():
            cursor = connection.cursor()
            
            # 检查表是否存在，不存在则创建
            create_table_query = """
            CREATE TABLE IF NOT EXISTS crawl_results (
                id INT AUTO_INCREMENT PRIMARY KEY,
                query VARCHAR(1000),
                title VARCHAR(1000),
                url VARCHAR(2000),
                content LONGTEXT,
                links TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
            cursor.execute(create_table_query)
            
            # 插入数据
            insert_query = """
            INSERT INTO crawl_results (query, title, url, content, links)
            VALUES (%s, %s, %s, %s, %s)
            """
            
            query = results.get('query', '')
            result_list = results.get('results', [])
            
            for result in result_list:
                content = result.get('content', '')
                # 清理content中的ur
                content = content.replace('ur', '')
                # 限制content长度为10000字符
               
                # 获取链接数组并用"|"拼接
                links = result.get('links', [])
                links_str = '|'.join(links) if links else ''
                
                values = (
                    query,
                    result.get('title', ''),
                    result.get('url', ''),
                    content,
                    links_str
                )
                cursor.execute(insert_query, values)
                
            connection.commit()
            return True
            
    except Error as e:
        print(f"Error while connecting to MySQL: {e}")
        return False
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

def process_queries(csv_file_path: str):
    """
    从CSV文件中读取查询并进行爬取
    Args:
        csv_file_path: CSV文件路径
    """
    crawler = WebCrawler(api_key="fc-92e9b4858c3349f2927761110e07326c")  # 替换为你的API密钥
    
    with open(csv_file_path, 'r', encoding='utf-8') as f:
        csv_reader = csv.DictReader(f)
        for row in csv_reader:
            query = row.get('question: body', '')  # 假设CSV中有query列
            if not query:
                continue
            
            # 检查查询长度 - 增加允许的查询长度限制
            if len(query) > 50:
                print(f"Query too long, skipping: {query}")
                continue
            
            # 检查query是否已存在
            if query_exists(query):
                print(f"Query already exists, skipping: {query}")
                continue
                
            print(f"Processing query: {query}")

            # 搜索并爬取内容
            try:
                results = crawler.search_and_crawl(query)
            except Exception as e:
                print(f"Error processing query '{query}': {str(e)}")
                continue
            
            # 保存结果到MySQL数据库
            if results:
                if save_to_mysql(results):
                    print(f"Saved results for query: {query} to MySQL")
                else:
                    print(f"Failed to save to MySQL for query: {query}")
            else:
                print(f"No results found for query: {query}")
                
       
            
            # 在查询之间添加延时，避免请求过快
            time.sleep(5)

def main():
    file_name="LegalQA-manual-TRAIN"
    csv_file = f"D:\Project\Legal\LegalQA-all\LegalQA-all-train.csv"
    
    print(f"Starting batch processing from {csv_file}")
    process_queries(csv_file)
    print("Batch processing completed")

if __name__ == "__main__":
    main()
