import json
import mysql.connector
from mysql.connector import Error
import requests
from typing import Dict, List, Optional
import logging
from datetime import datetime

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'credibility_score_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class DatabaseConnection:
    def __init__(self, config):
        self.config = config
        self.conn = None
        self.cursor = None

    def __enter__(self):
        self.conn = mysql.connector.connect(**self.config)
        self.cursor = self.conn.cursor(dictionary=True)
        return self.cursor

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.cursor:
            self.cursor.close()
        if self.conn and self.conn.is_connected():
            self.conn.close()

class CredibilityScoreCalculator:
    def __init__(self):
        self.mysql_config = {
            'host': 'localhost',
            'user': 'root',
            'password': '100709',
            'database': 'legal_db'
        }
        # xinference API 配置
        self.model_api = "http://100.68.1.1:9998/v1/chat/completions"
        self.model_name = "qwen3"

    def get_document_responses(self, document_id: int) -> Dict[str, str]:
        """获取指定文档的所有model_responses"""
        try:
            with DatabaseConnection(self.mysql_config) as cursor:
                query = """
                SELECT template_type, response
                FROM model_responses
                WHERE document_id = %s
                """
                cursor.execute(query, (document_id,))
                responses = cursor.fetchall()
                
                return {row['template_type']: row['response'] for row in responses}
        except Error as e:
            logger.error(f"获取文档responses失败: {e}")
            return {}

    def concatenate_properties(self, responses: Dict[str, str]) -> str:
        """拼接文档属性"""
        template = f"""
        请根据以下文档属性评估其可信度（0-10之间的分数）：
        注意，地域是中国大陆的，所以如果是其他国家的信息，请给与低分。
        请给url较大的权重
        1. 来源可靠性：{responses.get('creator', '未知')}
        2. 时效性：{responses.get('time_location', '未知')}
        3. 内容质量：{responses.get('content', '未知')}
        4. 传播渠道：{responses.get('dissemination', '未知')}

        请仅返回一个0-10之间的数字，表示该文档的可信度分数。
        """
        return template

    def call_xinference(self, prompt: str) -> Optional[float]:
        """调用xinference接口获取可信度评分"""
        headers = {
            "Content-Type": "application/json"
        }
        payload = {
            "messages": [{"role": "user", "content": prompt}],
            "model": self.model_name,
            "temperature": 0.1,
            "max_tokens": 1024
        }

        try:
            response = requests.post(
                self.model_api,
                headers=headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"].strip()
            
            # 尝试将返回的文本转换为浮点数
            try:
                score = float(content)
                if 0 <= score <= 10:
                    return score
            except ValueError:
                logger.warning(f"无法将响应转换为有效分数: {content}")
                return None
            
        except Exception as e:
            logger.error(f"调用xinference失败: {e}")
            return None

    def update_credibility_score(self, document_id: int, score: float) -> bool:
        """更新文档的可信度分数"""
        try:
            with DatabaseConnection(self.mysql_config) as cursor:
                # 创建document_credibility表(如果不存在)
                create_table_query = """
                CREATE TABLE IF NOT EXISTS document_credibility (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    document_id INT NOT NULL,
                    credibility_score FLOAT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (document_id) REFERENCES conflicts(id)
                )
                """
                cursor.execute(create_table_query)
                
                # 插入新的评分记录
                insert_query = """
                INSERT INTO document_credibility (document_id, credibility_score)
                VALUES (%s, %s)
                """
                cursor.execute(insert_query, (document_id, score))
                cursor._connection.commit()
                return True
        except Error as e:
            logger.error(f"更新可信度分数失败: {e}")
            return False

    def process_document(self, document_id: int) -> bool:
        """处理单个文档"""
        # 0. 检查文档是否已有评分
        with DatabaseConnection(self.mysql_config) as cursor:
                query = """
                SELECT credibility_score 
                FROM document_credibility 
                WHERE document_id = %s 
                ORDER BY created_at DESC 
                LIMIT 1
                """
                cursor.execute(query, (document_id,))
                result = cursor.fetchone()
                if result:
                    logger.info(f"文档 {document_id} 已存在可信度评分,跳过处理")
                    return True

        # 1. 获取文档的所有responses
        responses = self.get_document_responses(document_id)
        if not responses:
            logger.warning(f"文档 {document_id} 没有找到responses")
            return False

        # 2. 拼接属性
        prompt = self.concatenate_properties(responses)

        # 3. 调用xinference获取评分
        score = self.call_xinference(prompt)
        if score is None:
            logger.warning(f"文档 {document_id} 获取评分失败")
            return False

        # 4. 更新数据库
        return self.update_credibility_score(document_id, score)

    def process_all_documents(self):
        """处理所有未评分的文档"""
        try:
            with DatabaseConnection(self.mysql_config) as cursor:
                # 获取所有未评分的文档ID
                select_query = """
                SELECT DISTINCT c.id 
                FROM conflicts c
                WHERE NOT EXISTS (
                    SELECT 1 FROM document_credibility dc 
                    WHERE dc.document_id = c.id
                )
                AND EXISTS (
                    SELECT 1 FROM model_responses mr 
                    WHERE mr.document_id = c.id
                )
                """
                cursor.execute(select_query)
                document_ids = [row['id'] for row in cursor.fetchall()]
                
                logger.info(f"找到 {len(document_ids)} 个未评分的文档")
                
                success_count = 0
                for doc_id in document_ids:
                    if self.process_document(doc_id):
                        success_count += 1
                        
                logger.info(f"成功处理 {success_count} 个文档")
                
        except Error as e:
            logger.error(f"获取未评分文档失败: {e}")

def main():
    calculator = CredibilityScoreCalculator()
    calculator.process_all_documents()

if __name__ == "__main__":
    main()
