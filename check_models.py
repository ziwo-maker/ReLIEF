#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
检查可用的 LLM 模型
"""

import requests
import json

def check_available_models():
    """检查可用的模型列表"""
    api_base = "http://100.68.1.1:9998"
    
    try:
        # 尝试获取模型列表
        models_url = f"{api_base}/v1/models"
        response = requests.get(models_url, timeout=10)
        
        if response.status_code == 200:
            models_data = response.json()
            print("✅ 成功获取模型列表:")
            print("=" * 50)
            
            if "data" in models_data:
                for model in models_data["data"]:
                    print(f"🤖 模型ID: {model.get('id', 'N/A')}")
                    print(f"   对象类型: {model.get('object', 'N/A')}")
                    if 'owned_by' in model:
                        print(f"   拥有者: {model['owned_by']}")
                    print("-" * 30)
            else:
                print("模型数据格式异常:")
                print(json.dumps(models_data, indent=2, ensure_ascii=False))
        else:
            print(f"❌ 获取模型列表失败，状态码: {response.status_code}")
            print(f"响应内容: {response.text}")
            
    except requests.RequestException as e:
        print(f"❌ 请求异常: {e}")
    except Exception as e:
        print(f"❌ 未知错误: {e}")

def test_chat_completion():
    """测试聊天完成接口"""
    api_url = "http://100.68.1.1:9998/v1/chat/completions"
    
    # 尝试几个常见的模型名称
    test_models = ["qwen", "Qwen", "qwen2", "qwen-turbo", "qwen-plus", "qwen3"]
    
    for model_name in test_models:
        print(f"\n🧪 测试模型: {model_name}")
        
        headers = {'Content-Type': 'application/json'}
        data = {
            'model': model_name,
            'messages': [
                {
                    'role': 'user',
                    'content': '你好'
                }
            ],
            'max_tokens': 10
        }
        
        try:
            response = requests.post(api_url, headers=headers, json=data, timeout=10)
            
            if response.status_code == 200:
                print(f"✅ 模型 {model_name} 可用!")
                result = response.json()
                if 'choices' in result and len(result['choices']) > 0:
                    print(f"响应: {result['choices'][0]['message']['content']}")
                break
            else:
                print(f"❌ 模型 {model_name} 不可用，状态码: {response.status_code}")
                print(f"错误信息: {response.text}")
                
        except requests.RequestException as e:
            print(f"❌ 请求异常: {e}")

if __name__ == "__main__":
    print("🚀 检查 LLM API 和可用模型")
    print("=" * 60)
    
    # 检查模型列表
    check_available_models()
    
    print("\n" + "=" * 60)
    
    # 测试聊天完成接口
    test_chat_completion()
