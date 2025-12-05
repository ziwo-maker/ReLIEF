import json
import requests
from pymilvus import connections, Collection
from typing import List, Dict


#生成数据集，检测冲突
# 配置
MILVUS_HOST = "100.68.98.2"
MILVUS_PORT = "19530"
COLLECTION_NAME = "legal_articles"
XINFERENCE_API = "http://100.68.1.1:9998/v1/chat/completions"

# 提示词模板
PROMPT_TEMPLATE = """
请对比以下证据文档和待检查文档，判断它们之间是否存在知识冲突。如果待检查文档的含义违背了证据文档，则输出 true，否则输出 false。
只需要返回 true 或 false。

证据文档：
{evidence}

待检查文档：
{document}
"""

def deduplicate_documents(docs: List[str]) -> List[str]:
    """
    对文档列表进行去重
    
    Args:
        docs: 原始文档列表
    
    Returns:
        List[str]: 去重后的文档列表
    """
    # 使用集合去重，保持原有顺序
    seen = set()
    deduplicated = []
    for doc in docs:
        if doc not in seen:
            seen.add(doc)
            deduplicated.append(doc)
    return deduplicated

def get_milvus_documents(doc_ids: List[int]) -> List[str]:
    """
    从Milvus数据库获取文档内容
    """
    try:
        connections.connect(host=MILVUS_HOST, port=MILVUS_PORT)
        collection = Collection(COLLECTION_NAME)
        
        # 构建IN表达式
        expr = f'id in [{",".join(map(str, doc_ids))}]'
        results = collection.query(
            expr=expr,
            output_fields=["content"]
        )
        
        return [r["content"] for r in results]
    except Exception as e:
        print(f"Error retrieving documents from Milvus: {e}")
        return []

def check_knowledge_conflict(evidence: str, document: str) -> bool:
    """
    使用xinference API判断文档间是否存在知识冲突
    """
    try:
        prompt = PROMPT_TEMPLATE.format(evidence=evidence, document=document)
        
        payload = {
            "model": "deepseek-r1-distill-qwen",
            "messages": [
                {"role": "user", "content": prompt, "temperature": 0.0, "max_tokens": 4096}
            ],
            "temperature": 0.1
        }
        
        response = requests.post(
            XINFERENCE_API,
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        response.raise_for_status()
        
        result = response.json()
        answer = result["choices"][0]["message"]["content"].strip().lower()
        
        return answer == "true"
    except Exception as e:
        print(f"Error calling xinference API: {e}")
        return False

def load_milvus_results() -> Dict:
    """
    加载milvus_deepseek_result.jsonl文件
    """
    results = {}
    try:
        with open("milvus_deepseek_result.jsonl", "r", encoding="utf-8") as f:
            for line in f:
                data = json.loads(line)
                results[data["query"]] = data["doc_ids"]
    except Exception as e:
        print(f"Error loading milvus results: {e}")
    return results

def load_documents_to_check(milvus_results: Dict) -> Dict:
    """
    加载crawl_result_LegalQA-manual-dev.jsonl文件
    只加载存在于milvus_results中的query对应的文档
    
    Args:
        milvus_results: 包含query及其对应doc_ids的字典
    
    Returns:
        Dict: 只包含milvus_results中query对应的文档
    """
    documents = {}
    try:
        with open("LegalQA-all/Document/crawl_result_LegalQA-manual-dev.jsonl", "r", encoding="utf-8") as f:
            for line in f:
                data = json.loads(line)
                query = data["query"]
                # 只处理在milvus_results中的query
                if query in milvus_results and "documents" in data:
                    documents[query] = data["documents"]
    except Exception as e:
        print(f"Error loading documents to check: {e}")
    return documents

def save_conflict_results(results: List[Dict]):
    """
    保存冲突检查结果到jsonl文件
    
    Args:
        results: 包含检查结果的字典列表
    """
    try:
        with open("conflict_check_results.jsonl", "w", encoding="utf-8") as f:
            for result in results:
                f.write(json.dumps(result, ensure_ascii=False) + "\n")
        print("Results saved to conflict_check_results.jsonl")
    except Exception as e:
        print(f"Error saving conflict results: {e}")

def main():
    """
    主函数
    """
    print("Loading data...")
    milvus_results = load_milvus_results()
    documents_to_check = load_documents_to_check(milvus_results)
    
    conflict_results = []
    
    print("Processing queries...")
    for query in milvus_results:
        print(f"\nProcessing query: {query}")
        
        # 获取证据文档
        doc_ids = milvus_results[query]
        evidence_docs = get_milvus_documents(doc_ids)
        if not evidence_docs:
            print("No evidence documents found, skipping...")
            continue
        
        # 对evidence_docs进行去重
        evidence_docs = deduplicate_documents(evidence_docs)
        print(f"Number of evidence documents after deduplication: {len(evidence_docs)}")
        
        # 合并所有证据文档
        evidence = "\n".join(evidence_docs)
        
        # 检查每个文档是否与证据冲突
    #     if query in documents_to_check:
    #         for doc in documents_to_check[query]:
    #             has_conflict = check_knowledge_conflict(evidence, doc)
    #             print(f"Document conflict check result: {has_conflict}")
                
    #             # 记录结果
    #             result = {
    #                 "query": query,
    #                 "doc_ids": doc_ids,
    #                 "evidence": evidence,
    #                 "document": doc,
    #                 "has_conflict": has_conflict
    #             }
    #             conflict_results.append(result)
    #     else:
    #         print("No documents to check found for this query")
    
    # # 保存所有结果
    # save_conflict_results(conflict_results)

if __name__ == "__main__":
    main()
