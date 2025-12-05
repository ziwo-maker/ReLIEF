# -*- coding: utf-8 -*-
"""
民法典问题分类器
从数据库中提取问题，使用LLM进行分类，并保存结果
"""

import pymysql
import json
import requests
import time
import pandas as pd
from datetime import datetime
import logging
from typing import List, Dict, Tuple
from db_config import mysql_config

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'civil_law_classification_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class CivilLawClassifier:
    def __init__(self):
        self.db_config = mysql_config
        # LLM API 配置
        self.model_api = "http://100.68.1.1:9998/v1/chat/completions"
        self.model_name = "Qwen3-Thinking"
        self.civil_law_categories = [
            "物权",
            "合同", 
            "人格权",
            "婚姻家庭",
            "继承",
            "侵权责任"
        ]
        
    def get_db_connection(self):
        """获取数据库连接"""
        try:
            connection = pymysql.connect(
                host=self.db_config['host'],
                user=self.db_config['user'], 
                password=self.db_config['password'],
                database=self.db_config['database'],
                charset='utf8mb4'
            )
            return connection
        except Exception as e:
            logger.error(f"数据库连接失败: {e}")
            raise
    
    def extract_unique_questions(self) -> List[str]:
        """从数据库中提取唯一问题"""
        logger.info("开始提取数据库中的唯一问题...")
        
        connection = self.get_db_connection()
        try:
            with connection.cursor() as cursor:
                # 提取所有唯一的问题
                sql = """
                SELECT DISTINCT query 
                FROM crawl_results 
                WHERE query IS NOT NULL 
                AND query != '' 
                AND TRIM(query) != ''
                ORDER BY query
                """
                cursor.execute(sql)
                results = cursor.fetchall()
                
                questions = [row[0].strip() for row in results if row[0] and row[0].strip()]
                logger.info(f"成功提取 {len(questions)} 个唯一问题")
                return questions
                
        except Exception as e:
            logger.error(f"提取问题失败: {e}")
            raise
        finally:
            connection.close()
    
    def create_classification_table(self):
        """创建分类结果表"""
        logger.info("创建分类结果表...")
        
        connection = self.get_db_connection()
        try:
            with connection.cursor() as cursor:
                # 创建分类结果表
                create_table_sql = """
                CREATE TABLE IF NOT EXISTS question_civil_law_classification (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    question TEXT NOT NULL,
                    category VARCHAR(100) NOT NULL,
                    confidence FLOAT DEFAULT 0.0,
                    reasoning TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_category (category),
                    INDEX idx_created_at (created_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
                """
                cursor.execute(create_table_sql)
                connection.commit()
                logger.info("分类结果表创建成功")
                
        except Exception as e:
            logger.error(f"创建表失败: {e}")
            raise
        finally:
            connection.close()
    
    def classify_question_with_llm(self, question: str) -> Dict:
        """使用LLM对单个问题进行分类"""
        
        # 构建简化的分类提示词，只要求返回类别名称
        prompt = f"""
请将以下法律问题分类到相应的民法典类别中。请仔细分析问题内容，选择最合适的一个类别。

问题：{question}

可选类别：
1.物权
2.合同
3.人格权
4.婚姻家庭
5.继承
6.侵权责任

请直接回答类别名称，例如：合同
"""
        
        try:
            # 调用 LLM API
            headers = {
                'Content-Type': 'application/json'
            }
            
            data = {
                'model': self.model_name,
                'messages': [
                    {
                        'role': 'user',
                        'content': prompt
                    }
                ],
                'temperature': 0.1,
                'max_tokens': 8000
            }
            
            logger.info(f"正在调用 LLM API 分类问题: {question[:50]}...")
            
            response = requests.post(
                self.model_api,
                headers=headers,
                json=data,
                timeout=90
            )
            import re
            if response.status_code == 200:
                result = response.json()
                llm_output = result['choices'][0]['message']['content'].strip()
                pattern = r'<think>.*?<\/think>'
                llm_output = re.sub(pattern, '', llm_output, flags=re.DOTALL)
                # 直接从输出中提取类别名称
    
                
                # 查找匹配的类别
                matched_category = self._extract_category_from_output(llm_output)
                
                if matched_category:
                    logger.info(f"LLM 分类成功: {matched_category}")
                    return {
                        'category': matched_category,
                        'confidence': 1.0,  # 固定置信度为1.0
                        'reasoning': 'LLM模型分类结果'
                    }
                else:
                    logger.warning(f"无法从LLM输出中提取有效类别: {llm_output}")
                    return self._get_fallback_classification(question)
                    
            else:
                logger.error(f"LLM API 调用失败, 状态码: {response.status_code}, 响应: {response.text}")
                return self._get_fallback_classification(question)
                
        except requests.RequestException as e:
            logger.error(f"LLM API 请求异常: {e}")
            return self._get_fallback_classification(question)
        except Exception as e:
            logger.error(f"分类过程中发生未知错误: {e}")
            return self._get_fallback_classification(question)
    
    def _extract_category_from_output(self, output: str) -> str:
        """从LLM输出中提取类别名称"""
        output = output.strip()
        
        # 直接检查输出是否包含完整的类别名称
        for category in self.civil_law_categories:
            if category in output:
                return category
        
        # 检查是否包含类别的关键部分
        category_keywords = {
            '物权': '物权',
            '合同': '合同',
            '人格权': '人格权',
            '婚姻家庭': '婚姻家庭',
            '婚姻': '婚姻家庭',
            '家庭': '婚姻家庭',
            '继承': '继承',
            '侵权责任': '侵权责任',
            '侵权': '侵权责任'
        }
        
        for keyword, category_name in category_keywords.items():
            if keyword in output:
                return category_name
        
        return None
    
    def _get_fallback_classification(self, question: str) -> Dict:
        """当 LLM API 调用失败时的备用分类方法"""
        # 基于关键词的简单分类逻辑
        question_lower = question.lower()
        
        # 关键词映射
        keyword_mapping = {
            '合同': ['合同', '协议', '违约', '履行', '订立', '解除'],
            '物权': ['物权', '所有权', '财产', '房屋', '土地', '抵押', '担保', '保证', '质押', '留置', '定金'],
            '婚姻家庭': ['婚姻', '离婚', '夫妻', '财产分割', '子女抚养', '收养', '领养', '家庭'],
            '继承': ['继承', '遗产', '遗嘱', '遗赠'],
            '侵权责任': ['侵权', '损害赔偿', '人身伤害', '精神损害'],
            '人格权': ['人格权', '姓名权', '肖像权', '名誉权', '荣誉权', '隐私权', '人身自由', '人格尊严'],
        }
        
        # 匹配关键词
        for category, keywords in keyword_mapping.items():
            for keyword in keywords:
                if keyword in question_lower:
                    return {
                        'category': category,
                        'confidence': 1.0,  # 固定置信度为1.0
                        'reasoning': f'基于关键词"{keyword}"进行分类（备用方案）'
                    }
        
        # 默认分类
        return {
            'category': '合同',
            'confidence': 1.0,  # 固定置信度为1.0
            'reasoning': '无法匹配特定类别，使用默认分类（备用方案）'
        }
   
    
    def check_question_exists_in_db(self, question: str) -> Dict:
        """检查问题是否已存在于数据库中，如果存在则返回分类结果"""
        connection = self.get_db_connection()
        try:
            with connection.cursor() as cursor:
                sql = """
                SELECT category, confidence, reasoning 
                FROM question_civil_law_classification 
                WHERE question = %s
                LIMIT 1
                """
                cursor.execute(sql, (question,))
                result = cursor.fetchone()
                
                if result:
                    return {
                        'question': question,
                        'category': result[0],
                        'confidence': result[1],
                        'reasoning': result[2],
                        'from_cache': True
                    }
                else:
                    return None
                    
        except Exception as e:
            logger.error(f"检查问题是否存在失败: {e}")
            return None
        finally:
            connection.close()
    
    def classify_questions_batch(self, questions: List[str], batch_size: int = 10) -> List[Dict]:
        """批量分类问题"""
        logger.info(f"开始批量分类 {len(questions)} 个问题，批次大小: {batch_size}")
        
        results = []
        total_batches = (len(questions) + batch_size - 1) // batch_size
        skipped_count = 0
        processed_count = 0
        
        for i in range(0, len(questions), batch_size):
            batch = questions[i:i + batch_size]
            batch_num = i // batch_size + 1
            
            logger.info(f"处理第 {batch_num}/{total_batches} 批次，包含 {len(batch)} 个问题")
            
            for question in batch:
                try:
                    # 首先检查问题是否已存在于数据库中
                    existing_result = self.check_question_exists_in_db(question)
                    
                    if existing_result:
                        # 问题已存在，跳过LLM调用
                        logger.info(f"问题已存在于数据库中，跳过LLM调用: {question[:50]}...")
                        results.append(existing_result)
                        skipped_count += 1
                    else:
                        # 问题不存在，调用LLM进行分类
                        logger.info(f"问题不存在于数据库中，调用LLM进行分类: {question[:50]}...")
                        result = self.classify_question_with_llm(question)
                        result['question'] = question
                        result['from_cache'] = False
                        results.append(result)
                        processed_count += 1
                        
                        # 避免API限流，稍作延迟
                        time.sleep(0.1)
                    
                except Exception as e:
                    logger.error(f"分类问题失败: {question[:50]}... 错误: {e}")
                    # 添加默认分类结果
                    results.append({
                        'question': question,
                        'category': '合同',
                        'confidence': 0.1,
                        'reasoning': f'分类失败，使用默认分类: {str(e)}',
                        'from_cache': False
                    })
                    processed_count += 1
            
            logger.info(f"第 {batch_num} 批次处理完成")
        
        logger.info(f"批量分类完成，共处理 {len(results)} 个问题")
        logger.info(f"从数据库缓存获取: {skipped_count} 个问题")
        logger.info(f"新调用LLM分类: {processed_count} 个问题")
        return results
    
    def save_classification_results(self, results: List[Dict]):
        """保存分类结果到数据库"""
        # 过滤出需要保存的新分类结果（排除从缓存获取的）
        new_results = [result for result in results if not result.get('from_cache', False)]
        
        logger.info(f"开始保存 {len(new_results)} 个新分类结果到数据库...")
        logger.info(f"跳过 {len(results) - len(new_results)} 个从缓存获取的结果")
        
        if not new_results:
            logger.info("没有新的分类结果需要保存")
            return
        
        connection = self.get_db_connection()
        try:
            with connection.cursor() as cursor:
                # 批量插入新的分类结果
                insert_sql = """
                INSERT INTO question_civil_law_classification 
                (question, category, confidence, reasoning) 
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                category = VALUES(category),
                confidence = VALUES(confidence),
                reasoning = VALUES(reasoning),
                created_at = CURRENT_TIMESTAMP
                """
                
                data_to_insert = [
                    (
                        result['question'],
                        result['category'], 
                        result['confidence'],
                        result['reasoning']
                    )
                    for result in new_results
                ]
                
                cursor.executemany(insert_sql, data_to_insert)
                connection.commit()
                
                logger.info(f"成功保存 {len(new_results)} 条新分类结果")
                
        except Exception as e:
            logger.error(f"保存分类结果失败: {e}")
            connection.rollback()
            raise
        finally:
            connection.close()
    
    def calculate_category_statistics(self) -> pd.DataFrame:
        """计算各类别统计信息"""
        logger.info("计算类别统计信息...")
        
        connection = self.get_db_connection()
        try:
            with connection.cursor() as cursor:
                # 统计各类别的问题数量
                sql = """
                SELECT 
                    category,
                    COUNT(*) as question_count,
                    ROUND(AVG(confidence), 3) as avg_confidence,
                    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM question_civil_law_classification), 2) as percentage
                FROM question_civil_law_classification 
                GROUP BY category 
                ORDER BY question_count DESC
                """
                cursor.execute(sql)
                results = cursor.fetchall()
                
                # 转换为DataFrame
                df = pd.DataFrame(results, columns=['类别', '问题数量', '平均置信度', '占比(%)'])
                
                logger.info("类别统计完成")
                return df
                
        except Exception as e:
            logger.error(f"计算统计信息失败: {e}")
            raise
        finally:
            connection.close()
    
    def generate_report(self, output_file: str = None):
        """生成分析报告"""
        if output_file is None:
            output_file = f"civil_law_classification_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        
        logger.info(f"生成分析报告: {output_file}")
        
        try:
            # 获取统计数据
            stats_df = self.calculate_category_statistics()
            
            # 获取详细分类结果
            connection = self.get_db_connection()
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT question, category, confidence, reasoning, created_at
                    FROM question_civil_law_classification 
                    ORDER BY category, confidence DESC
                """)
                results = cursor.fetchall()
                
                details_df = pd.DataFrame(results, columns=[
                    '问题', '类别', '置信度', '分类理由', '创建时间'
                ])
            
            # 创建Excel文件
            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                # 统计概览
                stats_df.to_excel(writer, sheet_name='类别统计', index=False)
                
                # 详细结果
                details_df.to_excel(writer, sheet_name='分类详情', index=False)
                
                # 添加总结信息
                summary_data = {
                    '指标': ['总问题数', '类别数', '平均置信度', '最高占比类别'],
                    '值': [
                        len(details_df),
                        len(stats_df),
                        f"{details_df['置信度'].mean():.3f}",
                        stats_df.iloc[0]['类别'] if len(stats_df) > 0 else 'N/A'
                    ]
                }
                summary_df = pd.DataFrame(summary_data)
                summary_df.to_excel(writer, sheet_name='总结', index=False)
            
            logger.info(f"报告生成完成: {output_file}")
            return output_file
            
        except Exception as e:
            logger.error(f"生成报告失败: {e}")
            raise
        finally:
            if 'connection' in locals():
                connection.close()
    
    def run_full_pipeline(self):
        """运行完整的分类流程"""
        logger.info("开始运行民法典问题分类流程...")
        
        try:
            # 1. 创建分类结果表
            self.create_classification_table()
            
            # 2. 提取唯一问题
            questions = self.extract_unique_questions()
            
            # 3. 批量分类
            classification_results = self.classify_questions_batch(questions)
            
            # 4. 保存结果
            self.save_classification_results(classification_results)
            
            # 5. 生成报告
            report_file = self.generate_report()
            
            logger.info("民法典问题分类流程完成！")
            logger.info(f"分类结果已保存到数据库表: question_civil_law_classification")
            logger.info(f"分析报告已生成: {report_file}")
            
            return report_file
            
        except Exception as e:
            logger.error(f"分类流程失败: {e}")
            raise

if __name__ == "__main__":
    classifier = CivilLawClassifier()
    try:
        report_file = classifier.run_full_pipeline()
        print(f"\n✅ 分类任务完成！")
        print(f"📊 分析报告: {report_file}")
        print(f"🗄️  分类结果已保存到数据库表: question_civil_law_classification")
    except Exception as e:
        print(f"\n❌ 分类任务失败: {e}")
